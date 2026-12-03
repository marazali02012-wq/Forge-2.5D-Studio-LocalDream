"""Routing for optional CPU weights never applies to CUDA."""
import unittest


class CpuLoaderTest(unittest.TestCase):
    def test_default_and_explicit_cpu_modes(self):
        from cpu_loader import selected_loader
        self.assertEqual(selected_loader("cpu", {}), "stock")
        self.assertEqual(selected_loader("cpu", {"FORGE_CPU_LOW_MEMORY":"0"}), "stock")
        self.assertEqual(selected_loader("cpu", {"FORGE_CPU_LOW_MEMORY":"1"}), "mmap")

    def test_cuda_unchanged_and_bad_cpu_value_rejected(self):
        from cpu_loader import selected_loader
        self.assertEqual(selected_loader("cuda:0", {"FORGE_CPU_LOW_MEMORY":"1"}), "stock")
        with self.assertRaises(ValueError):
            selected_loader("cpu", {"FORGE_CPU_LOW_MEMORY":"typo"})
