"""Test that capacity reports cannot measure only the queue supervisor."""
import tempfile
import unittest
from pathlib import Path


class BenchmarkMemoryTest(unittest.TestCase):
    def test_missing_inference_never_certifies_supervisor_memory(self):
        from benchmark_memory import MemorySamples
        m = MemorySamples()
        m.add({1: {"rss":1100, "hwm":1120, "pss":650, "inference":False}})
        result = m.summary()
        self.assertEqual(result["inference_samples"], 0)
        self.assertIsNone(result["sampled_tree_rss_kib_max"])
        self.assertIsNone(result["sampled_tree_pss_kib_max"])

    def test_tree_includes_children_of_nonleader_thread(self):
        from benchmark_memory import snapshot
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p/"11/task/19").mkdir(parents=True)
            (p/"23/task/23").mkdir(parents=True)
            (p/"11/task/19/children").write_text("23 ")
            (p/"23/task/23/children").write_text("")
            runtime = Path("/runtime")
            (p/"11/cmdline").write_bytes(b"python\0queue.py\0")
            (p/"23/cmdline").write_bytes(b"python\0-I\0/runtime/worker.py\0")
            for pid, rss in ((11, 200), (23, 15000)):
                (p/str(pid)/"status").write_text(f"VmRSS:\t{rss} kB\nVmHWM:\t{rss+10} kB\n")
            got = snapshot(11, runtime, proc=p)
            self.assertEqual(set(got), {11,23})
            self.assertTrue(got[23]["inference"])

    def test_partial_pss_cannot_pass_as_tree_total(self):
        from benchmark_memory import MemorySamples
        m = MemorySamples()
        m.add({1: {"rss":300, "hwm":400, "pss":200, "inference":False},
               2: {"rss":500, "hwm":560, "pss":None, "inference":True}})
        result = m.summary()
        self.assertEqual(result["sampled_tree_rss_kib_max"], 800)
        self.assertEqual(result["inference_hwm_kib_max"], 560)
        self.assertIsNone(result["sampled_tree_pss_kib_max"])
        self.assertEqual(result["complete_pss_samples"], 0)

    def test_hidden_children_can_be_recovered_from_ppid(self):
        from benchmark_memory import snapshot
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            for pid, parent in ((11, 1), (23, 11), (24, 1)):
                d = p / str(pid)
                d.mkdir()
                (d/"stat").write_text(f"{pid} (a cmd with ) marker) S {parent} 0 0")
                (d/"status").write_text("VmRSS:\t15000 kB\nVmHWM:\t16000 kB\n")
            (p/"23/cmdline").write_bytes(b"python\0/runtime/worker.py\0")
            rows = snapshot(11, "/runtime", proc=p)
            self.assertEqual(set(rows), {11, 23})
            self.assertTrue(rows[23]["inference"])
