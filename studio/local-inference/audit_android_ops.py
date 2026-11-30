"""Inspect the real pinned encoder/decoder graph; no GPU claims from static analysis."""
import argparse, collections, json, urllib.request, subprocess, sys
from pathlib import Path
import onnx
from probe_full_int8 import download, REPO, BASE, NAMES

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--weights",type=Path,required=True);a=ap.parse_args()
    a.out.mkdir(parents=True,exist_ok=True);a.weights.mkdir(parents=True,exist_ok=True)
    rev="01b2f1add36601f964a89fd8a3159919ced4aa40"
    with urllib.request.urlopen(f"{BASE}/api/models/{REPO}/revision/{rev}?blobs=true",timeout=60) as response:
        meta=json.loads(response.read(2_000_000))
    if meta["sha"]!=rev:raise ValueError("revision mismatch")
    items={x["rfilename"]:x for x in meta["siblings"]}
    reports=[]
    for name in NAMES:
        path,info=download(rev,items[name],a.weights)
        model=onnx.load(str(path),load_external_data=False)
        counts=collections.Counter((n.domain or "ai.onnx")+"::"+n.op_type for n in model.graph.node)
        if any(t.data_location==onnx.TensorProto.EXTERNAL for t in model.graph.initializer):raise ValueError("unexpected external data")
        tensors=collections.Counter(onnx.TensorProto.DataType.Name(t.data_type) for t in model.graph.initializer)
        info.update(nodes=len(model.graph.node),operators=dict(counts.most_common()),initializer_dtypes=dict(tensors),opsets={o.domain or "ai.onnx":o.version for o in model.opset_import})
        del model
        proc=subprocess.run([sys.executable,"-m","onnxruntime.tools.check_onnx_model_mobile_usability",str(path)],capture_output=True,text=True,timeout=180)
        report_path=a.out/(name+".mobile.txt")
        report_path.write_text(proc.stdout+"\n"+proc.stderr)
        info["mobile_checker_exit"]=proc.returncode
        info["mobile_checker_report"]=report_path.name
        print(name,json.dumps(info),flush=True)
        print(report_path.read_text(),flush=True)
        reports.append(info)
    (a.out/"operator-report.json").write_text(json.dumps({"revision":rev,"models":reports,"physical_android_test":False,"gpu_test":False,"static_only":True},indent=2))
    if any(x["mobile_checker_exit"]!=0 for x in reports):raise SystemExit("mobile checker failed")
if __name__=="__main__":main()
