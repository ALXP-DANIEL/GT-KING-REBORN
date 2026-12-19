"""Tests for the narrowly scoped AdServices Soong visibility patch."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/patch-adservices-visibility.py"
PACKAGE = "//device/beelink/galilei_b922/googletv/prebuilt:__pkg__"

ANDROID_BP = """java_library {
    name: "android.ext.adservices",
    static_libs: ["framework-adservices.impl"],
    visibility: [
        "//device/google:__subpackages__",
        "//external/chromium-webview:__subpackages__",
        "//external/vanadium:__subpackages__",
        "//packages/modules/AdServices:__subpackages__",
        "//packages/modules/ExtServices:__subpackages__",
        "//vendor:__subpackages__",
    ],
    apex_available: ["com.android.extservices"],
}

java_library {
    name: "unrelated.module",
    visibility: ["//somewhere:__subpackages__"],
}
"""


class AdServicesVisibilityTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.top = Path(self.temp.name)
        self.bp = (
            self.top
            / "packages/modules/AdServices/adservices/framework/Android.bp"
        )
        self.bp.parent.mkdir(parents=True)
        self.bp.write_text(ANDROID_BP, encoding="utf-8")

    def run_patcher(self, success=True):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(self.top)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result

    def test_adds_only_b922_package_and_preserves_existing_visibility(self):
        self.run_patcher()
        updated = self.bp.read_text(encoding="utf-8")
        self.assertEqual(updated.count(f'"{PACKAGE}"'), 1)
        for entry in (
            "//device/google:__subpackages__",
            "//external/chromium-webview:__subpackages__",
            "//external/vanadium:__subpackages__",
            "//packages/modules/AdServices:__subpackages__",
            "//packages/modules/ExtServices:__subpackages__",
            "//vendor:__subpackages__",
        ):
            self.assertIn(f'"{entry}"', updated)
        unrelated = updated.split('name: "unrelated.module"', 1)[1]
        self.assertNotIn(PACKAGE, unrelated)

    def test_is_idempotent(self):
        self.run_patcher()
        first = self.bp.read_bytes()
        result = self.run_patcher()
        self.assertEqual(self.bp.read_bytes(), first)
        self.assertIn("already present", result.stdout)

    def test_fails_without_target_module_and_preserves_file(self):
        original = 'java_library {\n    name: "some.other.module",\n}\n'
        self.bp.write_text(original, encoding="utf-8")
        self.run_patcher(success=False)
        self.assertEqual(self.bp.read_text(encoding="utf-8"), original)

    def test_fails_without_visibility_list_and_preserves_file(self):
        original = 'java_library {\n    name: "android.ext.adservices",\n}\n'
        self.bp.write_text(original, encoding="utf-8")
        self.run_patcher(success=False)
        self.assertEqual(self.bp.read_text(encoding="utf-8"), original)


if __name__ == "__main__":
    unittest.main()
