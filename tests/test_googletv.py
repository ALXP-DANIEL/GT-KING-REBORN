"""Offline tests for the Google TV archive installer and generated Android modules."""
import hashlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]


class GoogleTvTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.script = self.root / "scripts/fetch-googletv.sh"
        self.script.parent.mkdir()
        shutil.copyfile(ROOT / "scripts/fetch-googletv.sh", self.script)
        self.aapt = self.root / "aapt2"
        self.aapt.write_text("""#!/bin/sh
test "$1" = dump && test "$2" = badging || exit 2
echo "package: name='fixture'"
echo "uses-library:'tv-services-client'"
echo "uses-library-not-required:'androidx.window.extensions'"
echo "uses-library-not-required:'androidx.window.sidecar'"
""")
        self.aapt.chmod(0o755)
        self.pre = self.root / "device/beelink/galilei_b922/googletv/prebuilt"
        self.pre.mkdir(parents=True)
        (self.pre / "previous").write_text("intact")
        self.zip = self.root / "MindTheGapps-17.0.0-arm-ATV-gtv-20261218_003556.zip"

    def fixture(self, abi="armeabi-v7a", extra=None, version=37, overrides="Catapult"):
        apk = io.BytesIO()
        with zipfile.ZipFile(apk, "w") as z:
            z.writestr(f"lib/{abi}/libexample.so", b"test")
        with zipfile.ZipFile(self.zip, "w") as z:
            z.writestr("build.prop", f"arch=arm\nversion={version}\n")
            z.writestr("overrides", overrides)
            for name in ("TVLauncherXPrebuilt", "TVDreamXPrebuilt", "LatinIMEGoogleTvPrebuilt"):
                z.writestr(f"system/product/priv-app/{name}/{name}.apk", apk.getvalue())
            z.writestr("system/product/overlay/ExampleOverlay.apk", apk.getvalue())
            z.writestr("system/product/priv-app/Parent/m/independent/Child.apk", apk.getvalue())
            z.writestr("system/system_ext/framework/com.android.libraries.tv.tvsystem.jar", b"jar")
            z.writestr("system/system_ext/etc/permissions/com.android.libraries.tv.tvsystem.xml", b"<permissions/>")
            z.writestr("system/system_ext/etc/permissions/example.xml", b"<permissions/>")
            if extra:
                z.writestr(extra, b"test")
        self.checksum = Path(str(self.zip) + ".sha256sum")
        self.checksum.write_text(hashlib.sha256(self.zip.read_bytes()).hexdigest())

    def install(self, success=True):
        run = subprocess.run(["bash", self.script], capture_output=True, text=True,
                             env=dict(os.environ, AAPT2=str(self.aapt), MTG_ARCH="arm", MTG_ZIP=str(self.zip)))
        self.assertEqual(run.returncode == 0, success, run.stderr)
        if not success:
            self.assertEqual((self.pre / "previous").read_text(), "intact")
        self.assertFalse(list(self.pre.parent.glob(".stage.*")))
        return run.stderr

    def test_private_gms_resource_diagnostics(self):
        self.fixture()
        with zipfile.ZipFile(self.zip, "a") as z:
            z.writestr(
                "system/product/priv-app/PrebuiltGmsCorePano/PrebuiltGmsCorePano.apk",
                z.read("system/product/overlay/ExampleOverlay.apk"),
            )
        self.checksum.write_text(hashlib.sha256(self.zip.read_bytes()).hexdigest())
        self.aapt.write_text(self.aapt.read_text() + """
echo "$3: warn: invalid type name 'LEMON_languages' for type with ID 26." >&2
echo "$3: warn: invalid type name 'LEMON_transformed_from_plurals' for type with ID 27." >&2
echo "$3: warn: invalid type name 'LEMON_transformed_from_string' for type with ID 28." >&2
echo "$3: warn: unrelated" >&2
""")
        log = self.install()
        self.assertNotIn("PrebuiltGmsCorePano.apk: warn: invalid type name", log)
        self.assertIn("PrebuiltGmsCorePano.apk: warn: unrelated", log)
        for diagnostic in (
            "LEMON_languages",
            "LEMON_transformed_from_plurals",
            "LEMON_transformed_from_string",
        ):
            self.assertIn(f"TVLauncherXPrebuilt.apk: warn: invalid type name '{diagnostic}'", log)

    def test_preserved_apks_and_repeat_install(self):
        self.fixture()
        self.install()
        self.install()
        bp = (self.pre / "Android.bp").read_text()
        self.assertEqual(bp.count("preprocessed: true"), 3)
        launcher = bp.split('name: "TVLauncherXPrebuilt"', 1)[1].split("}", 1)[0]
        for module in ("Catapult", "TvLauncherNoGMS", "TvSampleLeanbackLauncher",
                       "TVLauncherNoGMS", "TVRecommendations", "TVRecommendationsNoGMS"):
            self.assertIn(f'"{module}"', launcher)
        self.assertNotIn("LineageSetupWizard", bp)
        self.assertEqual(bp.count('uses_libs: ["tv-services-client"]'), 3)
        self.assertIn('optional_uses_libs: ["androidx.window.extensions", "androidx.window.sidecar"]', bp)
        mk = (self.pre / "Android.mk").read_text()
        self.assertEqual(mk.count("LOCAL_USES_LIBRARIES := tv-services-client"), 2)
        self.assertIn("LOCAL_OPTIONAL_USES_LIBRARIES := androidx.window.extensions androidx.window.sidecar", mk)
        self.assertIn("LOCAL_INSTALLED_MODULE_STEM := ExampleOverlay.apk", mk)
        self.assertIn("LOCAL_INSTALLED_MODULE_STEM := Child.apk", mk)
        self.assertIn("$(TARGET_COPY_OUT_PRODUCT)/priv-app/Parent/m/independent", mk)
        self.assertEqual(mk.count("LOCAL_SDK_VERSION := current"), 2)
        product = (self.pre / "googletv-generated.mk").read_text()
        self.assertNotIn(".apk:", product)
        self.assertNotIn("com.android.libraries.tv.tvsystem.", product)
        self.assertIn("$(TARGET_COPY_OUT_SYSTEM_EXT)/etc/permissions/example.xml", product)

    def test_unreviewed_override_preserves_previous(self):
        self.fixture(overrides="Catapult\nUnexpectedApp")
        self.assertIn("UnexpectedApp", self.install(success=False))

    def test_wrong_platform_metadata(self):
        self.fixture(version=36)
        self.assertIn("API 37", self.install(success=False))

    def test_manifest_reader_failure_preserves_previous(self):
        self.fixture()
        self.aapt.write_text("#!/bin/sh\nexit 1\n")
        self.assertIn("Unable to read APK manifest", self.install(success=False))

    def test_reject_wrong_abi_even_with_arm_filename(self):
        self.fixture("arm64-v8a")
        self.assertIn("no 32-bit ARM libraries", self.install(False))

    def test_reject_bad_hash(self):
        self.fixture()
        self.checksum.write_text("0" * 64)
        self.assertIn("SHA-256 mismatch", self.install(False))

    def test_reject_path_escape(self):
        self.fixture(extra="system/product/../../outside")
        self.assertIn("Unsafe Google TV payload path", self.install(False))

    def test_source_update_preserves_local_files(self):
        self.fixture()
        self.install()
        saved = list((self.root / ".cache").glob("previous-gtv-*/prebuilt/previous"))
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0].read_text(), "intact")
        helper = self.root / "scripts/install-b922.py"
        shutil.copyfile(ROOT / "scripts/install-b922.py", helper)
        for name in ("make-b922-multidtb.py", "prepare-radio.py", "patch-b922-bl33-env.py", "hook.py", "b922_sparse.py"):
            shutil.copyfile(ROOT / "scripts" / name, helper.with_name(name))
        device = Path("device/beelink/galilei_b922")
        (self.root / device / "device.mk").write_text("new")
        kernel = Path("kernel/beelink/galilei_b922-build/dts")
        (self.root / kernel).mkdir(parents=True)
        (self.root / kernel / "rev.dts").write_text("updated DTS")
        top = self.root / "checkout"
        (top / ".repo").mkdir(parents=True)
        dts = top / "kernel/platform/kernel-5.15/vendor/amlogic/common_drivers/arch/arm64/boot/dts/amlogic"
        dts.mkdir(parents=True)
        (dts / "rev.dts").write_text("old DTS")
        (top / device).mkdir(parents=True)
        (top / device / "local.txt").write_text("keep")
        (top / device / "device.mk").write_text("previous")
        old = top / device / "googletv/prebuilt/stale.apk"
        old.parent.mkdir(parents=True)
        old.write_text("obsolete")
        for _ in range(2):
            subprocess.run(["python3", helper, top], capture_output=True, check=True)
        self.assertEqual((top / device / "local.txt").read_text(), "keep")
        self.assertEqual((top / device / "device.mk").read_text(), "new")
        self.assertFalse(old.exists())
        self.assertEqual((dts / "rev.dts").read_text(), "updated DTS")
        backups = list((top / ".repo").glob("b922-backup-*"))
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / device / "device.mk").read_text(), "previous")
        self.assertEqual((backups[0] / old.relative_to(top)).read_text(), "obsolete")
        self.assertEqual((backups[0] / dts.relative_to(top) / "rev.dts").read_text(), "old DTS")

        marker = self.pre / ".source-sha256"
        marker.unlink()
        failed = subprocess.run(["python3", helper, top], env=dict(os.environ, WITH_GOOGLETV="false"),
                                capture_output=True)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn(b".source-sha256", failed.stderr)
        self.assertTrue((old.parent / ".source-sha256").exists())
        self.assertTrue((top / device / "local.txt").exists())

    def test_online_resume_and_failed_force_refresh(self):
        self.fixture()
        cache = self.root / "cache"
        cache.mkdir()
        final = cache / self.zip.name
        partial = cache / (self.zip.name + ".part")
        partial.write_bytes(self.zip.read_bytes()[:80])
        curl = self.script.parent / "curl"
        curl.write_text("""#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
source = Path(os.environ["TEST_ARCHIVE"])
if args[-1].endswith("/releases"):
    print(json.dumps([{"assets": [
        {"name": source.name, "browser_download_url": "https://fixture/zip"},
        {"name": source.name + ".sha256sum", "browser_download_url": "https://fixture/sum"}
    ]}]))
else:
    output = Path(args[args.index("-o") + 1])
    if args[-1].endswith("/sum"):
        output.write_bytes(Path(str(source) + ".sha256sum").read_bytes())
    elif os.environ.get("FORCE") == "1":
        output.write_bytes(b"corrupt download")
    else:
        assert "-C" in args and output.stat().st_size == 80
        with output.open("ab") as f:
            f.write(source.read_bytes()[80:])
""")
        curl.chmod(0o755)
        env = dict(os.environ, AAPT2=str(self.aapt), MTG_ZIP="", MTG_ARCH="arm", CACHE_DIR=str(cache),
                   PATH=f"{self.script.parent}:{os.environ['PATH']}", FORCE="0",
                   TEST_ARCHIVE=str(self.zip))
        subprocess.run(["bash", self.script], env=env, capture_output=True, check=True)
        self.assertEqual(final.read_bytes(), self.zip.read_bytes())
        self.assertFalse(partial.exists())
        original = (self.pre / "Android.bp").read_bytes()
        failed = subprocess.run(["bash", self.script], env=dict(env, FORCE="1"),
                                capture_output=True)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn(b"SHA-256 mismatch", failed.stderr)
        self.assertEqual(final.read_bytes(), self.zip.read_bytes())
        self.assertEqual((self.pre / "Android.bp").read_bytes(), original)
