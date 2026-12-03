"""Explicit CPU-only opt-in. The stock path is always the default."""

def selected_loader(device, env):
    if device != "cpu":
        return "stock"
    value = env.get("FORGE_CPU_LOW_MEMORY", "0")
    if value not in ("0","1"):
        raise ValueError("FORGE_CPU_LOW_MEMORY must be 0 or 1")
    return "mmap" if value == "1" else "stock"
