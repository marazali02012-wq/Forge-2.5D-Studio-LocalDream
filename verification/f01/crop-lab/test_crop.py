from crop_ab import patch_probe
import unittest

class CropGuard(unittest.TestCase):
    anchor = b"canvas=max(size,int(np_ceil(size/0.85)))"

    def test_control_identity(self):
        self.assertEqual(patch_probe(self.anchor,85),self.anchor)

    def test_candidates_change_only_ratio(self):
        for ratio in (78,90):
            with self.subTest(ratio=ratio):
                x=b"# pre\n"+self.anchor+b"\n# post"
                self.assertEqual(patch_probe(x,ratio),x.replace(b"0.85",f"0.{ratio}".encode()))

    def test_rejects_unknown_or_ambiguous_input(self):
        for raw, ratio in [(self.anchor,79),(self.anchor*2,85),(b"",90)]:
            with self.subTest(raw=raw,ratio=ratio),self.assertRaises(ValueError):
                patch_probe(raw,ratio)
if __name__=="__main__":
    unittest.main()
