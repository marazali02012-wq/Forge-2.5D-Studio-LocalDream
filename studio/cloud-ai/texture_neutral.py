"""Experimental Forge GLB migration: preserve fallback color without glTF tint.
Only use on Forge-generated textures that already contain the full base color.
Not a generic glTF color modifier; does not validate geometry or texture bytes.
"""
import json
import struct


def neutralize(data):
    if len(data) < 28 or struct.unpack_from('<4sII', data) != (b'glTF', 2, len(data)):
        raise ValueError('Invalid GLB header')
    length, kind = struct.unpack_from('<I4s', data, 12)
    end = 20 + length
    if kind != b'JSON' or length % 4 or end + 8 > len(data):
        raise ValueError('Invalid GLB JSON chunk')
    n, kind = struct.unpack_from('<I4s', data, end)
    if kind != b'BIN\0' or n % 4 or end + 8 + n != len(data):
        raise ValueError('Invalid GLB BIN chunk')
    doc = json.loads(data[20:end])
    if doc.get('asset', {}).get('version') != '2.0':
        raise ValueError('Expected glTF 2.0')
    changed = False
    for mesh in doc.get('meshes', []):
        for primitive in mesh['primitives']:
            if 'material' not in primitive:
                continue
            pbr = doc['materials'][primitive['material']].get('pbrMetallicRoughness', {})
            if 'baseColorTexture' not in pbr:
                continue
            attrs = primitive['attributes']
            if 'COLOR_0' not in attrs:
                continue
            if '_FORGE_COLOR' in attrs:
                raise ValueError('Conflicting fallback attribute')
            attrs['_FORGE_COLOR'] = attrs.pop('COLOR_0')
            changed = True
    if not changed:
        return data
    encoded = json.dumps(doc, separators=(',', ':')).encode('utf-8')
    encoded += b' ' * (-len(encoded) % 4)
    tail = data[end:]
    return (struct.pack('<4sII', b'glTF', 2, 20+len(encoded)+len(tail))
            + struct.pack('<I4s', len(encoded), b'JSON') + encoded + tail)
