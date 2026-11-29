// F01.10 tap-to-select (user decision 2026-11-30). When the automatic mask picks the paper or
// frame (line drawings: the figure's inside is the paper's colour), the user taps the object and
// SAM2.1 tiny (Apache-2.0) cuts it out in the browser. The result is a transparent PNG, sent
// through the existing, tested user cut-out path: no server, Kaggle or Worker change, and the
// image never leaves the phone for this step. Library and weights load only when used.
// transformers.js 4.3.2 (Apache-2.0); SAM2.1 tiny fp16 ONNX (~77 MB): on the F01.10 drawing its
// cut-out matched the Python SAM2 cut-out at IoU 0.961 (int8: 0.854, fp32 0.960 at 155 MB).
const TAP_LIB = 'https://cdn.jsdelivr.net/npm/@huggingface/transformers@4.3.2';
const TAP_MODEL = 'onnx-community/sam2.1-hiera-tiny-ONNX';
const TAP_MAX_SIDE = 2048;                 // working resolution; the server rescales anyway
let forgeTapCutout = null;                 // {file, blob}: replaces that exact upload in kaggle_jobs.js
const tap = {file: null, image: null, points: [], negative: false, masks: null, choice: -1, sam: null};

function tapStatus(text) { $('forgeTapStatus').textContent = text; }

function tapDraw() {
  const canvas = $('forgeTapCanvas');
  const ctx = canvas.getContext('2d');
  ctx.drawImage(tap.image, 0, 0, canvas.width, canvas.height);
  if (tap.masks && tap.choice >= 0) {
    const {data, width, height} = tap.masks[tap.choice];
    const overlay = new ImageData(width, height);
    for (let i = 0; i < data.length; i++) if (!data[i]) overlay.data.set([10, 14, 20, 170], i * 4);
    const layer = document.createElement('canvas');
    layer.width = width; layer.height = height;
    layer.getContext('2d').putImageData(overlay, 0, 0);
    ctx.drawImage(layer, 0, 0, canvas.width, canvas.height);
  }
  for (const [x, y, label] of tap.points) {
    ctx.beginPath();
    ctx.arc(x * canvas.width, y * canvas.height, Math.max(5, canvas.width / 70), 0, 2 * Math.PI);
    ctx.fillStyle = label ? '#29c46a' : '#e5484d';
    ctx.fill();
    ctx.lineWidth = 2; ctx.strokeStyle = 'white'; ctx.stroke();
  }
}

async function tapOpen() {
  const file = $('forgeKaggleImage').files[0];
  if (!file || !['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) {
    kaggleStatus.textContent = 'Önce bir PNG, JPEG veya WebP görsel seç.';
    return;
  }
  const bitmap = await createImageBitmap(file, {imageOrientation: 'from-image'});
  const scale = Math.min(1, TAP_MAX_SIDE / Math.max(bitmap.width, bitmap.height));
  const work = document.createElement('canvas');
  work.width = Math.round(bitmap.width * scale);
  work.height = Math.round(bitmap.height * scale);
  work.getContext('2d').drawImage(bitmap, 0, 0, work.width, work.height);
  Object.assign(tap, {file, image: work, points: [], masks: null, choice: -1});
  const canvas = $('forgeTapCanvas');
  canvas.width = Math.min(720, work.width);
  canvas.height = Math.round(canvas.width * work.height / work.width);
  $('forgeTapPanel').hidden = false;
  $('forgeTapChoices').textContent = '';
  $('forgeTapUse').disabled = true;
  tapStatus('Nesnenin üzerine bir iki kez dokun, sonra "Kesiti çıkar".');
  tapDraw();
}

function tapPoint(event) {
  const box = $('forgeTapCanvas').getBoundingClientRect();
  const x = (event.clientX - box.left) / box.width, y = (event.clientY - box.top) / box.height;
  if (x < 0 || x > 1 || y < 0 || y > 1) return;
  tap.points.push([x, y, tap.negative ? 0 : 1]);
  tapDraw();
}

async function tapModel() {
  if (tap.sam) return tap.sam;
  tapStatus('Seçim modeli bir kez indiriliyor (~77 MB)…');
  const lib = await import(TAP_LIB);
  const [model, processor] = await Promise.all([
    lib.Sam2Model.from_pretrained(TAP_MODEL, {dtype: 'fp16', device: 'wasm'}),
    lib.AutoProcessor.from_pretrained(TAP_MODEL),
  ]);
  tap.sam = {lib, model, processor};
  return tap.sam;
}

// SAM2 returns three nested candidates (part, object, whole page). Preselect the most confident
// one that holds every object tap and no background tap, leaving out "whole page" answers
// (> 60 % of the image) unless nothing else fits. The smallest fit was tried first and picked a
// torso fragment on the F01.10 drawing (3 % of the image; the figure is 17 %).
function tapPreselect(masks) {
  const inside = (m, [x, y]) => m.data[Math.min(m.height - 1, Math.floor(y * m.height)) * m.width
                                       + Math.min(m.width - 1, Math.floor(x * m.width))] > 0;
  const all = masks.map((m, i) => ({i, m}));
  const fits = all.filter(({m}) => m.cover >= 0.01 && tap.points.every(p => inside(m, p) === Boolean(p[2])));
  const objects = fits.filter(({m}) => m.cover <= 0.6);
  const pool = objects.length ? objects : fits.length ? fits : all;
  return pool.sort((a, b) => b.m.score - a.m.score)[0].i;
}

async function tapRun() {
  if (!tap.points.some(p => p[2])) { tapStatus('En az bir kez nesnenin üzerine dokun.'); return; }
  $('forgeTapRun').disabled = true;
  try {
    const {lib, model, processor} = await tapModel();
    tapStatus('Kesit çıkarılıyor…');
    const image = await lib.RawImage.fromCanvas(tap.image);
    const W = image.width, H = image.height;
    const points = [[tap.points.map(([x, y]) => [x * W, y * H])]];
    const labels = [[tap.points.map(p => p[2])]];
    const inputs = await processor(image, {input_points: points, input_labels: labels});
    const outputs = await model(inputs);
    const masks = await processor.post_process_masks(outputs.pred_masks, inputs.original_sizes, inputs.reshaped_input_sizes);
    const tensor = masks[0];
    const [, count, h, w] = tensor.dims;
    tap.masks = [];
    for (let k = 0; k < count; k++) {
      const data = new Uint8Array(w * h);
      let on = 0;
      for (let i = 0; i < w * h; i++) if (tensor.data[k * w * h + i]) { data[i] = 1; on++; }
      tap.masks.push({data, width: w, height: h, cover: on / (w * h), score: outputs.iou_scores.data[k]});
    }
    tap.choice = tapPreselect(tap.masks);
    const choices = $('forgeTapChoices');
    choices.textContent = '';
    tap.masks.map((m, i) => ({m, i})).sort((a, b) => a.m.cover - b.m.cover).forEach(({m, i}) => {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = `Seçenek ${'ABC'[choices.children.length]} · %${Math.round(m.cover * 100)}`;
      button.dataset.mask = String(i);
      button.onclick = () => { tap.choice = i; tapMark(); tapDraw(); };
      choices.append(button);
    });
    tapMark();
    tapDraw();
    $('forgeTapUse').disabled = false;
    tapStatus('Karanlık alanlar atılacak. Yanlışsa başka seçenek dene ya da yeni dokunuş ekle.');
  } catch (error) {
    tapStatus('Kesit çıkarılamadı: ' + (error.message || error) + '. İnternet bağlantısını kontrol et; '
      + 'ya da arka planı saydam bir PNG yükle.');
  } finally {
    $('forgeTapRun').disabled = false;
  }
}

function tapMark() {
  for (const button of $('forgeTapChoices').children) {
    button.setAttribute('aria-pressed', String(Number(button.dataset.mask) === tap.choice));
    button.style.outline = Number(button.dataset.mask) === tap.choice ? '2px solid #29c46a' : '';
  }
}

async function tapUse() {
  const mask = tap.masks?.[tap.choice];
  if (!mask) return;
  const {width: W, height: H} = tap.image;
  const pixels = tap.image.getContext('2d').getImageData(0, 0, W, H);
  let x0 = W, y0 = H, x1 = -1, y1 = -1;
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const on = mask.data[Math.floor(y * mask.height / H) * mask.width + Math.floor(x * mask.width / W)];
    pixels.data[(y * W + x) * 4 + 3] = on ? 255 : 0;
    if (on) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
  }
  if (x1 < 0) { tapStatus('Seçili kesit boş.'); return; }
  const full = document.createElement('canvas');
  full.width = W; full.height = H;
  full.getContext('2d').putImageData(pixels, 0, 0);
  // Crop to the object with a margin: smaller upload, the object fills the engine's view.
  const m = Math.round(0.04 * Math.max(x1 - x0, y1 - y0));
  const cx = Math.max(0, x0 - m), cy = Math.max(0, y0 - m);
  const cw = Math.min(W, x1 + m + 1) - cx, ch = Math.min(H, y1 + m + 1) - cy;
  let scale = 1, blob = null;
  do {
    const out = document.createElement('canvas');
    out.width = Math.round(cw * scale); out.height = Math.round(ch * scale);
    out.getContext('2d').drawImage(full, cx, cy, cw, ch, 0, 0, out.width, out.height);
    blob = await new Promise(resolve => out.toBlob(resolve, 'image/png'));
    scale *= 0.8;
  } while (blob.size > 5 * 1024 * 1024 && scale > 0.2);
  forgeTapCutout = {file: tap.file, blob, box: {x: cx, y: cy, width: cw, height: ch, imageWidth: W, imageHeight: H}};
  $('forgeTapPanel').hidden = true;
  kaggleStatus.textContent = `Dokunarak seçilen kesit hazır (saydam PNG, ${(blob.size / 1048576).toFixed(1)} MB). "Üret" ile gönder.`;
}

$('forgeTapOpen').onclick = tapOpen;
$('forgeTapCanvas').addEventListener('pointerdown', tapPoint);
$('forgeTapMode').onclick = () => {
  tap.negative = !tap.negative;
  $('forgeTapMode').textContent = tap.negative ? 'Dokunuş: arka plan' : 'Dokunuş: nesne';
};
$('forgeTapUndo').onclick = () => { tap.points.pop(); tapDraw(); };
$('forgeTapRun').onclick = tapRun;
$('forgeTapUse').onclick = tapUse;
$('forgeTapCancel').onclick = () => { $('forgeTapPanel').hidden = true; };
$('forgeKaggleImage').addEventListener('change', () => { forgeTapCutout = null; $('forgeTapPanel').hidden = true; });
