"""Use an untouched snapshot of the deployed Forge client against a loopback CPU API."""
import base64, functools
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json,os,pathlib,secrets,socket,subprocess,sys,threading,time
from urllib.error import HTTPError
from urllib.request import Request,urlopen
from playwright.sync_api import sync_playwright

root=pathlib.Path(__file__).resolve().parent
runtime, image, chrome=map(pathlib.Path,sys.argv[1:4])
out=root/sys.argv[4];out.mkdir()
html=root/"live.html"; assert html.is_file()
token=secrets.token_hex(32)
def freeport():
    with socket.socket() as s:
        s.bind(("127.0.0.1",0));return s.getsockname()[1]
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*_): pass
with ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Quiet,directory=str(root))) as front:
    thread=threading.Thread(target=front.serve_forever,daemon=True);thread.start()
    origin=f"http://127.0.0.1:{front.server_port}"
    port=freeport();api=f"http://127.0.0.1:{port}"
    p=subprocess.Popen([sys.executable,str(root/"serve_static.py"),"--runtime",str(runtime),"--port",str(port),"--editor-origin",origin],env=os.environ|{"FORGE_DIRECT_TOKEN":token})
    def req(path,method="GET",data=None,headers=None):
        q=Request(api+path,data=data,headers=headers or {},method=method)
        try:
            with urlopen(q,timeout=4) as r:return r.status,dict(r.headers)
        except HTTPError as e:
            return e.code,dict(e.headers)
    try:
        for _ in range(50):
            try:
                if req("/health")[0]==200:break
            except OSError:
                time.sleep(.1)
        else:raise AssertionError("API did not start.")
        data=image.read_bytes()
        assert req("/v1/generate","POST",data,{"Origin":"https://outside.invalid","Authorization":"Bearer "+token,"Content-Type":"image/png"})[0]==403
        assert req("/v1/generate","POST",data,{"Origin":origin,"Authorization":"Bearer "+"0"*64,"Content-Type":"image/png"})[0]==401
        assert req("/v1/generate-rig","POST",data,{"Origin":origin,"Authorization":"Bearer "+token,"Content-Type":"image/png"})[0]==404
        assert req("/v1/generate","OPTIONS",None,{"Origin":origin,"Access-Control-Request-Method":"POST"})[0]==204
        with sync_playwright() as pw:
            b=pw.chromium.launch(executable_path=str(chrome),args=["--no-sandbox","--enable-unsafe-swiftshader","--use-angle=swiftshader"])
            try:
                page=b.new_page(viewport={"width":740,"height":360},has_touch=True,is_mobile=True,accept_downloads=True)
                errors=[];outbound=[];dialogs=[]
                page.route("**/*",lambda route:route.continue_() if route.request.url.startswith((origin+"/",api+"/")) else (outbound.append(route.request.url),route.abort()))
                page.on("pageerror",lambda e:errors.append(str(e)))
                def dialog(d):
                    dialogs.append(d.type)
                    if d.type=="prompt":d.accept(api if len(dialogs)==1 else token)
                    elif d.type=="confirm":d.accept()
                    else:d.dismiss();errors.append(d.type)
                page.on("dialog",dialog)
                # Observe a clone, without replacing the served client HTML or its response.
                page.add_init_script("""(()=>{
                  const original=window.fetch;
                  window.fetch=async(...args)=>{
                    const r=await original(...args);
                    if(r.ok&&r.url.endsWith('/v1/generate'))r.clone().arrayBuffer().then(v=>{
                      const u=new Uint8Array(v);let out='';
                      for(let i=0;i<u.length;i+=8192)out+=String.fromCharCode(...u.subarray(i,i+8192));
                      window.__qaRaw=btoa(out);
                    });
                    return r;
                  };
                })()""")
                page.goto(origin+"/live.html")
                t=time.monotonic()
                with page.expect_response(lambda r:r.url==api+"/v1/generate" and r.request.method=="POST",timeout=270000) as pending:
                    page.locator("#forgeAiImage").set_input_files(str(image))
                res=pending.value
                assert res.ok,res.status
                page.wait_for_function("typeof window.__qaRaw==='string'",timeout=12000)
                body=base64.b64decode(page.evaluate("window.__qaRaw"))
                assert sha256(body).hexdigest()==res.headers["x-forge-glb-sha256"]
                (out/"raw-from-cpu.glb").write_bytes(body)
                page.wait_for_function("()=>parts[0]?.type==='aiMesh'&&validPart(parts[0])",timeout=25000)
                triangles=page.evaluate("parts[0].geometry.i.length/3")
                page.screenshot(path=out/"live-editor.jpg",quality=82)
                with page.expect_download(timeout=15000) as d:page.locator("#save").tap()
                target=out/"editor-download.glb";d.value.save_as(target)
                elapsed=time.monotonic()-t
                assert elapsed<300 and dialogs==["prompt","prompt","confirm","confirm"],dialogs
                assert not errors and not outbound,(errors,outbound)
                proof={"frontend":"unmodified live Render HTML served from loopback for QA",
                       "frontend_sha256":sha256(html.read_bytes()).hexdigest(),"api":"real offline TripoSR CPU via local HTTP",
                       "width":740,"height":360,"upload_to_editor_download_seconds":round(elapsed,3),
                       "server_timing":res.headers["server-timing"],"triangles":triangles,"raw_sha256":sha256(body).hexdigest(),
                       "editor_sha256":sha256(target.read_bytes()).hexdigest(),"editor_bytes":target.stat().st_size,
                       "auth_and_origin_guards":True,"physical_android":False,"public_cpu_endpoint":False}
                (out/"result.json").write_text(json.dumps(proof,ensure_ascii=False,indent=2)+"\n")
                print(json.dumps(proof))
            finally:
                b.close()
    finally:
        p.terminate();p.wait(10);front.shutdown()
