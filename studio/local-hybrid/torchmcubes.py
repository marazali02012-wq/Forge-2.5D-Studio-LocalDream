# Upstream imports this name before cpu_probe replaces marching_cubes with skimage.
def marching_cubes(*args, **kwargs):
 raise RuntimeError("CPU marching-cubes adapter was not initialized")
