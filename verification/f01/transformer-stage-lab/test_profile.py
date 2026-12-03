import unittest
from profile_run import disjoint

NS=1_000_000_000

def trace():
    ranges={"load":(1,2),"forward":(3,12),"image_encoder":(4,5),"transformer":(5,10),
            "detokenize":(10,10.5),"triplane_upsample":(10.5,11),"extract":(13,15)}
    return {"start":0,"finish":16*NS,"spans":{k:[int(a*NS),int(b*NS)] for k,(a,b) in ranges.items()}}

ROW={"mesh_ms":17000,"rig_ms":3000,"post_to_headers_s":21,"download_s":.2,"verify_write_s":.3}


class ExclusiveTimings(unittest.TestCase):
    def test_sum_does_not_count_nested_intervals_twice(self):
        d=disjoint(trace(),ROW)
        self.assertAlmostEqual(sum(d.values()),21.5)
        self.assertEqual(d["transformer"],5)
        self.assertEqual(d["forward_other"],2)
        self.assertEqual(d["worker_between_stages"],2)

    def test_overlapping_children_fail(self):
        t=trace()
        t["spans"]["image_encoder"][1]=6*NS
        with self.assertRaises(ValueError):
            disjoint(t,ROW)

    def test_outside_parent_fails(self):
        t=trace()
        t["spans"]["triplane_upsample"][1]=15*NS
        with self.assertRaises(ValueError):
            disjoint(t,ROW)

    def test_missing_measurement_fails(self):
        t=trace()
        del t["spans"]["transformer"]
        with self.assertRaises(ValueError):
            disjoint(t,ROW)

    def test_child_longer_than_http_mesh_fails(self):
        with self.assertRaises(ValueError):
            disjoint(trace(),dict(ROW,mesh_ms=15000))
