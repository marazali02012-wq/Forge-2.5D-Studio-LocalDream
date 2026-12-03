"""The acceptance gate must not confuse visibility, fallback and real CUDA."""
import unittest


class AcceptanceTest(unittest.TestCase):
    def test_cpu_output_cannot_pass_cuda_lane(self):
        from gpu_acceptance import checked_backend
        manager={"requested":"auto","selected":"cpu","first_selected":"cpu","actual_production":True}
        worker={"device":"cpu","real_generation":True,"vertices":12,"faces":10}
        with self.assertRaises(ValueError):
            checked_backend(manager,worker,wanted="cuda")

    def test_cuda_lane_requires_matching_worker_and_no_fallback(self):
        from gpu_acceptance import checked_backend
        manager={"requested":"cuda","selected":"cuda:0","first_selected":"cuda:0","actual_production":True,"fallback_reason":None}
        worker={"device":"cuda:0","real_generation":True,"vertices":12,"faces":10}
        self.assertEqual(checked_backend(manager,worker,wanted="cuda"),"cuda:0")
        for candidate in (worker|{"device":"cpu"},worker|{"real_generation":False},worker|{"faces":0}):
            with self.assertRaises(ValueError):
                checked_backend(manager,candidate,wanted="cuda")

    def test_hidden_device_cpu_lane_requires_unavailable_gpu(self):
        from gpu_acceptance import checked_backend
        manager={"requested":"auto","selected":"cpu","first_selected":"cpu","actual_production":True,
                 "fallback_reason":None,"gpu_probe":{"backend":"cuda","devices":[]}}
        worker={"device":"cpu","real_generation":True,"vertices":12,"faces":10}
        self.assertEqual(checked_backend(manager,worker,wanted="cpu-hidden"),"cpu")
        manager["gpu_probe"]["devices"]=[{"index":0,"usable":True}]
        with self.assertRaises(ValueError):
            checked_backend(manager,worker,wanted="cpu-hidden")
