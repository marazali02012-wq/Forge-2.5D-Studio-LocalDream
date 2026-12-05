"""Optional sealed storage on the dedicated non-production relay."""
import base64
from pathlib import Path
import subprocess
import tempfile
import time

from .box_setup import PORT_TOKEN

LABEL=b"FORGE-BOX-QA-7862-v1\n"


class Seal:
    def __init__(self, private_b64):
        if not isinstance(private_b64,str) or len(private_b64)>9000:
            raise ValueError("Invalid sealed-storage key.")
        self.key=base64.b64decode(private_b64,validate=True)
        if not self.key.startswith((b"-----BEGIN PRIVATE KEY-----",b"-----BEGIN RSA PRIVATE KEY-----")):
            raise ValueError("Expected private key.")

    def transform(self, mode, data):
        if mode not in ("encrypt","decrypt"):
            raise ValueError("Invalid seal mode.")
        # Private key is mode 0600 in a private temporary directory and never in argv.
        with tempfile.TemporaryDirectory(prefix="forge-pkey-") as d:
            path=Path(d)/"key.pem"
            path.touch(mode=0o600)
            path.write_bytes(self.key)
            p=subprocess.run(["openssl","pkeyutl","-"+mode,"-inkey",str(path),"-pkeyopt","rsa_padding_mode:oaep",
                              "-pkeyopt","rsa_oaep_md:sha256","-pkeyopt","rsa_mgf1_md:sha256"],
                             input=data,capture_output=True,timeout=4)
        if p.returncode!=0 or not p.stdout:
            raise ValueError("Sealed token rejected.")
        return p.stdout

    def seal(self,value):
        if not PORT_TOKEN.fullmatch(value):
            raise ValueError("Invalid port token.")
        return base64.b64encode(self.transform("encrypt",LABEL+value)).decode()

    def open(self, envelope):
        if not isinstance(envelope,str) or not 600<=len(envelope)<=700:
            raise ValueError("Expected a sealed 4096-bit envelope.")
        raw=base64.b64decode(envelope,validate=True)
        if len(raw)!=512:
            raise ValueError("Expected a sealed 4096-bit envelope.")
        payload=self.transform("decrypt",raw)
        if not payload.startswith(LABEL) or not PORT_TOKEN.fullmatch(payload[len(LABEL):]):
            raise ValueError("Sealed port token rejected.")
        return payload[len(LABEL):].decode()


class RestoredBox:
    def __init__(self, private, envelope, limit, *, now=time.time):
        self.until=int(limit)
        if not 0<self.until-now()<=7200:
            raise ValueError("Invalid sealed token expiry.")
        self.now=now
        self.secret=Seal(private).open(envelope)

    def authorization(self):
        if self.now()>=self.until:
            self.secret=None
        return "Bearer "+self.secret if self.secret else None
