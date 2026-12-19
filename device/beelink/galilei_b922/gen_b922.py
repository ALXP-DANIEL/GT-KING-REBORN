"""Generate a B922 target in a fresh copy of LineageOS G12B U-Boot."""
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys

BASE = "g12b_w400_v1"
TARGET = "g12b_galilei_b922_v1"
# Reviewed LineageOS snapshot 4c5ffddfa30cc04b4f87441462b07c497b384e7a.
INPUTS = {
    "Kconfig": "c150bb105ea52a4aed3ee2074a414065fae0f0d8d6c050708130bb4fd5a71b1f",
    f"configs/{BASE}.h": "92f044de62e4ab3933984a23b298570306733288906807eb02c027e071ea6ad2",
    f"defconfigs/{BASE}_defconfig": "052e93c4919dcf5f63422bc8e83fad26f9d5d00e086cb4dcd302c95cf69d8bc4",
    f"{BASE}/Kconfig": "aa4f3064ab65c5e8644286da53402557126df03c197ce665ab654be3e1d7b23f",
    f"{BASE}/{BASE}.c": "fcbae8d05b85a9493178f6abde6ef3a749145cc078a187d09b407b4d09e5b931",
}


def once(data, old, new):
    if data.count(old) != 1:
        raise ValueError(f"expected one occurrence of {old!r}")
    return data.replace(old, new)


def guarded(path, original, replacement):
    data = path.read_bytes().decode("latin1")
    block = f"#ifdef CONFIG_{TARGET.upper()}\n{replacement}\n#else\n{original}\n#endif"
    path.write_bytes(once(data, original, block).encode("latin1"))


def generate(src, dst):
    if src == dst or src in dst.parents:
        raise ValueError("output must be outside U-Boot source")
    for name, digest in INPUTS.items():
        if hashlib.sha256((src / "board/amlogic" / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"review changed U-Boot input {name}")
    shutil.copytree(src, dst, symlinks=True, ignore=lambda top, names:
                    [".git", "build"] if Path(top) == src else [])
    # Keep GCC diagnostics enabled and patch only the disposable B922 copy.
    subprocess.run(["git", "apply", str(Path(__file__).resolve().with_name("b922-gcc.patch"))],
                   cwd=dst, check=True)
    board = dst / "board/amlogic"
    target = board / TARGET
    target.mkdir()
    for name in ("Makefile", "eth_setup.c", "zircon.c"):
        shutil.copyfile(board / BASE / name, target / name)
    for name in (f"{BASE}/Kconfig", f"defconfigs/{BASE}_defconfig"):
        data = (board / name).read_text()
        if name.endswith("_defconfig"):
            # Keep the raw image within the first-stage 0x140000-byte read.
            # The timing profiler calls symbol_lookup() from KALLSYMS.
            data = (data.rstrip() + "\n# CONFIG_KALLSYMS is not set\n"
                    "# CONFIG_AMLOGIC_TIME_PROFILE is not set\n")
        (board / name.replace(BASE, TARGET)).write_text(
            data.replace(BASE, TARGET).replace(BASE.upper(), TARGET.upper()))
    kconfig = board / "Kconfig"
    data = kconfig.read_text()
    for block in ('config G12B_W400_V1\n\tbool "Support amlogic g12b w400 v1 board"\n\tdefault n\n',
                  'if G12B_W400_V1\nsource "board/amlogic/g12b_w400_v1/Kconfig"\nendif\n'):
        extra = block.replace(BASE.upper(), TARGET.upper()).replace(BASE, TARGET)
        data = once(data, block, block + "\n" + extra.replace("g12b w400 v1", "GT-King B922"))
    kconfig.write_text(data)

    header = (board / f"configs/{BASE}.h").read_bytes().decode("latin1")
    header = header.replace(BASE.upper(), TARGET.upper())
    for old, new in (
        ('#define CONFIG_CMD_PLLTEST 1\n', ''),
        ('#define CONFIG_SYS_LONGHELP 1\n', ''),
        ('"AML_TV"', '"GT-King"'),
        (' vout2=${outputmode2},enable', ''),
        ('#define CONFIG_AML_LCD    1\n#define CONFIG_AML_LCD_TABLET 1\n#define CONFIG_AML_LCD_EXTERN 1\n', ''),
        ('#define CONFIG_AML_DOLBY 1\n', ''),
        ('dovi process;osd dual_logo;dovi set;dovi pkg;',
         'osd open;osd clear;imgread pic logo bootup $loadaddr;bmp display $bootup_offset;'
         'bmp scale;vout output ${outputmode};'),
        ('#undef CONFIG_ETHERNET_NONE\n#define ETHERNET_INTERNAL_PHY',
         '#define CONFIG_ETHERNET_NONE\n#undef ETHERNET_INTERNAL_PHY'),
    ):
        header = once(header, old, new)
    (board / f"configs/{TARGET}.h").write_bytes(header.encode("latin1"))

    data = (board / BASE / f"{BASE}.c").read_bytes().decode("latin1")
    data = once(data, "//enable Lcd VCC\nenableLcdVcc();\n", "")
    # defenv_reserv runs during upgrades and can be followed by saveenv.
    data = once(data, '\t\t"aml_dt",', '\t\t"preboot",\n\t\t"bootcmd",\n\t\t"aml_dt",')
    start = "int board_late_init(void)\n{\n\tTE(__func__);"
    data = once(data, start, start + '\n\tputs("B922 BL33\\n");')
    (target / f"{TARGET}.c").write_bytes(data.encode("latin1"))

    # The stock stage shares the persistent environment with BL33.
    guarded(dst / "common/main.c", '\tp = getenv("preboot");', '\tp = CONFIG_PREBOOT;')
    guarded(dst / "common/autoboot.c", '\t\ts = getenv("bootcmd");', '\t\ts = CONFIG_BOOTCOMMAND;')
    # install-b922.py places the same hook definition under device/build.
    device = Path(__file__).resolve().parent
    hook_path = device / "build/hook.py"
    if not hook_path.is_file():
        hook_path = device.parents[2] / "scripts/hook.py"
    hook = runpy.run_path(str(hook_path))["HOOK"]
    export = '\tret = env_export(env_new);'
    # The stock patch pads preboot with spaces. Accept the unpadded UART
    # form as well, but never save a partial hook or an extra command.
    guard = (
        '\t{\n'
        f'\t\tstatic const char hook[] = {json.dumps(hook)};\n'
        '\t\tconst char *value = getenv("preboot");\n'
        '\t\tif (!value || strncmp(value, hook, sizeof(hook) - 1))\n'
        '\t\t\tvalue = NULL;\n'
        '\t\telse\n'
        '\t\t\tvalue += sizeof(hook) - 1;\n'
        "\t\twhile (value && *value == ' ')\n"
        '\t\t\t++value;\n'
        '\t\tif (!value || *value) {\n'
        '\t\t\tputs("B922: refusing to save invalid BL33 hook\\n");\n'
        '\t\t\tret = 1;\n'
        '\t\t\tgoto fini;\n'
        '\t\t}\n'
        '\t}\n'
    )
    guarded(dst / "common/env_mmc.c", export, guard + export)


def verify(build):
    elf = (build / "u-boot").read_bytes()
    if (len(elf) < 64 or elf[:6] != b"\x7fELF\x02\x01"
            or int.from_bytes(elf[18:20], "little") != 183
            or int.from_bytes(elf[24:32], "little") != 0x01000000):
        raise ValueError("expected AArch64 ELF with entry at 0x01000000")
    raw = (build / "u-boot.bin").read_bytes()
    if len(raw) > 0x140000:
        raise ValueError(f"BL33 is {len(raw)} bytes, exceeding the 0x140000-byte read "
                         f"by {len(raw) - 0x140000} bytes")
    if raw.startswith(b"\x7fELF"):
        raise ValueError("expected raw BL33 within the stock read limit")
    for marker in (b"U-Boot ", b"B922 BL33", b"g12b_w400_a", b"g12b_w400_b"):
        if marker not in raw:
            raise ValueError(f"missing BL33 marker {marker!r}")


if __name__ == "__main__":
    if sys.argv[1] == "--verify":
        verify(Path(sys.argv[2]))
    else:
        generate(*(Path(p).resolve() for p in sys.argv[1:]))
