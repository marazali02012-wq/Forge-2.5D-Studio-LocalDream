"""Check an already APK-signed, native-linked Android CPU artifact. Not a phone test."""
import re, struct, sys, zipfile
p=sys.argv[1]
with zipfile.ZipFile(p) as z:
    present=set(z.namelist())
    assert 'classes.dex' in present and 'AndroidManifest.xml' in present
    libs={n for n in present if n.startswith('lib/') and n.endswith('.so')}
    assert libs and all(n.startswith('lib/arm64-v8a/') for n in libs), libs
    jni=z.read('lib/arm64-v8a/libforge_sdcpp.so')
    assert jni[:6]==b'\x7fELF\x02\x01'
    assert struct.unpack_from('<H',jni,18)[0]==183
    assert b'Java_com_forgestudio_sdcpp_MainActivity_generateRgb' in jni
    files = {
        'stable-diffusion.cpp-MIT.txt', 'ggml-MIT.txt', 'oniguruma-COPYING.txt',
        'utf8proc-LICENSE.txt', 'utf8proc-README.txt', 'android-ndk-NOTICE.txt',
        'vendor-notices.txt'
    }
    assert all(len(z.read('assets/notices/'+name)) > 24 for name in files)
    assert not [n for n in present if re.search(r'\.(gguf|safetensors|ckpt|pt)$',n,re.I)]
print('APK: classes and Android ARM64 JNI ELF present, exported symbol found, no model weights.')
