import unittest
from budget_run import split_transformer

NS=10**9
GROUPS=("self_attention","cross_attention","feed_forward")

def record():
    details={}
    for i in range(16):
        for j,g in enumerate(GROUPS):
            t=i*4+j
            details[f"{i}:{g}"]=[t*NS,(t+1)*NS]
    return {"spans":{"transformer":[0,64*NS]},"transformer_details":details}

class Substage(unittest.TestCase):
    def test_partition(self):
        o=split_transformer(record())
        self.assertEqual(o,dict.fromkeys((*GROUPS,"normalization_residual_other"),16))

    def test_duplicate_intervals_are_not_added(self):
        r=record()
        r["transformer_details"]["0:feed_forward"]=[0,NS]
        with self.assertRaises(ValueError):
            split_transformer(r)

    def test_missing_layer_fails(self):
        r=record()
        del r["transformer_details"]["15:cross_attention"]
        with self.assertRaises(ValueError):
            split_transformer(r)

    def test_outside_parent_fails(self):
        r=record()
        r["transformer_details"]["15:feed_forward"]=[64*NS,65*NS]
        with self.assertRaises(ValueError):
            split_transformer(r)
