"""Opt-in diagnostic. Intended exclusively for the pinned local HTTP worker."""

def eligible(flag, bind, route, resolution):
    return (flag=="1" and bind=="127.0.0.1" and resolution=="128" and
            route in ("/v1/generate","/v1/generate?resolution=128"))

def maybe_linear(raw, fits_editor):
    # Invoked after reading the pinned worker's generated.glb. Never from input,
    # a relay/provider GLB, rig output, or the LOD fallback path.
    if len(raw)>8_000_000:
        return raw
    try:
        from compact import make
        candidate,_=make(raw,16)
        if len(candidate)<=8_000_000 and fits_editor(candidate):
            return candidate
    except (ImportError, OSError, ValueError, KeyError, TypeError, IndexError, RuntimeError):
        # The diagnostic may fail independently; preserve the original response.
        pass
    return raw
