"""Instrumentation for a local copy of the real Forge CPU worker."""
import functools
import json
import os
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch

import cpu_probe as engine

NAMES = ("image_encoder","transformer","detokenize","triplane_upsample")
TRACE = os.getenv("FORGE_LOCAL_PROFILE_FILE")


def generate(output, sample, resolution, relax):
    if not TRACE:
        return engine.generate(output,sample,resolution,relax)
    spans = {}
    def timed(name, function):
        @functools.wraps(function)
        def call(*args, **kwargs):
            if name in spans:
                raise RuntimeError(f"Unexpected duplicate profiling span {name}")
            start=perf_counter_ns()
            try:
                return function(*args,**kwargs)
            finally:
                spans[name]=[start,perf_counter_ns()]
        return call

    load=timed("load",engine.load_model)
    load.cache_info=engine.load_model.cache_info
    method=engine.TSR.forward

    def forward(self,*args,**kw):
        with patch.object(self.image_tokenizer,"forward",timed("image_encoder",self.image_tokenizer.forward)),              patch.object(self.backbone,"forward",timed("transformer",self.backbone.forward)),              patch.object(self.tokenizer,"detokenize",timed("detokenize",self.tokenizer.detokenize)),              patch.object(self.post_processor,"forward",timed("triplane_upsample",self.post_processor.forward)):
            return method(self,*args,**kw)

    start=perf_counter_ns()
    with patch.object(engine,"load_model",load),          patch.object(engine.TSR,"forward",timed("forward",forward)),          patch.object(engine.TSR,"extract_mesh",timed("extract",engine.TSR.extract_mesh)):
        value=engine.generate(output,sample,resolution,relax)
    finish=perf_counter_ns()
    with Path(TRACE).open("a",encoding="utf-8") as f:
        f.write(json.dumps({"start":start,"finish":finish,"spans":spans,
                            "cache_hit":value["model_reused"],"threads":engine.torch.get_num_threads()})+"\n")
    return value
