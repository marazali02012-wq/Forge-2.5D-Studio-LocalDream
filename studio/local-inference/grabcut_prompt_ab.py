"""Offline A/B on real prompt masks. Truth is used only for scoring."""
import argparse, json, time, resource
from pathlib import Path
import cv2 as cv
import numpy as np
from PIL import Image


def read_mask(path):
    return np.asarray(Image.open(path).convert('L')) >= 128


def refine(rgb, initial, points):
    if initial.shape != rgb.shape[:2] or not initial.any() or initial.all():
        raise ValueError('invalid initial mask')
    mask = np.where(initial, cv.GC_PR_FGD, cv.GC_PR_BGD).astype(np.uint8)
    for x, y, label in points:
        if not (0 <= x < mask.shape[1] and 0 <= y < mask.shape[0] and label in (0, 1)):
            raise ValueError('invalid prompt')
        mask[y, x] = cv.GC_FGD if label else cv.GC_BGD
    cv.grabCut(cv.cvtColor(rgb, cv.COLOR_RGB2BGR), mask, None,
               np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64),
               3, cv.GC_INIT_WITH_MASK)
    return (mask == cv.GC_FGD) | (mask == cv.GC_PR_FGD)


def metrics(mask, truth, points):
    return {'iou': float((mask & truth).sum() / max(1, (mask | truth).sum())),
            'recall': float((mask & truth).sum() / max(1, truth.sum())),
            'clicks_correct': all(bool(mask[y, x]) == bool(label) for x, y, label in points)}


def main(root):
    cv.setNumThreads(2)
    reports = {}
    for folder in sorted(root.iterdir()):
        if not (folder / 'prompt-report.json').is_file():
            continue
        rgb = np.asarray(Image.open(folder / 'input.png').convert('RGB'))
        points = json.loads((folder / 'points.json').read_text())
        truth = read_mask(folder / 'truth.png')
        h, w = truth.shape
        sheet = Image.new('RGB', (w * 6, h))
        for col, mask in enumerate([None, truth]):
            im = Image.fromarray(rgb)
            if mask is not None:
                im.paste((30, 200, 80), (0, 0, w, h), Image.fromarray(mask.astype(np.uint8) * 100))
            sheet.paste(im, (col*w, 0))
        reports[folder.name] = {}
        for i, name in enumerate(('sam2', 'efficient')):
            original = read_mask(folder / (name + '.png'))
            cv.setRNGSeed(42)
            t = time.perf_counter()
            result = refine(rgb, original, points)
            elapsed = time.perf_counter() - t
            reports[folder.name][name] = {'original': metrics(original, truth, points),
                                          'refined': metrics(result, truth, points), 'seconds': elapsed}
            Image.fromarray(result.astype(np.uint8)*255).save(folder / (name+'-grabcut.png'))
            for j, mask in enumerate((original, result)):
                im = Image.fromarray(rgb)
                im.paste((30, 200, 80), (0, 0, w, h), Image.fromarray(mask.astype(np.uint8)*100))
                sheet.paste(im, ((2+i*2+j)*w, 0))
        sheet.save(folder / 'grabcut-comparison.png')
    if not reports:
        raise ValueError('no benchmark cases found')
    report = {'opencv': cv.__version__, 'peak_process_rss_mib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024, 'cases': reports}
    (root/'grabcut-report.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('root', type=Path); main(p.parse_args().root)
