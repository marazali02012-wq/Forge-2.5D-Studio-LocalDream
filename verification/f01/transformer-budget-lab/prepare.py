"""Prepare local instrumentation by adapting two previously verified lab scripts."""
import hashlib
from pathlib import Path
import sys

r=Path(__file__).resolve().parent
expected={
    r/"prior_probe.py":"755f55a7162f6a6f2581bbd3c0329c549320c4034b50fba43bc1a774440d8a75",
    r/"prior_run.py":"2aa48fa46846f9f9bae5b20c9de28e3523a457a077ac6b990b8ea5ec9bcd8cf3",
    r/"memory_http.py":"75e290e331d5fe8387f251fae11f597f73be451020b14023f9ee86bc99a5ad12",
    Path(sys.argv[1]):"80f8f7be3f72fc07252abe76923bbe9e56c3cba7d61772cfcc678e251fbc1843",
}
if any(hashlib.sha256(path.read_bytes()).hexdigest()!=digest for path,digest in expected.items()):
    raise ValueError("Only use the exact earlier profiling and sampling helpers")
def swap(s,old,new):
    if s.count(old)!=1: raise ValueError("Expected one source anchor")
    return s.replace(old,new)
p=(r/"prior_probe.py").read_text()
p=swap(p,"from time import perf_counter_ns","from time import perf_counter_ns, process_time_ns")
p=swap(p,"from unittest.mock import patch","from unittest.mock import patch\nfrom contextlib import ExitStack")
p=swap(p,"    spans = {}",'''    spans = {}
    details = {}
    def transformer(model,*args,**kwargs):
        with ExitStack() as stack:
            for i,block in enumerate(model.transformer_blocks):
                for kind, attr in (("self_attention","attn1"),("cross_attention","attn2"),("feed_forward","ff")):
                    unit=getattr(block,attr)
                    if unit is not None:
                        tag=f"{i}:{kind}"
                        inner=unit.forward
                        def wrapped(*a, _inner=inner, _tag=tag, **kw):
                            start=perf_counter_ns()
                            result=_inner(*a,**kw)
                            if _tag in details:
                                raise RuntimeError("Duplicated transformer layer span")
                            details[_tag]=[start,perf_counter_ns()]
                            return result
                        stack.enter_context(patch.object(unit,"forward",wrapped))
            return model(*args,**kwargs)
''')
# Don't call backbone through its patched forward again: pass the bound original explicitly.
p=swap(p,"def transformer(model,*args,**kwargs):","def transformer(model,original,*args,**kwargs):")
p=swap(p,"return model(*args,**kwargs)","return original(*args,**kwargs)")
p=swap(p,"    def forward(self,*args,**kw):","""    def forward(self,*args,**kw):
        backbone_forward=self.backbone.forward
        def trace_backbone(*a,**k):
            return transformer(self.backbone,backbone_forward,*a,**k)""")
p=swap(p,'timed("transformer",self.backbone.forward)','timed("transformer",trace_backbone)')
p=swap(p,'    start=perf_counter_ns()\n    with patch','    cpu0=process_time_ns()\n    start=perf_counter_ns()\n    with patch')
p=swap(p,'    finish=perf_counter_ns()\n    with Path','    finish=perf_counter_ns()\n    cpu_s=(process_time_ns()-cpu0)/1e9\n    with Path')
p=swap(p,'"spans":spans,','"spans":spans,"transformer_details":details,\n                            "worker_cpu_s":cpu_s,')
(r/"profile_probe.py").write_text(p)
s=(r/"prior_run.py").read_text()
s=swap(s,'import shutil','import shutil\nfrom time import monotonic')
s=swap(s,'from http_ab import PINNED_IMPORTS, api_server, request_model, sha','''from http_ab_memory import PINNED_IMPORTS, api_server, request_model, sha
from memory_http import Sampler, summarize''')
s=swap(s,'def main():','''def split_transformer(trace):
    start,stop=trace["spans"]["transformer"]
    groups=("self_attention","cross_attention","feed_forward")
    expected={f"{layer}:{group}" for layer in range(16) for group in groups}
    parts=trace["transformer_details"]
    if set(parts)!=expected:
        raise ValueError("Missing transformer calls")
    ordered=sorted((ticks[0],ticks[1],tag) for tag,ticks in parts.items())
    end=start
    totals={key:0.0 for key in groups}
    for a,b,tag in ordered:
        if not end<=a<=b<=stop:
            raise ValueError("Transformer spans overlap or escape")
        end=b
        totals[tag.split(":")[1]]+=seconds(a,b)
    totals["normalization_residual_other"]=seconds(start,stop)-sum(totals.values())
    if totals["normalization_residual_other"] < 0:
        raise ValueError("Invalid transformer remainder")
    return totals


def main():''')
s=swap(s,'''    rows=[]
    with api_server(src/api.name,root/"scratch",root/"server.log") as server:
        for i,(fixture,animated) in enumerate(((a.archer,True),(a.teapot,False),(a.archer,True)),1):
            rows.append(request_model(server,fixture,animated,root/f"{i}.glb"))''',
'''    rows=[]
    windows=[]
    monitor=None
    def ready(pid):
        nonlocal monitor
        monitor=Sampler(pid)
        monitor.start()
    with api_server(src/api.name,root/"scratch",root/"server.log",started=ready) as server:
        try:
            for i,(fixture,animated) in enumerate(((a.archer,True),(a.teapot,False),(a.archer,True)),1):
                start=monotonic()
                rows.append(request_model(server,fixture,animated,root/f"{i}.glb"))
                windows.append((start,monotonic()))
        finally:
            if monitor is not None:
                monitor.stopped.set()
                monitor.join(timeout=5)
    if monitor is None or monitor.is_alive() or monitor.failure:
        raise RuntimeError("Memory sampler failed") from (monitor.failure if monitor is not None else None)
    t0=monitor.rows[0]["monotonic"]
    (root/"memory-samples.jsonl").write_text("".join(json.dumps({**r,"monotonic":r["monotonic"]-t0})+"\\n" for r in monitor.rows))''')
s=swap(s,'        row["exclusive_stage_s"]=disjoint(t,row)','''        row["exclusive_stage_s"]=disjoint(t,row)
        row["transformer_exclusive_s"]=split_transformer(t)
        row["worker_cpu_s"]=t["worker_cpu_s"]
        start,end=windows[i]
        sampled=[x for x in monitor.rows if start<=x["monotonic"] and x["monotonic"]+x["sample_s"]<=end]
        m=summarize(sampled)
        if m["samples"]<12 or bool(m["peak_pss_during_rig_overlap"]) != (row["route"]=="rig"):
            raise RuntimeError("Insufficient memory samples or missing rig")
        row["memory"]=m''')
s=swap(s,'{"threads":a.threads or 4,"jobs":rows}', '''{"threads":a.threads or 4,"jobs":rows,
        "affinity_count":len(os.sched_getaffinity(0)),
        "max_sample_start_gap_s":max(b["monotonic"]-a["monotonic"] for a,b in zip(monitor.rows,monitor.rows[1:]))}''')
(r/"budget_run.py").write_text(s)
h=Path(sys.argv[1]).read_text()
h=swap(h,"def api_server(api, tempdir, log_path):","def api_server(api, tempdir, log_path, started=None):")
h=swap(h,"            yield url, token, time.monotonic()-t",
       "            if started is not None:\n                started(p.pid)\n            yield url, token, time.monotonic()-t")
(r/"http_ab_memory.py").write_text(h)
