"""Non-flashing tests of B922 radio input preparation and factory configuration."""
import configparser
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from boot_fixture import first_stage

ROOT = Path(__file__).resolve().parents[1]
FACTORY = ROOT / "device/beelink/galilei_b922/factory"


class RadioTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.top = Path(temp.name)
        self.src = self.top / "u-boot.bin"
        self.src.write_bytes(b"U-Boot test fixture" + bytes(4096))
        self.radio = self.top / "vendor/beelink/galilei_b922/radio"

    def prepare(self, success=True):
        run = subprocess.run(["bash", ROOT / "scripts/build-b922.sh", "prepare-radio"],
                             env=dict(os.environ, TOP=str(self.top), BL33_IN=str(self.src)),
                             capture_output=True)
        self.assertEqual(run.returncode == 0, success, run.stderr)

    def test_preparation(self):
        self.prepare()
        self.prepare()
        bl33 = (self.radio / "bl33.img").read_bytes()
        self.assertEqual(bl33, self.src.read_bytes().ljust(8192, b"\0"))
        misc = (self.radio / "misc.img").read_bytes()
        self.assertEqual(len(misc), 0x800000)
        self.assertEqual(misc[:32].rstrip(b"\0"), b"boot-recovery")
        self.assertEqual(misc[64:].rstrip(b"\0"), b"recovery\n")
        first = self.radio / "bootloader.img"
        first.write_bytes(first_stage())
        subprocess.run([sys.executable, ROOT / "scripts/prepare-radio.py", "--check", self.radio],
                       check=True, capture_output=True)
        self.src.write_bytes(b"U-Boot different")
        self.prepare(success=False)
        self.assertEqual((self.radio / "bl33.img").read_bytes(), bl33)

    def test_reject_misc_commands_and_stale_data(self):
        self.prepare()
        path = self.radio / "misc.img"
        original = path.read_bytes()
        for offset, payload in [(73, b"--wipe_data\n"), (32, b"status"), (len(original)-1, b"x")]:
            unwanted = original[:offset] + payload + original[offset+len(payload):]
            path.write_bytes(unwanted)
            self.prepare(success=False)
            self.assertEqual(path.read_bytes(), unwanted)
        path.write_bytes(original[:2048])
        self.prepare(success=False)

    def test_first_stage_integrity(self):
        self.prepare()
        first = self.radio / "bootloader.img"
        wrong_id = first_stage()
        wrong_id[0x10020] ^= 1
        duplicate = first_stage()
        duplicate[0x10048:0x10070] = duplicate[0x10020:0x10048]
        overlap = duplicate.copy()
        overlap[0x10048] ^= 1
        damaged = first_stage()
        damaged[-2] ^= 1
        for image, message in [(first_stage(False), b"chain-load hook"),
                               (wrong_id, b"BL33 UUID"),
                               (duplicate, b"BL33 UUID"),
                               (overlap, b"overlaps another FIP entry"),
                               (damaged, b"SHA-256 mismatch"),
                               (first_stage()[:0x10031], b"truncated FIP"),
                               (bytes(512) + first_stage(), b"unprefixed")]:
            first.write_bytes(image)
            result = subprocess.run([sys.executable, ROOT / "scripts/prepare-radio.py",
                                     "--check", self.radio], capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(message, result.stderr)

    def test_invalid_images(self):
        for payload in (b"", b"U-Boot " + bytes(0x140000), b"\x7fELFU-Boot ",
                        bytes(16) + b"@AMLU-Boot ", b"unidentified"):
            self.src.write_bytes(payload)
            self.prepare(success=False)
            self.assertFalse(self.radio.exists())

    def test_upgrade_keeps_bootloader(self):
        config = configparser.ConfigParser()
        config.read(FACTORY / "aml_sdc_burn.ini", encoding="latin1")
        self.assertEqual(config.getint("common", "erase_bootloader"), 0)
        self.assertEqual(config.getint("common", "erase_flash"), 0)
        upgrade = (FACTORY / "image_upgrade_chainload.cfg").read_text()
        self.assertNotIn('sub_type="bootloader"', upgrade)
        self.assertIn('sub_type="bl33"', upgrade)
