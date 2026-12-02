"""Run one CPU inference at a time in a killable, reusable child process."""
import multiprocessing
import os


def _serve(channel):
    os.environ.pop("FORGE_API_TOKEN", None)
    try:
        from cpu_probe import generate
        while True:
            try:
                request = channel.recv()
            except EOFError:
                return
            try:
                result = generate(*request)
            except Exception as error:
                channel.send((False, type(error).__name__))
                return
            channel.send((True, {"load_seconds": result["load_seconds"], "model_reused": result["model_reused"]}))
    finally:
        channel.close()


class InferenceWorker:
    """Called under the API's generation lock. Only the immutable model cache survives a request."""

    def __init__(self):
        self.process = None
        self.channel = None

    def close(self):
        if self.channel is not None:
            self.channel.close()
            self.channel = None
        if self.process is not None:
            if self.process.is_alive():
                self.process.terminate()
                self.process.join(2)
                if self.process.is_alive():
                    self.process.kill()
            self.process.join()
            self.process.close()
            self.process = None

    def generate(self, output, sample, resolution, relax, timeout=300):
        if self.process is None or not self.process.is_alive():
            self.close()
            context = multiprocessing.get_context("spawn")
            self.channel, child = context.Pipe()
            self.process = context.Process(target=_serve, args=(child,), daemon=True)
            try:
                self.process.start()
            finally:
                child.close()
        try:
            self.channel.send((str(output), str(sample), resolution, relax))
            if not self.channel.poll(timeout):
                raise TimeoutError("mesh inference timed out")
            ok, result = self.channel.recv()
            if not ok:
                raise RuntimeError("mesh inference failed: " + result)
            return result
        except (EOFError, BrokenPipeError, ConnectionError) as error:
            self.close()
            raise RuntimeError("mesh worker stopped") from error
        except (TimeoutError, RuntimeError):
            self.close()
            raise
