import tempfile,unittest
from pathlib import Path
from engine_adapter import asset_paths,validate_mesh
class Adapter(unittest.TestCase):
 def test_missing_local_assets(self):
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(FileNotFoundError):asset_paths(Path(d))
 def test_required_local_layout(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"hunyuan3d-dit-v2-0";p.mkdir();(p/"config.yaml").write_text("test");(p/"model.fp16.safetensors").write_bytes(b"contract fixture only")
   self.assertEqual(len(asset_paths(Path(d))),2)
 def test_empty_mesh_is_not_success(self):
  class Empty: vertices=[];faces=[]
  with self.assertRaises(ValueError):validate_mesh(Empty())
if __name__=="__main__":unittest.main()
