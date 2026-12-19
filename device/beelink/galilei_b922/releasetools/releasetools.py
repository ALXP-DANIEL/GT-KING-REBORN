# SPDX-License-Identifier: Apache-2.0
"""B922 non-A/B OTA hooks. Factory images belong only in the Amlogic packages."""
import common


def FullOTA_InstallEnd(info):
    _install(info, info.input_zip)


def IncrementalOTA_InstallEnd(info):
    _install(info, info.target_zip)


def _install(info, target):
    names = set(target.namelist())
    forbidden = names.intersection({"RADIO/bootloader.img", "RADIO/bl33.img", "RADIO/misc.img"})
    if forbidden:
        raise ValueError(f"Factory images in OTA inputs: {sorted(forbidden)}")
    images = [("RADIO/dtb.img", 256 << 10), ("IMAGES/dtbo.img", 8 << 20)]
    if "RADIO/logo.img" in names:
        images.append(("RADIO/logo.img", 8 << 20))
    images.append(("IMAGES/vbmeta.img", 2 << 20))
    for path, limit in images:
        if not 0 < target.getinfo(path).file_size <= limit:
            raise ValueError(f"Invalid B922 image size: {path}")
    for path, _ in images:
        name = path.split("/")[-1]
        part = name[:-4]
        common.ZipWriteStr(info.output_zip, name, target.read(path))
        dest = "/tmp/dtb.img" if part == "dtb" else "/dev/block/by-name/" + part
        info.script.AppendExtra(
            f'package_extract_file("{name}", "{dest}") || abort("Failed to extract {name}");')
        if part == "dtb":
            info.script.AppendExtra(
                'run_program("/system/bin/dd", "if=/tmp/dtb.img", "of=/dev/dtb", '
                '"bs=1k", "count=256") == "0" || abort("Failed to write DTB");')
            info.script.AppendExtra('delete("/tmp/dtb.img");')
