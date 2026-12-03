"""Conservative lab-only Forge resource selector. Never changes quotas."""
from dataclasses import dataclass
from pathlib import Path
import os
import re

GIB=1024**3
MOUNT="/sys/fs/cgroup"


@dataclass(frozen=True)
class Budgets:
    affinity: int | None
    cpu_quota_threads: int | None
    ram_ceiling: int | None
    ram_headroom: int | None


@dataclass(frozen=True)
class Profile:
    threads: int
    loader: str
    reason: str


def choose(b: Budgets, opt_in: bool, verified_host: bool) -> Profile:
    signals=[x for x in (b.affinity,b.cpu_quota_threads) if x is not None and x>0]
    normal=min(4,*signals) if signals else 4
    if not opt_in:
        return Profile(normal,"stock","experiment_off")
    if not verified_host:
        return Profile(normal,"stock","host_not_verified")
    if b.affinity is None or b.cpu_quota_threads is None:
        return Profile(normal,"stock","cpu_budget_unknown")
    if min(b.affinity,b.cpu_quota_threads)<6:
        return Profile(normal,"stock","cpu_budget_too_small")
    if b.ram_ceiling is None or b.ram_headroom is None:
        return Profile(normal,"stock","memory_budget_unknown")
    if not 4*GIB<=b.ram_headroom<=b.ram_ceiling or b.ram_ceiling<5*GIB:
        return Profile(normal,"stock","memory_budget_too_small")
    return Profile(6,"mmap","bounded_experiment")


def unsigned(text):
    if re.fullmatch(r"(?:0|[1-9][0-9]{0,19})",text) is None:
        raise ValueError("Invalid resource number")
    return int(text)


def read_limits(membership, mountinfo, root=Path(MOUNT)):
    """Return finite visible bounds only; a fully unlimited or obscured hierarchy is unknown."""
    entries=[]
    for line in mountinfo.splitlines():
        pre, sep, post=line.partition(" - ")
        fields=pre.split()
        if sep and len(fields)>=6:
            entries.append((fields[3],fields[4],post.split()[:1]))
    target=[e for e in entries if e[1]==MOUNT]
    unknown=(None,None,None)
    if target!=[("/",MOUNT,["cgroup2"])] or any(e[1].startswith(MOUNT+"/") for e in entries):
        return unknown
    paths=[line[3:] for line in membership.splitlines() if line.startswith("0::")]
    if len(paths)!=1 or not paths[0].startswith("/") or paths[0]=="/":
        return unknown
    parts=paths[0][1:].split("/")
    if any(not p or p in (".","..") or "\\" in p or any(ord(c)<32 for c in p) for p in parts):
        return unknown
    levels=[root.joinpath(*parts[:i]) for i in range(1,len(parts)+1)]
    try:
        if any(d.is_symlink() or not d.is_dir() for d in levels):
            return unknown
    except OSError:
        return unknown
    cpu_ok=ram_ok=True
    cpus, limits, free=[],[],[]
    for node in levels:
        try:
            q,p=(node/"cpu.max").read_text().split()
            period=unsigned(p)
            if period<=0:
                raise ValueError("invalid period")
            if q!="max":
                quota=unsigned(q)
                if quota<=0:
                    raise ValueError("invalid quota")
                cpus.append(max(1,quota//period))
        except (OSError,ValueError):
            cpu_ok=False
        try:
            hard, high=((node/f).read_text().strip() for f in ("memory.max","memory.high"))
            bounds=[unsigned(x) for x in (hard,high) if x!="max"]
            if bounds:
                limit=min(bounds)
                used=unsigned((node/"memory.current").read_text().strip())
                limits.append(limit)
                free.append(max(0,limit-used))
        except (OSError,ValueError):
            ram_ok=False
    return (min(cpus) if cpu_ok and cpus else None,
            min(limits) if ram_ok and limits else None,
            min(free) if ram_ok and free else None)


def detect():
    try: affinity=len(os.sched_getaffinity(0)) or None
    except (OSError,AttributeError): affinity=None
    try:
        limits=read_limits(Path("/proc/self/cgroup").read_text(),Path("/proc/self/mountinfo").read_text())
    except OSError:
        limits=(None,None,None)
    return Budgets(affinity,*limits)
