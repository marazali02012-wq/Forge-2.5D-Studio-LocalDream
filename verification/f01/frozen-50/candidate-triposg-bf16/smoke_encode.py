import json, resource, time
from pathlib import Path
import torch
from transformers import Dinov2Model, BitImageProcessor
from triposg_cpu import rgba_to_engine_input
torch.set_num_threads(6);torch.set_num_interop_threads(1)
t=time.monotonic()
p=Path('weights')
model=Dinov2Model.from_pretrained(p/'image_encoder_dinov2',torch_dtype=torch.bfloat16,local_files_only=True,use_safetensors=True,low_cpu_mem_usage=True).eval()
x=BitImageProcessor.from_pretrained(p/'feature_extractor_dinov2',local_files_only=True)(images=rgba_to_engine_input('cage-frozen-alpha.png'),return_tensors='pt').pixel_values.bfloat16()
with torch.inference_mode(), torch.autocast("cpu",dtype=torch.bfloat16,cache_enabled=False):
    e=model(x).last_hidden_state
assert e.dtype==torch.bfloat16 and e.isfinite().all()
print(json.dumps({'seconds':round(time.monotonic()-t,2),'max_rss_mib':round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,1),'dtype':str(e.dtype),'shape':list(e.shape),'minimum':float(e.min()),'maximum':float(e.max()),'image':'frozen case 50, exact stock alpha'}))
