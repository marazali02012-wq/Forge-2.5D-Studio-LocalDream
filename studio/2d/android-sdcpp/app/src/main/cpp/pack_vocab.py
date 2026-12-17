"""Preserve upstream vocab bytes exactly using .incbin; avoids enormous C++ ASTs."""
import hashlib
from pathlib import Path
import re
import sys
import tempfile

HEADER = re.compile(rb'\s*static const unsigned char ([a-zA-Z_][a-zA-Z0-9_]*)\[\]\s*=\s*\{(.*)\};\s*', re.S)
ITEMS = re.compile(rb'(?:0x[0-9a-fA-F]{2},)+')

def decode_array(content):
    match = HEADER.fullmatch(content)
    if not match:
        raise ValueError('unexpected upstream vocabulary header')
    data = bytes(re.sub(rb'\s+', b'', match[2]))
    if not ITEMS.fullmatch(data):
        raise ValueError('unexpected byte initializer')
    hex_data = data.replace(b'0x', b'').replace(b',', b'')
    return match[1].decode('ascii'), bytes.fromhex(hex_data.decode('ascii'))

def atomic_write(path, payload):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(payload)
        tmp = Path(f.name)
    tmp.replace(path)

def generate(upstream, target):
    source = (upstream / 'vocab.cpp').read_text()
    includes = re.findall(r'^#include "([A-Za-z0-9_]+\.hpp)"$', source, flags=re.M)
    if len(includes) != 8 or len(set(includes)) != 8:
        raise ValueError('unexpected upstream vocabulary inventory')
    target.mkdir(parents=True, exist_ok=True)
    asm = ['.section .rodata.forge_vocab,"a",%progbits', '.p2align 4']
    hashes = []
    for file in includes:
        name, raw = decode_array((upstream / file).read_bytes())
        out = target / (name + '.bin')
        atomic_write(out, raw)
        incbin = str(out.resolve()).replace(chr(92), chr(92) * 2).replace(chr(34), chr(92) + chr(34))
        source = source.replace('#include "'+file+'"', 'extern "C" const unsigned char '+name+'['+str(len(raw))+'];')
        asm += ['.global '+name, '.hidden '+name, '.type '+name+',%object', name+':',
                '.incbin "'+incbin+'"', '.size '+name+', .-'+name]
        hashes.append(f'{hashlib.sha256(raw).hexdigest()}  {out.name}')
    asm += ['.section .note.GNU-stack,"",%progbits', '']
    atomic_write(target / 'forge_vocab.S', '\n'.join(asm).encode())
    atomic_write(target / 'forge_vocab.cpp', source.encode())
    atomic_write(target / 'vocab.sha256', ('\n'.join(hashes)+'\n').encode())

if __name__ == '__main__':
    generate(Path(sys.argv[1]), Path(sys.argv[2]))
