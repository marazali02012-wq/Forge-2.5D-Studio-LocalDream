"""Offline wheel install has no network fallback and no reuse of old packages."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ENTRY=Path(__file__).with_name("launch.py")


class OfflineInstallTest(unittest.TestCase):
    def test_offline_pip_arguments_are_explicit_and_hash_checked(self):
        from runtime import install_wheels
        with patch("runtime.subprocess.run") as run:
            install_wheels("/venv/python",Path("/wheelhouse"),Path("/pkg/locked.txt"))
        args=run.call_args_list[0].args[0]
        for flag in ("--isolated","--no-index","--no-cache-dir","--require-hashes","--only-binary=:all:"):
            self.assertIn(flag,args)
        self.assertNotIn("--extra-index-url",args)
        self.assertIn("/wheelhouse",args)
        self.assertIn("/pkg/locked.txt",args)
        self.assertEqual(run.call_args_list[1].args[0][-1],"check")

    def test_offline_rejects_online_and_reused_python(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            for req in (["--download-assets"],["--assets",t,"--reuse-python",sys.executable]):
                result=subprocess.run([sys.executable,str(ENTRY),"--runtime",str(root/"new"),"--wheelhouse",t,*req],
                                      capture_output=True,text=True,timeout=8)
                self.assertEqual(result.returncode,2)
                self.assertIn("wheelhouse",result.stderr)
                self.assertFalse((root/"new").exists())
