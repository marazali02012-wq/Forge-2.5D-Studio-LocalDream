/** Pollinations Free API Classic, documented at https://gen.pollinations.ai/llms.txt.
 * No credentials, paid fallback, reference images or user-selectable host.
 * Prompts leave the Studio server; callers must disclose that before submission.
 */
const POLLINATIONS_ORIGIN = 'https://image.pollinations.ai';
const MAX_BYTES = 5 * 1024 * 1024;
export const pollinationsClassic = Object.freeze({
  model: 'sana',
  maxDimension: 768,
  intervalSeconds: 45,
  supportsReference: false,
  supportsSeed: false,
  cost: 0,
});
export class ProviderError extends Error {
  constructor(status, message, retryAfter = undefined) {
    super(message);
    this.name = 'ProviderError';
    this.status = status;
    if (retryAfter !== undefined) this.retryAfter = retryAfter;
  }
}
function rejectInput(text) {
  throw new ProviderError(400, text);
}
function hasMagic(bytes, mime) {
  const s = (offset, value) => [...value].every((c, i) => bytes[offset + i] === c.charCodeAt(0));
  if (mime === 'image/jpeg') return bytes.length >= 4 && bytes[0] === 255 && bytes[1] === 216 && bytes[2] === 255 && bytes.at(-2) === 255 && bytes.at(-1) === 217;
  if (mime === 'image/webp') return bytes.length >= 16 && s(0, 'RIFF') && s(8, 'WEBP');
  if (mime === 'image/png') return bytes.length >= 24 && bytes[0] === 137 && s(1, 'PNG') && bytes[4] === 13 && bytes[5] === 10 && bytes[6] === 26 && bytes[7] === 10 && s(12, 'IHDR');
  return false;
}
async function limitedBytes(response) {
  const length = Number(response.headers.get('content-length'));
  if (length > MAX_BYTES || !response.body) throw new ProviderError(502, 'Sağlayıcı geçerli boyutta görsel döndürmedi.');
  const reader = response.body.getReader(), chunks = [];
  let count = 0;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      count += value.byteLength;
      if (count > MAX_BYTES) {
        // Do not allow an unbounded upstream body or retain it in memory.
        void reader.cancel().catch(() => {});
        throw new ProviderError(502, 'Sağlayıcı görseli boyut sınırını aştı.');
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }
  const all = new Uint8Array(count);
  let offset = 0;
  for (const chunk of chunks) { all.set(chunk, offset); offset += chunk.byteLength; }
  return all;
}
export async function generatePollinations(input = {}, env = {}, fetchImpl = globalThis.fetch) {
  if (env.POLLINATIONS_MODE !== 'classic-free') {
    throw new ProviderError(503, 'Pollinations Classic bu sunucuda etkin değil.');
  }
  const { prompt, width, height, model, reference, seed } = input;
  if (reference != null) rejectInput('Pollinations Classic referans resim kabul etmez.');
  if (seed != null && seed !== '' && seed !== -1) rejectInput('Pollinations Classic için doğrulanmış tohum desteği yok.');
  if (model != null && !['', 'auto', 'sana', 'classic'].includes(model)) rejectInput('Pollinations Classic yalnızca Sana modelini kullanır.');
  if (typeof prompt !== 'string' || !prompt.trim() || prompt.length > 1000 || /[\u0000-\u001f\u007f]/u.test(prompt)) rejectInput('Komut 1–1000 karakter olmalı ve kontrol karakteri içermemeli.');
  // URL.pathname normalizes dot segments such as ".", "..", "%2E%2E".
  if (prompt.trim() === '.' || prompt.trim() === '..') rejectInput('Geçerli bir görsel komutu yaz.');
  if (![width, height].every(n => Number.isInteger(n) && n >= 128 && n <= 768)) rejectInput('Sana çözünürlüğü her kenarda 128–768 piksel olmalı.');
  let url;
  try {
    url = new URL(POLLINATIONS_ORIGIN + '/prompt/' + encodeURIComponent(prompt.trim()));
  } catch {
    rejectInput('Geçerli bir görsel komutu yaz.');
  }
  url.search = new URLSearchParams({ width: String(width), height: String(height) }).toString();
  const timeout = AbortSignal.timeout(90_000);
  const signal = input.signal instanceof AbortSignal && typeof AbortSignal.any === 'function'
    ? AbortSignal.any([input.signal, timeout]) : timeout;
  if (signal.aborted) throw new ProviderError(499, 'Görsel isteği iptal edildi.');
  try {
    const response = await fetchImpl(url, {
      method: 'GET', signal, redirect: 'error', credentials: 'omit', referrerPolicy: 'no-referrer',
      headers: { accept: 'image/png,image/jpeg,image/webp' },
    });
    if (!response.ok) {
      if (response.status === 429) {
        const value = response.headers.get('retry-after') || '';
        const sec = /^\d{1,6}$/.test(value) ? Number(value) : 0;
        const date = !sec ? Date.parse(value) : NaN;
        const delay = Number.isFinite(date) ? Math.ceil((date - Date.now()) / 1000) : sec;
        throw new ProviderError(429, 'Pollinations Classic kotasına ulaşıldı; bekleyip sonra yeniden dene.', Math.max(45, delay));
      }
      if (response.status === 400 || response.status === 422) {
        throw new ProviderError(400, 'Pollinations bu komutu kabul etmedi.');
      }
      if ([401, 402, 403].includes(response.status)) {
        throw new ProviderError(503, 'Ücretsiz Pollinations çağrısı kabul edilmedi; ücretli motora geçilmedi.');
      }
      throw new ProviderError(502, 'Pollinations geçerli görsel döndürmedi.');
    }
    const mime = (response.headers.get('content-type') || '').split(';')[0].trim().toLowerCase();
    if (!['image/png', 'image/jpeg', 'image/webp'].includes(mime)) throw new ProviderError(502, 'Pollinations yalnızca desteklenen bir resim döndürmeli.');
    const bytes = await limitedBytes(response);
    if (!hasMagic(bytes, mime)) throw new ProviderError(502, 'Pollinations yanıtı geçerli görsel biçimini taşımıyor.');
    return { bytes, mime, model: 'sana' };
  } catch (error) {
    if (error instanceof ProviderError) throw error;
    if (input.signal?.aborted) throw new ProviderError(499, 'Görsel isteği iptal edildi.');
    if (timeout.aborted) throw new ProviderError(504, 'Pollinations zamanında yanıt vermedi.');
    throw new ProviderError(502, 'Pollinations bağlantısı başarısız oldu.');
  }
}
