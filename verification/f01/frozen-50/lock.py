"""Freeze 50 audited inputs. Keep the earlier 28 rows unmodified."""
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
import hashlib,json,re,shutil,sys
p=Path(sys.argv[1]);q=p/"second";photos=p/"frozen_photos";photos.mkdir(exist_ok=True)
base=json.loads((p/"prospective-draft.json").read_text())["items"]
pool={x["id"]:x for x in json.loads((q/"pool.json").read_text())}
rows=list(base); n1=len(rows); assert n1==28
for line in (q/"selected.tsv").read_text().splitlines():
 if not line or line.startswith("#"):continue
 oid,c1,c2=line.split("\t")
 x=pool[oid].copy()
 assert len(c1)>6 and len(c2)>6 and c1!=c2
 assert x["license"] in ("CC0","CC0 1.0","Public domain") or (re.fullmatch(r"CC BY(?:-SA)? (?:2\.0|2\.5|3\.0|4\.0)",x["license"]) and x["license_url"] and x["credit"])
 x["visible_features"]=[c1,c2];x["quality_result"]=None
 rows.append(x)
target={"insan":10,"hayvan":10,"ev_esyasi":10,"mekanik":10,"bilesik_ve_ince":10}
assert len(rows)==50 and Counter(x["group"] for x in rows)==target
assert len({(x["group"],x["slot"]) for x in rows})==50
assert len({x["sha256"] for x in rows})==len({x["id"] for x in rows})==len({x["link"] for x in rows})==50
for i,x in enumerate(rows):
 src=(p/"pool" if i<n1 else q/"pool")/x["photo"]
 assert hashlib.sha256(src.read_bytes()).hexdigest()==x["sha256"]
 shutil.copyfile(src,photos/x["photo"])
 assert hashlib.sha256((photos/x["photo"]).read_bytes()).hexdigest()==x["sha256"]
doc={"schema_version":1,"frozen_at_utc":datetime.now(timezone.utc).isoformat(),"acceptance_goal":45,"count":50,"class_balance":target,
     "counting_rule":"Only subsequent fixed protocol scores count. Two mask A/B images were predeclared; exploratory outputs are not added as automatic successes. Earlier four difficult pilot objects remain separate.",
     "rank_policy":"Same order, fail/blocked entries retained; started is not accepted.",
     "fixtures":rows}
file=p/"F01_COHORT_50.json"
with file.open("x") as f:f.write(json.dumps(doc,ensure_ascii=False,indent=2)+"\n")
with (p/"F01_ATTRIBUTION.tsv").open("w") as f:
 f.write("image\tsha256\tcredit\tlicense\tlicense_url\tobject_url\n")
 for x in rows:
  fields=(x["photo"],x["sha256"],x.get("credit") or x.get("source") or "The Metropolitan Museum of Art",x["license"],x.get("license_url") or ("https://creativecommons.org/publicdomain/zero/1.0/" if x["license"]=="CC0" else ""),x["link"])
  f.write("\t".join(" ".join(y.split()) for y in fields)+"\n")
print(hashlib.sha256(file.read_bytes()).hexdigest(),len(rows),target)
