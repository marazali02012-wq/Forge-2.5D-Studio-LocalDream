from pathlib import Path
import tempfile
import unittest
from memory_http import read_tree, summarize
from apply_memory_candidate import candidate


class MemoryAccounting(unittest.TestCase):
    def test_parent_map_counts_only_service_descendants(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for pid,cmd,values,parent in ((1,b"api",(12,10),0),(2,b"spawn_main",(50,40),1),(3,b"rig_adaptive.py",(14,11),2),(4,b"other",(999,999),0)):
                node=root/str(pid)
                node.mkdir()
                (node/"stat").write_text(f"{pid} (name with spaces) S {parent} 0 0")
                (node/"cmdline").write_bytes(cmd)
                (node/"smaps_rollup").write_text(f"Rss: {values[0]} kB\nPss: {values[1]} kB\n")
            parts, incomplete=read_tree(1,root)
            self.assertFalse(incomplete)
            self.assertEqual({k:v["pss_kib"] for k,v in parts.items()},{"api":10,"inference":40,"rig":11})

    def test_peak_uses_same_sample_and_skips_incomplete(self):
        roles={"inference":{"rss_kib":52,"pss_kib":48},"rig":{"rss_kib":21,"pss_kib":18}}
        rows=[{"roles":roles,"pss_kib":66,"rss_kib":73,"sample_s":.1,"incomplete":False},
              {"roles":{},"pss_kib":77,"rss_kib":99,"sample_s":.02,"incomplete":True},
              {"roles":{"api":{},"inference":{}},"pss_kib":38,"rss_kib":74,"sample_s":.1,"incomplete":False}]
        r=summarize(rows)
        self.assertEqual(r["peak_pss"]["pss_kib"],66)
        self.assertEqual(r["peak_rss"]["rss_kib"],74)
        self.assertEqual(r["peak_pss_during_rig_overlap"]["pss_kib"],66)
        self.assertEqual(r["incomplete_samples"],1)

    def test_candidate_rejects_wrong_source(self):
        with self.assertRaises(ValueError):
            candidate(b"incompatible source")
