"use strict";
// QA only. Requires an existing verified Linux runtime. No cloud provider API.
const fs = require("node:fs"), path = require("node:path");
const assert = require("node:assert/strict");
const { spawn, execFileSync } = require("node:child_process");
const { createHash } = require("node:crypto"), { once } = require("node:events");
const { chromium } = require("playwright"), { validateBytes } = require("gltf-validator");
const [mode, ...args] = process.argv.slice(2);
const entry = path.join(__dirname, "launch.py");
const py = "python3";
const exitChild = async (child) => {
 if (child && child.exitCode === null && child.signalCode === null) {
  const exit = once(child, "exit"); child.kill("SIGTERM"); await exit;
 }
};
const gpuMismatch = "CUDA kabulü durdu: kullanılabilir NVIDIA aygıtı doğrulanmadı.";
async function main() {
 assert.ok(["cuda", "cpu"].includes(mode) && args.length === 5,
  "Kullanım: cuda|cpu CHROMIUM FORGE_RUNTIME GPU_PYTHON IMAGE NEW_OUTPUT");
 const [exe, runtime, gpu, image, out] = args.map(p => path.resolve(p));
 const base = [entry, "--runtime", runtime, "--gpu-python", gpu, "--low-memory"];
 assert.ok(!fs.existsSync(out), "Yeni bir çıktı dizini gerekir.");
 const check = JSON.parse(execFileSync(py, [...base, "--check-only"], { encoding: "utf8", timeout: 120000 }));
 assert.equal(check.local_only, true);
 if (mode === "cuda") assert.equal(check.gpu_status, "cuda-ready", gpuMismatch);
 else assert.equal(check.device, "cpu", "CPU kontrolü için CUDA görünürlüğünü kapat.");
 fs.mkdirSync(out);
 const queue = path.join(out, "acceptance-queue");
 let child, browser;
 try {
  browser = await chromium.launch({ executablePath: exe, args: ["--no-sandbox"] });
  child = spawn(py, ["-u", ...base, "--queue-directory", queue, "--port", "0"]);
  let stdout = "", stderr = "";
  child.stderr.on("data", chunk => { stderr += String(chunk); });
  const url = await new Promise((resolve, reject) => {
   const timer = setTimeout(() => reject(Error("Başlatıcı zaman aşımı: " + stderr)), 120000);
   child.once("error", err => { clearTimeout(timer); reject(err); });
   child.once("exit", (code, sig) => { clearTimeout(timer); reject(Error(`${code}/${sig}: ${stderr}`)); });
   child.stdout.on("data", chunk => {
    stdout += String(chunk);
    const m = stdout.match(/^http:\/\/127\.0\.0\.1:\d+$/m);
    if (m) { clearTimeout(timer); resolve(m[0]); }
   });
  });
  const page = await browser.newPage({ viewport: { width: 390, height: 780 }, acceptDownloads: true });
  const external = [];
  page.on("request", req => { if (/^https?:/.test(req.url()) && !req.url().startsWith(url + "/")) external.push(req.url()); });
  await page.goto(url);
  assert.equal(await page.locator("main").getAttribute("data-mode"), "queue");
  await page.locator("#photo").setInputFiles(image);
  const start = Date.now();
  const pending = page.waitForEvent("download", { timeout: 240000 });
  pending.catch(() => {});
  await page.locator("#job button").click();
  const glb = path.join(out, "generated.glb");
  await (await pending).saveAs(glb);
  const seconds = (Date.now() - start) / 1000;
  const raw = fs.readFileSync(glb);
  const sha256 = createHash("sha256").update(raw).digest("hex");
  assert.ok(raw.length > 28);
  const row = JSON.parse(execFileSync(py, ["-c", `import sqlite3,json,sys,pathlib
with sqlite3.connect(sys.argv[1]) as c:
 rows=c.execute("select state,glb,report from jobs").fetchall()
assert len(rows)==1 and rows[0][0]=="done"
assert rows[0][1]==pathlib.Path(sys.argv[2]).read_bytes()
report=json.loads(rows[0][2])
report.pop("id",None)
print(json.dumps(report))`, path.join(queue, "jobs.sqlite3"), glb], { encoding: "utf8", timeout: 12000 }));
  assert.equal(row.real, true);
  assert.equal(row.sha256, sha256);
  assert.equal(row.bytes, raw.length);
  if (mode === "cuda") assert.match(row.device, /^cuda:\d+$/);
  else assert.equal(row.device, "cpu");
  await page.getByText(`GLB indirildi. Aygıt: ${row.device}.`, { exact: true }).waitFor();
  assert.deepEqual(external, []);
  const val = await validateBytes(new Uint8Array(raw));
  const khronos = { errors: val.issues.numErrors, warnings: val.issues.numWarnings };
  assert.deepEqual(khronos, { errors: 0, warnings: 0 });
  await page.screenshot({ path: path.join(out, "browser.png"), fullPage: true });
  fs.writeFileSync(path.join(out, "result.json"), JSON.stringify({
   mode, preflight: check, device: row.device, real_generation: true, sha256, bytes: raw.length,
   browser_seconds: seconds, external_browser_requests: 0, khronos, hardware_disconnect_tested: false
  }, null, 2) + "\n");
 } finally {
  await exitChild(child);
  if (browser) await browser.close();
 }
}
main().catch(err => { console.error(err); process.exitCode = 1; });
