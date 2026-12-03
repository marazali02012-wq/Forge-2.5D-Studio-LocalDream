import unittest
from unittest.mock import patch

import torch
from tsr.models import nerf_renderer as renderer


class Probe(torch.nn.Module):
    def forward(self, x):
        channels = torch.cat((x.sum(dim=-1, keepdim=True), x[:, :3]), dim=-1)
        return {"density": channels[..., :1], "features": channels[..., 1:]}


class DenseGridContract(unittest.TestCase):
    def test_density_matches_full_path_and_only_full_path_activates_color(self):
        r = renderer.TriplaneNeRFRenderer({"radius":1.0,"color_activation":"sigmoid","density_activation":"exp"})
        points = torch.linspace(-.9,.9, 24).reshape(2,4,3)
        plane = torch.linspace(-.6,.6, 3*4*5*5).reshape(3,4,5,5)
        decoder = Probe()
        get_activation = renderer.get_activation
        for chunk in (0,3,4096):
            r.set_chunk_size(chunk)
            with self.subTest(chunk=chunk), torch.inference_mode():
                full = r.query_triplane(decoder, points, plane)
                with patch.object(renderer, "get_activation", wraps=get_activation) as looked_up:
                    dense = r.query_triplane(decoder, points, plane, density_only=True)
                self.assertEqual(set(dense), {"density","density_act"})
                self.assertEqual([c.args for c in looked_up.call_args_list], [(r.cfg.density_activation,)])
                self.assertTrue(torch.equal(dense["density"],full["density"]))
                self.assertTrue(torch.equal(dense["density_act"],full["density_act"]))
                self.assertEqual(full["color"].shape,(2,4,3))
                self.assertTrue(torch.equal(full["color"],r.query_triplane(decoder, points, plane)["color"]))


if __name__ == "__main__":
    unittest.main()
