from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from resource_policy import Budgets, choose, read_limits

G=1024**3
MOUNT="24 20 0:53 / /sys/fs/cgroup rw,nosuid - cgroup2 cgroup rw\n"
MEMBERSHIP="0::/parent/leaf\n"

class SelectorTests(unittest.TestCase):
    def test_default_stays_stock_even_on_known_roomy_hardware(self):
        self.assertEqual(choose(Budgets(9,8,8*G,7*G),False,True).threads,4)
        self.assertEqual(choose(Budgets(9,8,8*G,7*G),False,True).loader,"stock")
    def test_opt_in_only_exactly_supported_and_known(self):
        b=Budgets(9,8,8*G,7*G)
        self.assertEqual(choose(b,True,True).threads,6)
        self.assertEqual(choose(b,True,False).threads,4)
    def test_real_affinity_limits_standard_fallback(self):
        b=Budgets(2,None,None,None)
        self.assertEqual((choose(b,True,True).threads,choose(b,True,True).loader),(2,"stock"))
    def test_low_quota_caps_even_default(self):
        self.assertEqual(choose(Budgets(9,2,None,None),False,True).threads,2)
        self.assertEqual(choose(Budgets(9,1,None,None),True,True).threads,1)
    def test_missing_quota_incomplete_affinity_or_memory_disables_fast(self):
        for b in (Budgets(9,None,8*G,7*G),Budgets(None,8,8*G,7*G),
                  Budgets(9,8,None,None),Budgets(9,8,4*G,4*G),Budgets(9,8,8*G,3*G)):
            with self.subTest(b=b):
                self.assertNotEqual(choose(b,True,True).threads,6)

class HierarchyTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        (self.root/"parent/leaf").mkdir(parents=True)
        self.put("parent","690000 100000",str(8*G),str(7*G),str(G))
        self.put("parent/leaf","max 100000","max","max",str(G))
    def put(self,name,cpu,mem,high,current):
        d=self.root/name
        for fn,v in {"cpu.max":cpu,"memory.max":mem,"memory.high":high,"memory.current":current}.items():
            (d/fn).write_text(v+"\n")
    def test_parent_limit_and_high_are_applied(self):
        self.assertEqual(read_limits(MEMBERSHIP,MOUNT,self.root),(6,7*G,6*G))
    def test_missing_or_bad_leaf_does_not_discard_other_resource_signal(self):
        (self.root/"parent/leaf/cpu.max").write_text("6 0")
        self.assertEqual(read_limits(MEMBERSHIP,MOUNT,self.root),(None,7*G,6*G))
    def test_limit_exhaustion_disables_fast(self):
        (self.root/"parent/memory.current").write_text(str(9*G))
        self.assertEqual(read_limits(MEMBERSHIP,MOUNT,self.root),(6,7*G,0))
    def test_submounted_or_hidden_hierarchy_stays_unknown(self):
        sub=MOUNT+"26 24 0:55 / /sys/fs/cgroup/parent rw - tmpfs tmpfs rw\n"
        for mount in (sub,MOUNT.replace("0:53 / ","0:53 /hidden "), ""):
            self.assertEqual(read_limits(MEMBERSHIP,mount,self.root),(None,None,None))
    def test_traversal_and_duplicate_v2_are_rejected(self):
        for membership in ("0::/parent/../leaf\n",MEMBERSHIP+MEMBERSHIP,"0::/\n"):
            self.assertEqual(read_limits(membership,MOUNT,self.root),(None,None,None))
    def test_subcore_quota_floors_conservatively(self):
        (self.root/"parent/leaf/cpu.max").write_text("50000 100000")
        self.assertEqual(read_limits(MEMBERSHIP,MOUNT,self.root)[0],1)

if __name__=="__main__": unittest.main()
