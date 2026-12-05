from unittest import TestCase
from launch import supports_platform


class PlatformPreflightTests(TestCase):
    def test_arm_checks_an_existing_cpu_runtime_only(self):
        for arm in ("aarch64", "arm64"):
            self.assertTrue(supports_platform("linux", arm, (3,11), check_only=True, provision=False, gpu=False))
            for x,y,z in ((False,False,False),(True,True,False),(True,False,True)):
                self.assertFalse(supports_platform("linux", arm, (3,11), check_only=x,provision=y,gpu=z))
        self.assertFalse(supports_platform("darwin", "arm64", (3,11), check_only=True, provision=False, gpu=False))
        self.assertTrue(supports_platform("linux", "x86_64", (3,11), check_only=False, provision=True, gpu=False))
