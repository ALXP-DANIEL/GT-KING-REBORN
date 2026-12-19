"""Static checks for B922 remote and radio packaging, independent of Android build tools."""
from pathlib import Path
import re
import unittest
import runpy

ROOT = Path(__file__).resolve().parents[1]
DEVICE = ROOT / "device/beelink/galilei_b922"
KERNEL = ROOT / "kernel/beelink/galilei_b922-build"


class PeripheralTest(unittest.TestCase):
    def test_background_cpusets(self):
        name = "init.amlogic.target.rc"
        self.assertIn(f"$(LOCAL_PATH)/init/{name}:$(TARGET_COPY_OUT_VENDOR)/etc/init/hw/{name}",
                      (DEVICE / "device.mk").read_text())
        actions = [line.strip() for line in (DEVICE / "init" / name).read_text().splitlines()
                   if line.strip() and not line.startswith("#")]
        self.assertEqual(actions[0], "on property:sys.boot_completed=1")
        self.assertCountEqual(actions[1:], [
            f"write /dev/cpuset/{group}/cpus 0-1"
            for group in ("background", "restricted", "system-background")
        ])

    def test_ir_tables(self):
        layout = (DEVICE / "keylayout/Vendor_0001_Product_0001.kl").read_text()
        entries = re.findall(r"^key\s+(\d+)\s+(\w+)", layout, re.M)
        keys = dict(entries)
        self.assertEqual(len(keys), len(entries), "duplicate Linux key code")
        navigation = {"DPAD_CENTER", "DPAD_LEFT", "DPAD_RIGHT", "DPAD_UP", "DPAD_DOWN",
                      "BACK", "HOME", "POWER", "VOLUME_UP", "VOLUME_DOWN", "VOLUME_MUTE"}
        for i, custom in enumerate(("0x7f80", "0xfe01", "0xbd02"), 1):
            table = (DEVICE / f"remote/remote.tab{i}").read_text()
            self.assertRegex(table, rf"(?m)^custom_code\s*=\s*{custom}\b")
            mappings = re.findall(r"^\s*(0x[\da-fA-F]+)\s+(\d+)", table, re.M)
            self.assertEqual(len(mappings), len({int(x, 16) for x, _ in mappings}))
            labels = {keys.get(code) for _, code in mappings}
            self.assertFalse(navigation - labels, (i, navigation - labels))
            if i == 2:
                self.assertTrue({"CHANNEL_UP", "CHANNEL_DOWN", "MEDIA_PLAY_PAUSE",
                                 "MEDIA_NEXT", "MEDIA_PREVIOUS", "MEDIA_STOP"} <= labels)

    def test_wireless_files(self):
        mk = (DEVICE / "device.mk").read_text()
        for chip, module, bt in (("4356a2", "6356", "bcm43569a2"), ("4359c0", "6398s", "BCM4359C0")):
            for suffix in ("", "_apsta", "_p2p"):
                name = f"fw_bcm{chip}_ag{suffix}.bin"
                self.assertIn(f"firmware/wifi/{name}:$(WIFI_FIRMWARE_OUT_PATH)/{name}", mk)
                self.assertGreater((DEVICE / "firmware/wifi" / name).stat().st_size, 0)
            nvram = f"nvram_ap{module}.txt"
            self.assertTrue((DEVICE / "firmware/wifi" / nvram).is_file())
            self.assertIn(f"firmware/wifi/{nvram}:$(WIFI_FIRMWARE_OUT_PATH)/{nvram}", mk)
            self.assertIn(f"firmware/bluetooth/{bt}.hcd:$(TARGET_COPY_OUT_VENDOR)/etc/bluetooth/{bt}.hcd", mk)
            self.assertGreater((DEVICE / "firmware/bluetooth" / (bt + ".hcd")).stat().st_size, 0)
        conf = (DEVICE / "firmware/bluetooth/bt_vendor.conf").read_text()
        self.assertIn("FwPatchFilePath = /vendor/etc/bluetooth/", conf)
        self.assertIn("UartPort = /dev/ttyS1", conf)

    def test_module_lists(self):
        modules = runpy.run_path(str(KERNEL / "modules.bzl"))
        declared = modules["TARGET_MODULES"] + modules["COMMON_DRIVERS_MODULES"]
        removed = set(modules["MODULES_OUT_REMOVE"])
        self.assertFalse(removed - set(declared))
        available = {Path(path).name for path in declared if path not in removed}
        system = {Path(path).name for path in modules["SYSTEM_DLKM_MODULES"]}
        self.assertFalse(available & system)
        self.assertTrue({"zram.ko", "zsmalloc.ko"} <= system)
        build = (KERNEL / "BUILD.bazel").read_text()
        self.assertIn('bcmdhd_591_sdio_module(name = "wlan_ap6356"', build)
        self.assertIn('":wlan_ap6356"', build)
        available.add("dhd.ko")
        for name in ("ramdisk", "vendor_dlkm"):
            load = (DEVICE / f"{name}.modules.load").read_text().split()
            self.assertEqual(len(load), len(set(load)))
            self.assertFalse(set(load) - available, sorted(set(load) - available))
        self.assertTrue({"amlogic-realtek.ko", "amlogic-mdio-g12a.ko", "rtc-hym8563.ko",
                         "dhd.ko", "cfg80211.ko", "amlogic-wireless.ko"} <= set(load))
