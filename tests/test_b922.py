"""Host-side regression checks, no Android checkout or connected box required."""
import gzip
import hashlib
import runpy
import os
import xml.etree.ElementTree as ET
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

from boot_fixture import first_stage
from zipfile import ZipFile
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
DEVICE = ROOT / "device/beelink/galilei_b922"
PACKER = ROOT / "scripts/make-b922-multidtb.py"


def fdt(rev, old=False, cache=1120, mask_bit=0):
    names = bytearray()
    tree = bytearray()

    def u32(n):
        return struct.pack(">I", n)

    def node(name):
        tree.extend(u32(1) + name.encode() + bytes(4 - len(name) % 4))

    def prop(name, value):
        tree.extend(u32(3) + u32(len(value)) + u32(len(names)) + value + bytes(-len(value) % 4))
        names.extend(name.encode() + b"\0")

    node("")
    prop("amlogic-dt-id", b"g12b_w400_" + rev + b"\0")
    node("partitions")
    layout = "logo recovery misc dtbo cri_data param boot rsv metadata vbmeta tee frp bl33 super cache data".split()
    sizes = [8, 24, 8, 8, 8, 16, 16, 16, 16, 2, 32, 2, 2, 3076, cache, None]
    if old:
        layout[7:12] = ["frp", "rsv", "metadata", "vbmeta", "tee"]
        sizes[7:12] = [2, 6, 16, 2, 32]
    prop("parts", u32(len(layout)))
    for i in range(len(layout)):
        prop(f"part-{i}", u32(i + 1))
    for i, name in reversed(list(enumerate(layout))):
        node(name)
        prop("pname", name.encode() + b"\0")
        prop("phandle", u32(i + 1))
        mask = 4 if name == "data" else 2 if name in ("param", "cache", "cri_data") else 1
        prop("mask", u32(mask | (mask_bit if name == "cache" else 0)))
        prop("size", struct.pack(">Q", sizes[i] << 20) if sizes[i] else b"\xff" * 8)
        tree.extend(u32(2))
    tree.extend(u32(2) + u32(2) + u32(9))
    length = 56 + len(tree) + len(names)
    return struct.pack(">10I", 0xd00dfeed, length, 56, 56 + len(tree), 40,
                       17, 16, 0, len(names), len(tree)) + bytes(16) + tree + names


class SetupTest(unittest.TestCase):
    def test_google_image_policy(self):
        with tempfile.TemporaryDirectory() as path:
            top = Path(path)
            common = top / "device/amlogic/g12-common/BoardConfigCommon.mk"
            common.parent.mkdir(parents=True)
            (top / "device/beelink").symlink_to(DEVICE.parent)
            common.write_text("""ifneq ($(WITHOUT_RESERVED_SIZE),true)
BOARD_PRODUCTIMAGE_PARTITION_RESERVED_SIZE := 485000000
endif
BOARD_SYSTEMIMAGE_FILE_SYSTEM_TYPE := ext4
BOARD_SYSTEM_EXTIMAGE_FILE_SYSTEM_TYPE := ext4
BOARD_PRODUCTIMAGE_FILE_SYSTEM_TYPE := ext4
""")
            (top / "Makefile").write_text("""include device/beelink/galilei_b922/BoardConfig.mk
all:
	@echo $(foreach p,SYSTEM SYSTEM_EXT PRODUCT,$(BOARD_$(p)IMAGE_FILE_SYSTEM_TYPE)) $(BOARD_PRODUCTIMAGE_PARTITION_RESERVED_SIZE)
""")
            for flag in ("true", "false"):
                actual = subprocess.check_output(["make", "WITH_GOOGLETV=" + flag], cwd=top, text=True)
                self.assertEqual(actual.strip(), "erofs erofs erofs")

    def test_fixed_product(self):
        with tempfile.TemporaryDirectory() as path:
            top = Path(path)
            for stack in ("libbt", "wlan/bcmdhd"):
                stub = top / "hardware/broadcom" / stack / "firmware"
                stub.mkdir(parents=True)
                (stub / ("bluetooth.mk" if stack == "libbt" else "wifi.mk")).touch()
            (top / "Makefile").write_text(
                f"LOCAL_PATH := {DEVICE}\n"
                "inherit-product = $(eval products += $(1))\n"
                f"include {DEVICE}/device.mk\n"
                "all:\n\t@echo $(TARGET_HAS_TEE) $(PRODUCT_PACKAGES) $(products)\n")
            env = os.environ.copy()
            for key in ("WITH_GOOGLETV", "B922_WITH_TEE"):
                env.pop(key, None)
            for google, tee in [(True, True), (False, True), (True, False), (False, False)]:
                args = ["make"]
                if not google:
                    args.append("WITH_GOOGLETV=false")
                if not tee:
                    args.append("B922_WITH_TEE=false")
                output = subprocess.check_output(args, cwd=top, env=env, text=True)
                self.assertEqual(output.split()[0], "true")
                self.assertIn("b922_tee_supplicant", output)
                self.assertIn("googletv.mk", output)
                self.assertIn("g12-common/g12.mk", output)

    def test_full_build_requires_radio(self):
        with tempfile.TemporaryDirectory() as path:
            build = Path(path) / "build"
            build.mkdir()
            (build / "envsetup.sh").write_text('breakfast() { true; }\nmka() { echo "targets=$*"; }\n')
            cmd = ["bash", ROOT / "scripts/build-b922.sh"]
            env = dict(os.environ, TOP=path, WITH_GOOGLETV="true")
            bp = Path(path) / "packages/modules/AdServices/adservices/framework/Android.bp"
            bp.parent.mkdir(parents=True)
            bp.write_text('java_library {\n    name: "android.ext.adservices",\n'
                          '    visibility: [\n    ],\n}\n')
            missing = subprocess.run(cmd + ["build"], env=env, capture_output=True)
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn(b"Run setup and graphics", missing.stderr)
            self.assertNotIn(b"targets=", missing.stdout)

            # Exercise the real wrapper with two local fixtures in place of the proprietary bytes.
            scripts = Path(path) / "source/scripts"
            scripts.mkdir(parents=True)
            for script in ("build-b922.sh", "prepare-radio.py", "patch-adservices-visibility.py"):
                shutil.copy(ROOT / "scripts" / script, scripts)
            cmd = ["bash", scripts / "build-b922.sh"]
            checker = ROOT / "scripts/fetch-b922-graphics.py"
            source = checker.read_text()
            vendor = Path(path) / "vendor/beelink/galilei_b922"
            for name, digest in runpy.run_path(str(checker))["FILES"].items():
                blob = vendor / "proprietary" / name
                blob.parent.mkdir(parents=True, exist_ok=True)
                blob.write_bytes(name.encode())
                source = source.replace(digest, hashlib.sha256(name.encode()).hexdigest())
            (scripts / checker.name).write_text(source)
            modules = ("libGLES_mali", "arm.graphics-V1-ndk_platform", "vendor_lib_hw_vulkan_amlogic_so")
            (vendor / "Android.bp").write_text("".join(f'name: "{m}",\n' for m in modules))
            (vendor / "galilei_b922-vendor.mk").write_text("PRODUCT_PACKAGES += " + " ".join(modules))
            (vendor / "BoardConfigVendor.mk").touch()
            rules = vendor / "Android.mk"
            rules.write_text("$(call add-radio-file-sha1-checked,radio/bootloader.img,abc)")
            stale = subprocess.run(cmd + ["build"], env=env, capture_output=True)
            self.assertNotEqual(stale.returncode, 0)
            self.assertIn(b"factory firmware", stale.stderr)
            self.assertNotIn(b"targets=", stale.stdout)
            rules.write_text("# no radio dependencies")
            missing = subprocess.run(cmd + ["build"], env=env, capture_output=True)
            self.assertNotEqual(missing.returncode, 0)
            self.assertNotIn(b"targets=", missing.stdout)
            (scripts / "prepare-radio.py").write_text(
                "import sys\nassert sys.argv[1:] == ['--check', " + repr(str(vendor / "radio")) + "]\n")
            (scripts / "install-tv-preview.sh").write_text('echo preview-installed')
            (scripts / "setup-ksu-next.sh").write_text("echo ksu-ready")
            config = Path("galilei_b922-build/build.config.galilei_b922")
            for base in (scripts.parent / "kernel/beelink", Path(path) / "kernel/platform/kernel-5.15/vendor/beelink"):
                (base / config).parent.mkdir(parents=True)
                shutil.copy(ROOT / "kernel/beelink" / config, base / config)
            board = Path(path) / DEVICE.relative_to(ROOT)
            (board / "googletv/prebuilt").mkdir(parents=True)
            source_board = scripts.parent / DEVICE.relative_to(ROOT)
            (source_board / "googletv").mkdir(parents=True)
            for file in ("device.mk", "BoardConfig.mk", "googletv/googletv.mk"):
                shutil.copy(DEVICE / file, source_board / file)
                shutil.copy(DEVICE / file, board / file)
            absent = subprocess.run(cmd + ["build"], env=env, capture_output=True)
            self.assertNotEqual(absent.returncode, 0)
            self.assertIn(b"Missing Google TV payload", absent.stderr)
            (board / "googletv/prebuilt/googletv-generated.mk").write_text("# fixture")
            result = subprocess.run(cmd + ["build"], env=env, capture_output=True, check=True)
            self.assertIn(b"ksu-ready", result.stdout)
            self.assertIn(b"preview-installed", result.stdout)
            self.assertIn(b"targets=bacon aml_install aml_upgrade\n", result.stdout)
            (board / "device.mk").write_text("# old product")
            stale = subprocess.run(cmd + ["build"], env=env, capture_output=True)
            self.assertNotEqual(stale.returncode, 0)
            self.assertIn(b"stale", stale.stderr)
            factory = subprocess.run(cmd + ["factory"], env=env, capture_output=True)
            self.assertNotEqual(factory.returncode, 0)
            self.assertNotIn(b"targets=", factory.stdout)

    def test_synced_setup_preserves_checkout(self):
        with tempfile.TemporaryDirectory() as path:
            top = Path(path)
            repo = top / ".repo"
            snippet = repo / "manifests/snippets/kernel-5.15.xml"
            snippet.parent.mkdir(parents=True)
            snippet.write_text("<manifest/>")
            manifest = repo / "local_manifests/galilei_b922.xml"
            manifest.parent.mkdir()
            manifest.write_text("<manifest><!--local--></manifest>")
            (top / "frameworks/base").mkdir(parents=True)
            platform = top / "kernel/platform/kernel-5.15"
            for name in ("tools/bazel", "tools/dtbtool/BUILD.bazel", "tools/dtbtool/dtbTool.c",
                         "vendor/amlogic/kernel/kernel_platform.bzl",
                         "vendor/amlogic/common_drivers/arch/arm64/boot/dts/amlogic/mesong12b.dtsi"):
                file = platform / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.touch()
            # Offline source fixture. The Google TV download has separate archive tests.
            src = top / "source"
            shutil.copytree(ROOT / "scripts", src / "scripts")
            shutil.copytree(ROOT / "local_manifests", src / "local_manifests")
            shutil.copytree(ROOT / "kernel", src / "kernel")
            shutil.copytree(DEVICE, src / DEVICE.relative_to(ROOT), ignore=shutil.ignore_patterns("prebuilt"))
            (src / "scripts/fetch-googletv.sh").write_text(
                'cd "$(dirname "$0")/../device/beelink/galilei_b922/googletv"\n'
                'mkdir -p prebuilt && echo fixture > prebuilt/.source-sha256\n')
            (src / "scripts/setup-ksu-next.sh").write_text('touch "$TOP/ksu-ready"')
            (src / "scripts/install-tv-preview.sh").write_text('touch "$TOP/preview-installed"')
            bp = top / "packages/modules/AdServices/adservices/framework/Android.bp"
            bp.parent.mkdir(parents=True)
            bp.write_text('java_library {\n    name: "android.ext.adservices",\n'
                          '    visibility: [\n    ],\n}\n')
            env = dict(os.environ, TOP=path, WITH_GOOGLETV="false")
            command = ["bash", src / "scripts/build-b922.sh", "setup"]
            subprocess.run(command, env=env, capture_output=True, check=True)
            inode = manifest.stat().st_ino
            subprocess.run(command, env=env, capture_output=True, check=True)
            self.assertEqual(manifest.stat().st_ino, inode)
            backups = list(repo.glob("b922-backup-*/galilei_b922.xml"))
            self.assertEqual([f.read_text() for f in backups], ["<manifest><!--local--></manifest>"])
            self.assertTrue((top / "ksu-ready").exists())
            self.assertTrue((top / "preview-installed").exists())
            self.assertTrue((top / DEVICE.relative_to(ROOT) / "googletv/prebuilt/.source-sha256").exists())
            self.assertTrue((top / DEVICE.relative_to(ROOT) / "build/prepare-radio.py").exists())
            manifest.unlink()
            manifest.symlink_to(snippet)
            rejected = subprocess.run(command, env=env, capture_output=True)
            self.assertNotEqual(rejected.returncode, 0)
            self.assertEqual(snippet.read_text(), "<manifest/>")

    def test_kernel_manifest(self):
        with tempfile.TemporaryDirectory() as path:
            top = Path(path)
            snippet = "manifests/snippets/kernel-5.15.xml"
            kernel = top / ".repo" / snippet
            kernel.parent.mkdir(parents=True)
            kernel.write_text("<manifest/>")
            directory = top / ".repo/local_manifests"
            for existing in (False, True):
                if existing:
                    (directory / "roomservice.xml").write_text(
                        f'<manifest><include name="{snippet}"/></manifest>')
                subprocess.run(["bash", ROOT / "scripts/build-b922.sh", "setup"],
                               env=dict(os.environ, TOP=path), capture_output=True, check=True)
                manifests = [ET.parse(p) for p in directory.glob("*.xml")]
                self.assertEqual([e.get("name") for m in manifests for e in m.findall("include")],
                                 [snippet])
                links = {e.get("dest") for m in manifests for e in m.findall("project/linkfile")}
                for name in ("BUILD.bazel", "dtbTool.c"):
                    self.assertIn("kernel/platform/kernel-5.15/tools/dtbtool/" + name, links)
                self.assertFalse((top / "device").exists())


class FactoryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.image = self.root / "dtb.img"
        self.a = self.root / "a.dtb"
        self.b = self.root / "b.dtb"
        self.a.write_bytes(fdt(b"a"))
        self.b.write_bytes(fdt(b"b"))
        self.run_tool(self.image, self.a, self.b)

    def run_tool(self, *args, success=True):
        result = subprocess.run([sys.executable, "-O", PACKER, *args], capture_output=True)
        self.assertEqual(result.returncode == 0, success, result.stderr)

    def test_vbmeta_header(self):
        import runpy
        inspect = runpy.run_path(str(ROOT / "scripts/check-b922-release.py"))["inspect_vbmeta"]
        header = bytearray(256 + 320 + 576)
        header[:4] = b"AVB0"
        struct.pack_into(">QQI", header, 12, 320, 576, 1)
        struct.pack_into(">6Q", header, 32, 0, 32, 32, 256, 0, 520)
        inspect(header, True)
        bad = header.copy()
        struct.pack_into(">I", bad, 28, 99)
        with self.assertRaisesRegex(ValueError, "algorithm"):
            inspect(bad, True)
        struct.pack_into(">I", bad, 28, 2)
        with self.assertRaisesRegex(ValueError, "signature extent"):
            inspect(bad, True)
        for flags, message in [(1, "hashtree disabled"), (2, "verification disabled"),
                               (3, "verification disabled"), (4, "Unknown AVB flags")]:
            struct.pack_into(">I", header, 120, flags)
            with self.assertRaisesRegex(ValueError, message):
                inspect(header, True)
        with self.assertRaisesRegex(ValueError, "unsigned"):
            inspect(b"AVB0" + bytes(252), True)
        with self.assertRaisesRegex(ValueError, "block lengths"):
            inspect(header[:-1], False)

    def packaged_modules(self):
        files = {"META/dynamic_partitions_info.txt":
                 "super_partition_size=3225419776\nsuper_amlogic_dynamic_partitions_group_size=3221225472\n"}
        for partition, source in (("RECOVERY/RAMDISK", "ramdisk"), ("VENDOR_DLKM", "vendor_dlkm"),
                                  ("SYSTEM_DLKM", None)):
            prefix = partition + "/lib/modules/"
            modules = ((DEVICE / f"{source}.modules.load").read_text().split()
                       if source else ["kernel/mm/zsmalloc.ko", "kernel/drivers/block/zram/zram.ko"])
            files[prefix + "modules.load"] = "\n".join(modules)
            for name in modules:
                files[prefix + name] = b"module"
        decoders = ["decoder_common", "amvdec_mh264", "amvdec_h265", "amvdec_vp9"]
        files["VENDOR/etc/init/hw/init.amlogic.media.rc"] = "\n".join(
            f"    insmod /vendor/lib/modules/{name}.ko" for name in decoders)
        for name in decoders + ["mali_kbase"]:
            files[f"VENDOR_DLKM/lib/modules/{name}.ko"] = b"module"
        return files

    def test_missing_packaged_modules(self):
        check = runpy.run_path(str(ROOT / "scripts/check-b922-release.py"))["check_modules"]
        for missing in ("amvdec_h265", "dhd", "zram", "dwc_otg", "mali_kbase"):
            with self.subTest(missing=missing), ZipFile(self.root / "missing.zip", "w") as archive:
                for name, data in self.packaged_modules().items():
                    if not name.endswith(f"/{missing}.ko"):
                        archive.writestr(name, data)
                with self.assertRaisesRegex(ValueError, missing):
                    check(archive)

    def ota_script(self, images, incremental):
        with patch.dict(sys.modules, common=SimpleNamespace(ZipWriteStr=ZipFile.writestr)):
            hooks = runpy.run_path(str(DEVICE / "releasetools/releasetools.py"))
        lines = []
        with ZipFile(self.root / "inputs.zip", "w") as target, ZipFile(self.root / "output.zip", "w") as output:
            for name, data in images.items():
                folder = "IMAGES/" if name in ("dtbo.img", "vbmeta.img") else "RADIO/"
                target.writestr(folder + name, data)
            info = SimpleNamespace(script=SimpleNamespace(AppendExtra=lines.append), output_zip=output)
            if incremental:
                info.target_zip = target
                hooks["IncrementalOTA_InstallEnd"](info)
            else:
                info.input_zip = target
                hooks["FullOTA_InstallEnd"](info)
        with ZipFile(self.root / "output.zip") as output:
            self.assertEqual({n: output.read(n) for n in output.namelist()}, images)
        return "\n".join(lines)

    def test_ota_hooks(self):
        images = {n + ".img": b"test" for n in ("dtb", "dtbo", "vbmeta", "logo")}
        self.assertEqual(self.ota_script(images, False), self.ota_script(images, True))
        for name in ("bootloader", "misc", "bl33"):
            with self.assertRaisesRegex(ValueError, "Factory images"):
                self.ota_script({**images, name + ".img": b"bad"}, True)

    def packaged_tee(self):
        root = DEVICE / "tee"
        files = {"VENDOR/" + str(path.relative_to(root)): path.read_bytes()
                 for pattern in ("lib/*.so", "bin/*", "lib/teetz/*.ta", "etc/init/*.rc")
                 for path in root.glob(pattern)}
        for name in ("libteec", "liboemcrypto", "libsecmem_shim"):
            files[f"VENDOR/lib/{name}.so"] = files["VENDOR/lib/libsecmem.so"]
        files["VENDOR/apex/com.google.android.widevine.nonupdatable.apex"] = b"apex"
        return files

    def test_required_tee(self):
        check = runpy.run_path(str(ROOT / "scripts/check-b922-release.py"))["check_tee"]
        path = self.root / "tee.zip"
        for files, error in [
            (self.packaged_tee(), None),
            ({}, "Missing"),
            ({**self.packaged_tee(), "VENDOR/lib/libteec.so": b"wrong"}, "ARM32"),
            ({**self.packaged_tee(), "VENDOR/lib/libsecmem.so": b"wrong"}, "mismatch"),
        ]:
            with ZipFile(path, "w") as archive:
                for name, data in files.items():
                    archive.writestr(name, data)
            with ZipFile(path) as archive:
                if error:
                    with self.assertRaisesRegex(ValueError, error):
                        check(archive)
                else:
                    check(archive)

    def test_release_archives(self):
        target = self.root / "target.zip"
        ota = self.root / "ota.zip"
        checker = ROOT / "scripts/check-b922-release.py"
        images = {"dtb.img": self.image.read_bytes(), "dtbo.img": b"overlay", "vbmeta.img": b"AVB0" + bytes(252)}
        script = "META-INF/com/google/android/updater-script"
        metadata = "META-INF/com/android/metadata"
        refs = self.ota_script(images, False)
        for change, extra, error in [
            ({}, {}, None),
            ({script: refs.replace("by-name/dtbo", "by-name/logo")}, {}, b"destination"),
            ({script: refs.replace(' == "0" || abort(', '; abort(')}, {}, b"unchecked DTB"),
            ({metadata: "pre-device=other"}, {}, b"device"),
            ({script: refs + "/dev/block/by-name/tee"}, {}, b"partition"),
            ({"dtb.img": b"other"}, {}, b"mismatch"),
            ({"bl33.img": b"raw"}, {}, b"Factory input"),
            ({}, {"META/dynamic_partitions_info.txt": "super_partition_size=3221225472"}, b"super_partition_size"),
            ({}, {"RADIO/bootloader.img": b"raw"}, b"Factory input"),
        ]:
            with ZipFile(target, "w") as archive:
                for name, data in images.items():
                    archive.writestr(("RADIO/" if name == "dtb.img" else "IMAGES/") + name, data)
                for name, data in {**self.packaged_modules(), **self.packaged_tee(), **extra}.items():
                    archive.writestr(name, data)
            with ZipFile(ota, "w") as archive:
                files = {**images, metadata: "pre-device=galilei_b922", script: refs, **change}
                for name, data in files.items():
                    archive.writestr(name, data)
            result = subprocess.run([sys.executable, checker, target, ota], capture_output=True)
            self.assertEqual(result.returncode == 0, error is None, result.stderr)
            if error:
                self.assertIn(error, result.stderr)

    def test_reject_wrong_inputs(self):
        original = self.image.read_bytes()
        for a, b in [(self.a, self.a), (self.b, self.a), (self.a, self.image)]:
            self.run_tool(self.image, a, b, success=False)
        self.assertEqual(self.image.read_bytes(), original)

    def test_uboot_offsets(self):
        # Non-A/B compose_ept merges cache into the fixed table before env.
        layout = dict(runpy.run_path(str(PACKER))["LAYOUT"])
        fixed = {"bootloader": 4, "reserved": 64, "cache": 0, "env": 8}
        fixed.update(layout)
        offsets = {}
        start = 0
        for name, size in fixed.items():
            offsets[name] = start
            start += (size or 0) + (32 if name == "bootloader" else 8)
        self.assertEqual([offsets[n] for n in ("env", "boot", "rsv", "tee", "data")],
                         [1236, 1372, 1396, 1454, 4598])
        self.assertIn(f"BOARD_SUPER_PARTITION_SIZE := {layout['super'] << 20}",
                      (DEVICE / "BoardConfig.mk").read_text())

    def test_stock_cache_geometry(self):
        board = (DEVICE / "BoardConfig.mk").read_text()
        self.assertIn("BOARD_CACHEIMAGE_PARTITION_SIZE := 1174405120",
                      board.split("include device/amlogic/g12-common/BoardConfigCommon.mk")[1])
        for bad in (fdt(b"a", cache=800), fdt(b"a", mask_bit=0x100)):
            self.a.write_bytes(bad)
            self.run_tool(self.image, self.a, self.b, success=False)

    def test_reject_stale_partitions(self):
        original = self.image.read_bytes()
        old = fdt(b"b", old=True)
        self.b.write_bytes(old)
        self.run_tool(self.image, self.a, self.b, success=False)
        self.assertEqual(self.image.read_bytes(), original)
        stale = original.replace(fdt(b"b"), old)
        for data in (stale, gzip.compress(stale)):
            self.image.write_bytes(data)
            self.run_tool("--check", self.image, success=False)

    def test_validate(self):
        good = self.image.read_bytes()
        self.run_tool("--check", self.image)
        for bad in (good[:-1], good[:12] + bytes(48) + good[60:],
                    good[:68] + good[12:68] + good[124:], bytes(262145)):
            self.image.write_bytes(bad)
            self.run_tool("--check", self.image, success=False)

    def test_sparse_payload_integrity(self):
        from io import BytesIO
        process = runpy.run_path(str(ROOT / "scripts/b922_sparse.py"))["process_image"]
        header = struct.pack("<I4H4I", 0xed26ff3a, 1, 0, 28, 12, 4096, 4, 4, 0)
        raw = struct.pack("<HHII", 0xcac1, 0, 1, 4108) + b"x" * 4096
        fill = struct.pack("<HHII", 0xcac2, 0, 2, 16) + b"ABCD"
        skip = struct.pack("<HHII", 0xcac3, 0, 1, 12)
        crc = struct.pack("<HHIII", 0xcac4, 0, 0, 16, 0)
        image = header + raw + fill + skip + crc
        self.assertEqual(process(BytesIO(image)), 16384)
        with tempfile.TemporaryFile() as expanded:
            self.assertEqual(process(BytesIO(image), expanded), 16384)
            self.assertEqual(expanded.read(), b"x" * 4096 + b"ABCD" * 2048 + bytes(4096))
        for bad in (image[:-1], image + b"x", header + raw + fill + crc + crc,
                    header + raw + fill + fill + crc, header + raw + fill + skip + b"x" * 16):
            with self.assertRaises(ValueError):
                process(BytesIO(bad))

    def test_factory_image_bounds(self):
        for name in ("boot", "recovery", "dtbo", "logo", "vbmeta", "bl33"):
            (self.root / (name + ".img")).write_bytes(b"raw")
        for extra in (0, 1):
            blocks = (3076 << 8) + extra
            header = struct.pack("<I4H4I", 0xed26ff3a, 1, 0, 28, 12, 4096, blocks, 1, 0)
            skip = struct.pack("<HHII", 0xcac3, 0, blocks, 12)
            (self.root / "super.img").write_bytes(header + skip)
            self.run_tool("--check-factory", self.root, "upgrade", success=not extra)
        (self.root / "super.img").write_bytes(b"raw")
        with (self.root / "vbmeta.img").open("wb") as image:
            image.truncate((2 << 20) + 1)
        self.run_tool("--check-factory", self.root, "upgrade", success=False)

    def test_factory_targets(self):
        dev = self.root / DEVICE.relative_to(ROOT)
        shutil.copytree(DEVICE / "factory", dev / "factory")
        (dev / "build").mkdir()
        shutil.copy(PACKER, dev / "build")
        for name in ("prepare-radio.py", "patch-b922-bl33-env.py", "hook.py", "b922_sparse.py"):
            shutil.copy(ROOT / "scripts" / name, dev / "build")
        self.image.write_bytes(gzip.compress(self.image.read_bytes()))
        radio = self.root / "vendor/beelink/galilei_b922/radio"
        radio.mkdir(parents=True)
        out = self.root / "out"
        out.mkdir()
        for stem in "boot recovery dtbo vbmeta logo super super_empty".split():
            (out / (stem + ".img")).write_bytes(b"image")
        (radio / "bl33.img").write_bytes(b"radio")
        (radio / "bootloader.img").write_bytes(
            first_stage())
        (radio / "misc.img").write_bytes(
            (b"boot-recovery".ljust(64, b"\0") + b"recovery\n").ljust(8 << 20, b"\0"))
        tool = self.root / "aml_image_packer"
        tool.write_text("""#!/bin/sh
set -eu
grep -q 'file="bl33.img"' "$2"
for file in $(grep '^file=' "$2" | cut -d '"' -f2); do test -s "$3/$file"; done
cp "$3/dtb.img" "$4"
""")
        tool.chmod(0o755)
        (self.root / "Makefile").write_text(
            "TARGET_DEVICE=galilei_b922\nPRODUCT_OUT=out\nACP=/bin/cp\n"
            "INSTALLED_2NDBOOTLOADER_TARGET=dtb.img\nHOST_OUT_EXECUTABLES=.\n"
            f"include {DEVICE}/build/tasks/factory.mk\n")
        with (self.root / "Makefile").open("a") as make:
            make.write("bacon: $(INSTALLED_RADIOIMAGE_TARGET)\n\t@echo radio=$(INSTALLED_RADIOIMAGE_TARGET)\n")
        (radio / "bl33.img").unlink()
        result = subprocess.run(["make", "bacon"], cwd=self.root, capture_output=True, check=True)
        self.assertEqual(result.stdout.strip(), b"radio=")
        for target in ("aml_install", "aml_upgrade"):
            cmd = ["make", "-B", target]
            bl = radio / "bl33.img"
            bl.write_bytes(b"U-Boot fixture".ljust(4096, b"\0"))
            subprocess.run(cmd, cwd=self.root, capture_output=True, check=True)
            self.assertEqual((out / (target + "_package.img")).read_bytes(), self.image.read_bytes())
            if target == "aml_install":
                with (radio / "misc.img").open("r+b") as misc:
                    misc.seek(73)
                    misc.write(b"--wipe_data\n")
                rejected = subprocess.run(cmd, cwd=self.root, capture_output=True)
                self.assertNotEqual(rejected.returncode, 0)
                self.assertIn(b"unexpected recovery arguments", rejected.stderr)
            bl.write_bytes(bytes(0x140001))
            result = subprocess.run(cmd, cwd=self.root, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"must fit", result.stdout)
            if target == "aml_install":
                (radio / "misc.img").unlink()


if __name__ == "__main__":
    unittest.main()
