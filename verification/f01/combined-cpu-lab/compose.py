"""Adapt the pinned lab runner without changing a served installation."""
from pathlib import Path
from hashlib import sha256

root=Path(__file__).resolve().parent
prior=root/"budget_run.py"
if sha256(prior.read_bytes()).hexdigest()!="cb262cad2dc212c07bfc6fd8897ad963ebab1543405b805e7e8bd844e5ce8d46":
    raise ValueError("Use the verified budget harness")
s=prior.read_text()
def edit(a,b):
    global s
    if s.count(a)!=1: raise ValueError("Unexpected runner anchor")
    s=s.replace(a,b)
edit('from memory_http import Sampler, summarize',
     'from memory_http import Sampler, summarize\nfrom apply_memory_candidate import candidate')
edit('    a=p.parse_args()','''    p.add_argument("--arm",choices=("stock","mmap"),required=True)
    a=p.parse_args()
    if (a.threads,a.arm) not in ((4,"stock"),(6,"mmap")):
        p.error("Use the two predetermined profiles: 4/stock, 6/mmap")''')
edit('    if a.threads==6:\n        probe=src/"cpu_probe.py"',
     '''    if a.arm=="mmap":
        probe=src/"cpu_probe.py"
        probe.write_bytes(candidate(probe.read_bytes()))''')
edit('{"threads":a.threads or 4,"jobs":rows,','{"threads":a.threads or 4,"loader":a.arm,"jobs":rows,')
compile(s,"combo_run.py","exec")
(root/"combo_run.py").write_text(s)
