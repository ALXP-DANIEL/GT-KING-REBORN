#!/usr/bin/env bash
# Compile both GT-King device trees against the synced LineageOS 5.15 inputs.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PLATFORM="${TOP:?Set TOP to the LineageOS checkout}/kernel/platform/kernel-5.15"
DRIVERS="$PLATFORM/vendor/amlogic/common_drivers"
KERNEL="$PLATFORM/vendor/amlogic/kernel"
OUT="$(mktemp -d)"
trap 'rm -r "$OUT"' EXIT
for rev in a b; do
  src="$ROOT/kernel/beelink/galilei_b922-build/dts/g12b_s922x_galilei_b922_$rev.dts"
  "${CPP:-cpp}" -E -nostdinc -undef -D__DTS__ -x assembler-with-cpp \
    -I "$DRIVERS/arch/arm64/boot/dts/amlogic" -I "$DRIVERS/include" -I "$KERNEL/include" \
    "$src" > "$OUT/$rev.pre"
  "${DTC:-dtc}" -@ -I dts -O dtb -o "$OUT/$rev.dtb" "$OUT/$rev.pre"
  read_prop() { "${FDTGET:-fdtget}" -t x "$OUT/$rev.dtb" "$1" "$2"; }
  check_prop() {
    local actual
    actual=$(read_prop "$1" "$2")
    if [ "$actual" != "$3" ]; then
      echo "$rev: $1 $2 is $actual, expected $3 (hex)" >&2
      exit 1
    fi
  }
  symbol_path() { "${FDTGET:-fdtget}" "$OUT/$rev.dtb" /__symbols__ "$1"; }
  gpio=$(read_prop "$(symbol_path gpio)" phandle)
  # GPIO indices and polarity match both P0 reference DTBs.
  check_prop /wifi interrupt-gpios "$gpio 49 0"
  check_prop /wifi power_on-gpios "$gpio 48 0"
  check_prop /bt-dev reset-gpios "$gpio 53 0"
  check_prop /bt-dev hostwake-gpios "$gpio 55 0"
  check_prop "$(symbol_path sd_emmc_a)" bus-width 4
  check_prop "$(symbol_path aml_tdmb)" i2s2hdmi 1
  check_prop /auge_sound/aml-audio-card,dai-link@1/codec sound-dai "$(read_prop "$(symbol_path amlogic_codec)" phandle)"
  check_prop rtc0 reg 51
  check_string() {
    local actual
    actual=$("${FDTGET:-fdtget}" -t s "$OUT/$rev.dtb" "$1" "$2")
    if [ "$actual" != "$3" ]; then
      echo "$rev: $1 $2 is $actual, expected $3" >&2
      exit 1
    fi
  }
  # Check the topology used by the B922 background cpusets and cooling maps.
  phandle() { read_prop "$(symbol_path "$1")" phandle; }
  for cpu in 0 1 2 3 4 5; do
    if [ "$cpu" -lt 2 ]; then
      cluster=0 core=$cpu model=a53
    else
      cluster=1 core=$((cpu - 2)) model=a73
    fi
    check_string "$(symbol_path CPU$cpu)" compatible "arm,cortex-$model arm,armv8"
    check_prop "/cpus/cpu-map/cluster$cluster/core$core" cpu "$(phandle CPU$cpu)"
  done
  check_string /thermal-zones status okay
  maps=/thermal-zones/soc_thermal/cooling-maps
  for pair in cpufreq_cooling_map0:CPU0 cpufreq_cooling_map1:CPU2 gpufreq_cooling_map:gpufreq_cool0; do
    check_prop "$maps/${pair%:*}" trip "$(phandle pcontrol)"
    check_prop "$maps/${pair%:*}" cooling-device "$(phandle "${pair#*:}") 0 ffffffff"
  done
  for trip in pcritical dcritical; do
    check_string "$(symbol_path "$trip")" type critical
  done
  for node in amhdmitx drm_vpu aocec; do
    check_string "$(symbol_path "$node")" status okay
  done
  check_prop "$(symbol_path hdmitx_to_drm)" remote-endpoint "$(phandle drm_to_hdmitx)"
  check_prop "$(symbol_path drm_to_hdmitx)" remote-endpoint "$(phandle hdmitx_to_drm)"
  check_prop /aocec pinctrl-0 "$(phandle eecec_a)"
  check_prop /aocec pinctrl-1 "$(phandle eecec_b)"
  check_prop /aocec pinctrl-2 "$(phandle eecec_b)"
  check_string /codec_mm status okay
  check_prop /codec_mm memory-region "$(phandle codec_mm_cma) $(phandle codec_mm_reserved)"
  check_prop "$(symbol_path codec_mm_cma)" size "0 13400000"
  # Stock B922 ports and the controller names used by G12 Android and recovery.
  for node in dwc3 dwc2_a usb2_phy_v2 usb3_phy_v2 sd_emmc_b sd_emmc_c; do
    check_string "$(symbol_path "$node")" status okay
  done
  check_string /dwc3@ff500000 dr_mode host
  check_prop /dwc2_a@ff400000 controller-type 3
  check_prop "$(symbol_path usb2_phy_v2)" portnum 2
  usb3=$(symbol_path usb3_phy_v2)
  check_prop "$usb3" portnum 1
  check_prop "$usb3" otg 1
  check_string "$usb3" gpio-vbus-power GPIOH_6
  check_prop "$usb3" gpios "$gpio 17 0"
  check_prop /emmc@ffe07000 bus-width 8
  check_prop /emmc@ffe07000 max-frequency bebc200
  check_string /optee compatible linaro,optee-tz
  check_string /optee method smc
  # U-Boot follows part-N phandles, which differ from DTS child order.
  names=(logo recovery misc dtbo cri_data param boot rsv metadata vbmeta tee frp bl33 super cache data)
  sizes=(8 24 8 8 8 16 16 16 16 2 32 2 2 3076 1120)
  check_prop /partitions parts "$(printf '%x' "${#names[@]}")"
  for i in "${!names[@]}"; do
    node=/partitions/${names[i]}
    check_string "$node" pname "${names[i]}"
    check_prop /partitions "part-$i" "$(read_prop "$node" phandle)"
    if [ "${names[i]}" = data ]; then
      check_prop "$node" size "ffffffff ffffffff"
    else
      check_prop "$node" size "0 $(printf '%x' "$((sizes[i] * 1048576))")"
    fi
  done
  mdio=/mdio-multiplexer@ff64c000/mdio@0
  if [ "$("${FDTGET:-fdtget}" -l "$OUT/$rev.dtb" "$mdio")" != ethernet-phy@0 ]; then
    echo "$rev: unexpected external MDIO children" >&2
    exit 1
  fi
  check_prop "$mdio/ethernet-phy@0" reset-gpios "$gpio 10 7"
  check_prop /ethernet@ff3f0000 phy-handle "$(read_prop /mdio-multiplexer@ff64c000/mdio@0/ethernet-phy@0 phandle)"
  if [ "$rev" = a ]; then
    check_prop /ethernet@ff3f0000 mc_val 1621
    check_prop /ethernet@ff3f0000 rx_delay 0
  else
    check_prop /ethernet@ff3f0000 mc_val 1629
    check_prop /ethernet@ff3f0000 rx_delay 1
  fi
done
python3 "$ROOT/scripts/make-b922-multidtb.py" "$OUT/combined.img" "$OUT/a.dtb" "$OUT/b.dtb"
python3 "$ROOT/scripts/make-b922-multidtb.py" --check "$OUT/combined.img"
