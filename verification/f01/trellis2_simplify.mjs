// Geometry step of the F01 TRELLIS.2 mobile candidate (see trellis2_mobile.py).
//
// Why the UVs are not carried through: TRELLIS.2's atlas is very fragmented
// (HARD10 bicycle: 251,527 vertices for 146,507 positions). Seam-preserving
// simplifyWithAttributes stalls at about 48k triangles / 66.8k vertices for any
// target, also with the Permissive flag, so the 30k-vertex limit cannot be met.
// The geometry is therefore simplified on welded positions here, and
// trellis2_mobile.py builds a new atlas and re-bakes the original textures.
//
// Input: a raw little-endian file pair from trellis2_mobile.py
//   PREFIX.pos.f32 (welded positions xyz), PREFIX.nrm.f32 (unit normals xyz),
//   PREFIX.idx.u32 (triangles, degenerate ones already removed),
//   optional PREFIX.lock.u8 (1 = vertex may not move or be removed: small parts).
// For every target triangle count it writes PREFIX.T.idx.u32 and prints one
// JSON line per target. meshoptimizer only removes triangles: every remaining
// vertex keeps its exact source position. Without the lock file it collapsed
// 101 of the bicycle's 139 small parts at mobile budgets, so callers lock them.
//
// Usage: node trellis2_simplify.mjs PREFIX NORMAL_WEIGHT MAX_ERROR T1 [T2 ...]
// MAX_ERROR is meshoptimizer's relative error cap (1 = only the target counts).
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {MeshoptSimplifier} from '../../vendor/meshoptimizer/meshopt_simplifier.mjs';

const [prefix, weightArg, errorArg, ...targets] = process.argv.slice(2);
assert(prefix && weightArg && errorArg && targets.length, 'usage: trellis2_simplify.mjs PREFIX NORMAL_WEIGHT MAX_ERROR T1 [T2 ...]');
const read = (suffix, Type) => {
  const bytes = fs.readFileSync(prefix + suffix);
  return new Type(bytes.buffer, bytes.byteOffset, bytes.byteLength / Type.BYTES_PER_ELEMENT);
};
const positions = read('.pos.f32', Float32Array);
const normals = read('.nrm.f32', Float32Array);
const indices = read('.idx.u32', Uint32Array);
assert.equal(positions.length, normals.length);
assert.equal(indices.length % 3, 0);
const weight = Number(weightArg), maxError = Number(errorArg);
const lock = fs.existsSync(prefix + '.lock.u8') ? new Uint8Array(fs.readFileSync(prefix + '.lock.u8')) : null;
assert(!lock || lock.length === positions.length / 3);

await MeshoptSimplifier.ready;
for (const target of targets.map(Number)) {
  const count = Math.min(target, indices.length / 3) * 3;
  const [out, error] = MeshoptSimplifier.simplifyWithAttributes(
    indices, positions, 3, normals, 3, [weight, weight, weight], lock, count, maxError, 0);
  fs.writeFileSync(`${prefix}.${target}.idx.u32`, Buffer.from(out.buffer, out.byteOffset, out.byteLength));
  console.log(JSON.stringify({target, triangles: out.length / 3, relative_error: error}));
}
