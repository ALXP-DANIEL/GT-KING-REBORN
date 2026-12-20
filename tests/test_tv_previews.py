"""Host checks for the optional TV Settings preview shell."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET


class TvPreviewTests(unittest.TestCase):
    def test_preview_resources_and_actions(self):
        patches = Path(__file__).resolve().parents[1] / "patches/spoofing-hub/packages_apps_TvSettings"
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init", "-q"], cwd=tmp, check=True)
            for patch in sorted(patches.glob("*.patch")):
                subprocess.run(["git", "apply", "--exclude=Settings/res/xml/device*", patch],
                               cwd=tmp, check=True)
            root = Path(tmp) / "Settings"
            xml = ET.parse(root / "res/xml/spoofing_hub.xml")
            strings = ET.parse(root / "res/values/spoofing_hub_strings.xml")
            names = {item.attrib["name"] for item in strings.getroot()}
            android = "{http://schemas.android.com/apk/res/android}"
            keys = [item.get(android + "key") for item in xml.iter() if android + "key" in item.attrib]
            self.assertEqual(len(keys), len(set(keys)))
            group = next(item for item in xml.iter() if item.get(android + "key") == "hub_previews")
            expected = {"apps", "tensor", "store", "integrity", "pixel"}
            self.assertTrue({"hub_preview_" + name for name in expected} <=
                            {item.get(android + "key") for item in group})
            features = next(item for item in xml.iter()
                            if item.get(android + "title") == "@string/hub_features_title")
            self.assertIn("pi_tensor_spoof", [item.get(android + "key") for item in features])
            for row in group:
                self.assertEqual(row.tag, "Preference")
                self.assertEqual(row.get(android + "persistent"), "false")
                self.assertFalse(list(row))
                for field in ("title", "summary"):
                    self.assertIn(row.attrib[android + field], {"@string/" + n for n in names})
            java = next(root.rglob("SpoofingHubFragment.java")).read_text()
            self.assertIn("this::showPreview", java)
            self.assertFalse(set(re.findall(r"R\.string\.(hub_\w+)", java)) - names)
            preview = java.split("private boolean showPreview(", 1)[1].split("private void confirm(", 1)[0]
            self.assertIn("setNegativeButton(R.string.hub_close, null)", preview)
            self.assertIn("requestFocus()", preview)
            self.assertNotRegex(preview, r"setPositiveButton|Settings\.|startActivity|putString|putInt")

    def test_default_page_is_read_only_and_repeatable(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            tv = Path(tmp) / "packages/apps/TvSettings"
            xml = tv / "Settings/res/xml"
            xml.mkdir(parents=True)
            subprocess.run(["git", "init", "-q", tv], check=True)
            for suffix in ("", "_two_panel", "_vendor", "_x"):
                vendor = suffix == "_vendor"
                fragment = "device.display.daydream.EnergySaver" if vendor else "system.DateTime"
                icon = "ic_settings_energy_saver" if vendor else "ic_access_time"
                (xml / f"device{suffix}.xml").write_text(f'''<PreferenceScreen xmlns:android="http://schemas.android.com/apk/res/android">
    <Preference
        android:icon="@drawable/ic_buttons"
        android:key="button_settings"
        android:title="@string/system_buttons"/>
    <Preference
        android:fragment="com.android.tv.settings.{fragment}Fragment"
        android:icon="@drawable/{icon}"
        android:key="next" />
</PreferenceScreen>
''')
            cmd = ["bash", root / "scripts/install-tv-preview.sh", tmp]
            for _ in range(2):
                subprocess.run(cmd, check=True)
            for page in xml.glob("device*.xml"):
                ET.parse(page)
                self.assertEqual(page.read_text().count("B922HubFragment"), 1)
            screen = ET.parse(xml / "b922_hub.xml")
            self.assertEqual(len(list(screen.iter("Preference"))), 7)
            self.assertFalse(list(screen.iter("SwitchPreference")))
            java = next(tv.rglob("B922HubFragment.java"))
            self.assertNotIn("android.provider", java.read_text())
            java.write_text("local edit")
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertEqual(java.read_text(), "local edit")
