// Cardless private-pilot session gate. Never treats a public hostname as a local test.
const enc = new TextEncoder(), COOKIE = "__Host-forge-pilot", LIFE = 20 * 60;
const keyOkay = (s) => typeof s === "string" && /^[0-9a-f]{64}$/.test(s);
const hex = (data) => [...new Uint8Array(data)].map(x => x.toString(16).padStart(2,"0")).join("");
const noStore = { "cache-control":"no-store", "x-content-type-options":"nosniff", "referrer-policy":"no-referrer" };
const cookie = (value, age) => `${COOKIE}=${value}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=${age}`;
export const LOGIN = `<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Forge · Özel test girişi</title>
<style>body{font:16px system-ui;background:#111925;color:#eef5ff;max-width:30rem;margin:2rem auto;padding:1rem}input,button{box-sizing:border-box;width:100%;padding:.8rem;margin:.5rem 0;font:inherit}button{background:#82dfc9;color:#102628;border:0}p{line-height:1.5}</style>
<h1>Özel test girişi</h1><p>Bu adres yalnızca Forge test anahtarı olan kişilere açık.</p>
<form id="f"><label>Test anahtarı<input id="key" type="password" autocomplete="off" maxlength="64" required></label><button>Giriş yap</button></form><p id="s" role="status"></p>
<script>
document.getElementById("f").onsubmit=async e=>{
 e.preventDefault();
 const k=document.getElementById("key"),s=document.getElementById("s");
 const value=k.value.trim();k.value="";
 try {
   const r=await fetch("/session",{method:"POST",headers:{"content-type":"text/plain"},body:value,cache:"no-store",redirect:"error"});
   if(r.status!==204){s.textContent="Giriş reddedildi.";return;}
   location.replace("/");
 } catch {s.textContent="Bağlantı kurulamadı.";}
};
</script></html>`;

const err = (message,status) => Response.json({error:message},{status,headers:noStore});
export function modeFor(url, env) {
  if ((url.hostname === "localhost" || url.hostname === "127.0.0.1") && env.FORGE_AUTH_MODE !== "private-pilot")
    return "local";
  if (env.FORGE_AUTH_MODE !== "private-pilot" || url.protocol !== "https:" ||
      url.hostname !== env.FORGE_PILOT_HOST || url.port || !/^[a-z0-9.-]+$/.test(env.FORGE_PILOT_HOST || ""))
    return null;
  const keys=[env.EDITOR_TOKEN,env.WORKER_TOKEN,env.FORGE_PILOT_SESSION_SECRET];
  return keys.every(keyOkay) && new Set(keys).size === 3 ? "pilot" : null;
}
async function hkey(secret) {
  return crypto.subtle.importKey("raw",enc.encode(secret),{name:"HMAC",hash:"SHA-256"},false,["sign","verify"]);
}
async function sign(secret) {
  const id=hex(crypto.getRandomValues(new Uint8Array(16)));
  const exp=Math.floor(Date.now()/1000)+LIFE, message=id+"."+exp;
  return message+"."+hex(await crypto.subtle.sign("HMAC",await hkey(secret),enc.encode(message)));
}
export async function validSession(request, env) {
  const entries=(request.headers.get("cookie") || "").split(";").map(s=>s.trim()).filter(s=>s.startsWith(COOKIE+"="));
  if (entries.length!==1) return false;
  const m=entries[0].slice(COOKIE.length+1).match(/^([a-f0-9]{32})\.(\d{1,12})\.([a-f0-9]{64})$/);
  if (!m) return false;
  const now = Math.floor(Date.now()/1000), exp=Number(m[2]);
  if (exp<=now || exp>now+LIFE) return false;
  const sig=Uint8Array.from(m[3].match(/../g),n=>parseInt(n,16));
  return crypto.subtle.verify("HMAC",await hkey(env.FORGE_PILOT_SESSION_SECRET),sig,enc.encode(m[1]+"."+m[2]));
}
async function limitedKey(request) {
  if (Number(request.headers.get("content-length")) > 64 || !request.body) return null;
  const reader=request.body.getReader(), out=new Uint8Array(64);
  let n=0;
  try {
    while(true) {
      const {done,value}=await reader.read();
      if(done)break;
      if(n+value.byteLength>64){await reader.cancel();return null;}
      out.set(value,n);n+=value.byteLength;
    }
  } finally {reader.releaseLock();}
  const str=new TextDecoder().decode(out.subarray(0,n));return keyOkay(str)?str:null;
}
export async function sessionRoute(request, env, url, isToken) {
  if (request.method!=="POST" || request.headers.get("origin")!==url.origin)
    return err("İstek kaynağı geçersiz.",403);
  if (url.pathname==="/session/end") return new Response(null,{status:204,
    headers:{...noStore,"set-cookie":cookie("",0)}});
  const key=await limitedKey(request);
  if (!key || !await isToken(new Request(url,{headers:{authorization:"Bearer "+key}}),env.EDITOR_TOKEN))
    return err("Yetki gerekli.",401);
  return new Response(null,{status:204,headers:{...noStore,
    "set-cookie":cookie(await sign(env.FORGE_PILOT_SESSION_SECRET),LIFE)}});
}
