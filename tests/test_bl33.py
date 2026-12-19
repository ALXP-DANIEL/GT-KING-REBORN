import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "gen_b922", ROOT / "device/beelink/galilei_b922/gen_b922.py")
gen = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gen)


class Bl33Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def test_elf_and_raw(self):
        elf = bytearray(64)
        elf[:6] = b"\x7fELF\x02\x01"
        elf[18] = 183
        elf[27] = 1
        raw = b"U-Boot B922 BL33 g12b_w400_a g12b_w400_b"
        binary = self.work / "u-boot.bin"
        binary.write_bytes(raw)
        image = self.work / "u-boot"
        image.write_bytes(elf)
        gen.verify(self.work)
        for offset in (4, 18, 27):
            bad = elf.copy()
            bad[offset] = 0
            image.write_bytes(bad)
            with self.assertRaises(ValueError):
                gen.verify(self.work)
        image.write_bytes(elf)
        for bad in (raw[:-1], b"\x7fELF" + raw, raw.ljust(0x140001, b"\0")):
            binary.write_bytes(bad)
            with self.assertRaises(ValueError):
                gen.verify(self.work)

    def test_drift_and_recursion(self):
        board = self.work / "src/board/amlogic"
        board.mkdir(parents=True)
        (board / "Kconfig").write_text("changed")
        for dst in (self.work / "src/nested", self.work / "out"):
            with self.assertRaises(ValueError):
                gen.generate(self.work / "src", dst)
            self.assertFalse(dst.exists())
        with self.assertRaises(ValueError):
            gen.once("duplicate duplicate", "duplicate", "replacement")

    @unittest.skipUnless(os.getenv("UBOOT_SRC"), "set UBOOT_SRC for LineageOS integration")
    def test_lineage_target(self):
        src = Path(os.environ["UBOOT_SRC"]).resolve()
        dst = self.work / "generated"
        before = (src / "common/main.c").read_bytes()
        gen.generate(src, dst)
        self.assertEqual(before, (src / "common/main.c").read_bytes())
        with self.assertRaises(FileExistsError):
            gen.generate(src, dst)
        board = dst / "board/amlogic"
        header = (board / f"configs/{gen.TARGET}.h").read_bytes()
        config = (board / f"defconfigs/{gen.TARGET}_defconfig").read_text()
        self.assertIn("# CONFIG_KALLSYMS is not set", config)
        self.assertIn("# CONFIG_AMLOGIC_TIME_PROFILE is not set", config)
        self.assertNotIn(b"#define CONFIG_SYS_LONGHELP", header)
        self.assertNotIn(b"#define CONFIG_CMD_PLLTEST", header)
        for flag in (b"CONFIG_CMD_USB", b"CONFIG_CMD_FASTBOOT", b"CONFIG_AML_CRYPTO_UBOOT", b"CONFIG_CMD_BOOTCTOL_AVB", b"forceupdate;"):
            self.assertIn(flag, header)
        self.assertNotIn(b"#define CONFIG_SKIP_KERNEL_DTB_SECBOOT_CHECK", header)
        code = (board / gen.TARGET / f"{gen.TARGET}.c").read_bytes()
        self.assertNotIn(b"enableLcdVcc();", code)
        self.assertIn(b'"preboot",', code)
        self.assertIn(b"p = CONFIG_PREBOOT;", (dst / "common/main.c").read_bytes())
        self.assertIn(b"s = CONFIG_BOOTCOMMAND;", (dst / "common/autoboot.c").read_bytes())
        self.assertIn(b"store read bl33 ", (dst / "common/env_mmc.c").read_bytes())
        subprocess.run(["make", gen.TARGET + "_defconfig"], cwd=dst, check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertIn(f'CONFIG_SYS_BOARD="{gen.TARGET}"', (dst / "build/.config").read_text())
        built = (dst / "build/.config").read_text()
        self.assertNotIn("CONFIG_KALLSYMS=y", built)
        self.assertNotIn("CONFIG_AMLOGIC_TIME_PROFILE=y", built)
