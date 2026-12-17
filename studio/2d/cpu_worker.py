"""Single private CPU render. Install pinned dependencies and model locally first."""
import argparse
import json
from pathlib import Path

import torch
from diffusers import StableDiffusionPipeline, DPMSolverMultistepScheduler
from PIL import Image

p=argparse.ArgumentParser()
p.add_argument('--model-dir',type=Path,required=True)
p.add_argument('--input',type=Path,required=True)
p.add_argument('--output',type=Path,required=True)
p.add_argument('--steps',type=int,required=True)
p.add_argument('--threads',type=int,required=True)
a=p.parse_args()
x=json.loads(a.input.read_text(encoding='utf-8'))
prompt,width,height,seed=(x[k] for k in ('prompt','width','height','seed'))
if (not isinstance(prompt,str) or not prompt.strip() or len(prompt.encode())>1600
    or not all(type(n) is int and 256<=n<=512 and n%8==0 for n in (width,height))
    or type(seed) is not int or not 0<=seed<=2147483647
    or not 4<=a.steps<=24 or not 1<=a.threads<=16):
    raise ValueError('invalid arguments')
torch.set_num_threads(a.threads)
torch.set_num_interop_threads(2)
pipe=StableDiffusionPipeline.from_pretrained(
    str(a.model_dir.resolve()), local_files_only=True, use_safetensors=True,
    torch_dtype=torch.float32,
).to('cpu')
pipe.scheduler=DPMSolverMultistepScheduler.from_config(pipe.scheduler.config)
pipe.set_progress_bar_config(disable=True)
image=pipe(prompt=prompt,width=width,height=height,num_inference_steps=a.steps,
    negative_prompt='text, lettering, watermark, blurry, extra limbs',
    generator=torch.Generator('cpu').manual_seed(seed)).images[0]
if image.size!=(width,height):
    raise RuntimeError('output dimensions mismatch')
image.save(a.output,format='PNG')
# Fully decode the written image before returning success.
with Image.open(a.output) as output:
    output.load()
    if output.size!=(width,height) or output.format!='PNG':
        raise RuntimeError('invalid output')
