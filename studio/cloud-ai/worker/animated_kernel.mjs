// This revision contains the reviewed character pipeline. User input never selects Python or a repository.
const FORGE_REVISION = '91ca8d07e0e07a9cd8ff7c43ada895d337d9dddd';
export const TRIPOSR_REVISION = '5b521936b01fbe1890f6f9baed0254ab6351c04a';
export const CLIPS = ['attack','death','hurt','idle','walk'];

export function characterScript(job, source, created) {
  const admitted = Date.parse(created) / 1000;
  if (![job,source].every(id => /^[a-f0-9]{64}$/.test(id)) || !Number.isFinite(admitted))
    throw Error('Invalid character job');
  return [
    'import time, pathlib, subprocess, sys, tempfile',
    'started = str(time.time())',
    'with tempfile.TemporaryDirectory(prefix="forge-source-") as root:',
    '    cmd = subprocess.check_call',
    '    cmd(["git", "init", "-q", root])',
    '    cmd(["git", "-C", root, "fetch", "-q", "--depth=1", "https://github.com/marazali02012-wq/Forge-2.5D-Studio-LocalDream.git", "' + FORGE_REVISION + '"])',
    '    cmd(["git", "-C", root, "checkout", "-q", "--detach", "FETCH_HEAD"])',
    '    cmd([sys.executable, str(pathlib.Path(root)/"studio/cloud-ai/kaggle_character.py"), "bootstrap", "' + job + '", "' + source + '", started, "' + admitted + '"])',
  ].join('\n');
}

// Verify the actual file independently of the notebook's summary.
export function characterMatches(buffer, mobile) {
  try {
    const view = new DataView(buffer);
    const jsonSize = view.getUint32(12,true);
    if (view.getUint32(16,true) !== 0x4e4f534a || jsonSize > 2_000_000 || jsonSize + 28 > buffer.byteLength) return false;
    const bin = jsonSize + 20;
    if (view.getUint32(bin+4,true) !== 0x004e4942 || bin+8+view.getUint32(bin,true) !== buffer.byteLength) return false;
    const doc = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer,20,jsonSize)));
    const skin = doc.skins?.[0], clips = doc.animations;
    if (doc.skins.length !== 1 || skin.joints.length !== 26 || new Set(skin.joints).size !== 26 ||
        clips.map(clip => clip.name).sort().join(',') !== CLIPS.join(',') ||
        !clips.every(clip => clip.channels?.length && clip.channels.some(c => skin.joints.includes(c.target.node))) ||
        !doc.nodes.some(node => node.skin === 0 && node.mesh === 0)) return false;
    const vertices = new Set();
    let faces = 0;
    for (const mesh of doc.meshes) for (const p of mesh.primitives) {
      const a = p.attributes, count = doc.accessors[a.POSITION].count;
      if (!Number.isInteger(count) || count < 1 || (p.mode ?? 4) !== 4 ||
          !['TEXCOORD_0','JOINTS_0','WEIGHTS_0'].every(k=>doc.accessors[a[k]]?.count === count)) return false;
      const mat = doc.materials[p.material].pbrMetallicRoughness;
      const img = doc.images[doc.textures[mat.baseColorTexture.index].source];
      if (img.uri || !doc.bufferViews[img.bufferView] || !['image/jpeg','image/png'].includes(img.mimeType)) return false;
      vertices.add(a.POSITION);
      faces += doc.accessors[p.indices].count / 3;
    }
    const count = [...vertices].reduce((sum,i)=>sum+doc.accessors[i].count,0);
    return mobile.profile === 'animated' && mobile.khronos?.errors === 0 && mobile.khronos?.warnings === 0 &&
      mobile.joints === 26 && Array.isArray(mobile.clips) && [...mobile.clips].sort().join(',') === CLIPS.join(',') &&
      count === mobile.vertices && count > 0 && count <= 30000 && Number.isInteger(faces) &&
      faces === mobile.triangles && faces > 0 && faces <= 60000 && buffer.byteLength <= 8000000;
  } catch { return false; }
}
