"""Bounded Forge F01 compute probe; no model or user image is transmitted."""
import os
import time
import gradio as gr


def probe():
    report = {'actual_3d_generation': False, 'cpu_test_passed': False,
              'gpu_test_passed': False, 'gpu_available': False}
    try:
        import torch
        report['torch_version'] = str(torch.__version__)
        report['cpu_threads'] = torch.get_num_threads()
        report['logical_cpus'] = os.cpu_count()
        # Exactly representable binary fractions; bounded fixed workloads.
        with torch.inference_mode():
            a = ((torch.arange(256 * 256, dtype=torch.int64) % 17) - 8).reshape(256, 256).float() / 16
            b = a.T.contiguous()
            reference = (a.double() @ b.double()).float()
            start = time.perf_counter()
            output = a @ b
            report['cpu_ms'] = round((time.perf_counter() - start) * 1000, 3)
            report['cpu_test_passed'] = bool(torch.isfinite(output).all() and torch.allclose(reference, output, rtol=1e-5, atol=1e-6))
            report['gpu_available'] = bool(torch.cuda.is_available())
            if report['gpu_available']:
                report['gpu_name'] = torch.cuda.get_device_name(0)
                report['vram_gib'] = round(torch.cuda.get_device_properties(0).total_memory / 2**30, 2)
                report['cuda_version'] = torch.version.cuda
                report['hip_version'] = getattr(torch.version, 'hip', None)
                x, y = a.to('cuda:0'), b.to('cuda:0')
                torch.cuda.synchronize()
                start = time.perf_counter()
                z = x @ y
                torch.cuda.synchronize()
                report['gpu_ms'] = round((time.perf_counter() - start) * 1000, 3)
                got = z.cpu()
                report['gpu_max_abs_error'] = float((reference - got).abs().max())
                report['gpu_test_passed'] = bool(z.is_cuda and torch.isfinite(got).all() and torch.allclose(reference, got, rtol=1e-5, atol=1e-6))
    except Exception as exc:
        report['error_type'] = type(exc).__name__
    return report


def build():
    with gr.Blocks(title='Forge F01 Compute Test') as demo:
        gr.Markdown('# Forge F01 — CPU / GPU testi\nBu sayfa yalnızca hesaplama erişimini ölçer; 3D üretim testi değildir.')
        button = gr.Button('Hesaplama testini başlat', variant='primary')
        report = gr.JSON(label='Test sonucu')
        button.click(probe, outputs=report, api_name='compute_probe', concurrency_limit=1)
    return demo


if __name__ == '__main__':
    build().launch(server_name='0.0.0.0', server_port=7860, share=False)
