#!/bin/sh
# Tries the memory part of dt.c on the host with trees laid out like those of the Raspberry Pi firmware.
# usage: sh tools/dt_host_test.sh    (needs noweb and dtc)
set -e
cd "$(dirname "$0")/.."
W=$(mktemp -d); trap 'rm -rf $W' EXIT
mkdir $W/inc
cat > $W/inc/ulix.h <<'EOF'
typedef unsigned char u8; typedef unsigned int u32; typedef unsigned long u64;
extern unsigned char blob[];
#define KVA(pa) (blob)
EOF
notangle -Rdt.c lit/hardware.nw > $W/dt.c; notangle -Rplat.h lit/boot.nw > $W/inc/plat.h
cat > $W/main.c <<'EOF'
#include <stdio.h>
#include "plat.h"
u64 boot_dtb;
unsigned char blob[1 << 20];
int main (int argc, char **argv) {
  FILE *f = fopen (argv[1], "rb");
  if (!f || !fread (blob, 1, sizeof blob, f)) return 1;
  dt_init (0);
  for (int i = 0; i < plat.nbanks; i++) printf ("%lx+%lx ", plat.bank[i].base, plat.bank[i].size);
  printf ("total=%lu peripherals_are_ram=%d", plat.ram_size >> 20, plat_is_ram (0xfc000000UL, 1UL << 21));
  if (argc > 2) printf (" sdhci=%lx sdio=%lx", plat.sdhci, plat.sdio);          // the two SD controllers of the Pi 4B (second argument)
  printf ("\n");
  return 0;
}
EOF
cc -Wno-unused-function -I$W/inc -o $W/dt $W/main.c $W/dt.c
fail=0
check () {     # name, memory nodes, expected output
  printf '/dts-v1/;\n/ { #address-cells = <2>; #size-cells = <1>;\n%s\n};\n' "$2" | dtc -q -I dts -O dtb -o $W/t.dtb -
  got=$($W/dt $W/t.dtb $4)
  if [ "$got" = "$3" ]; then echo "  ok:   $1: $got"; else echo "  FAIL: $1: got $got, expected $3"; fail=1; fi
}
node () { echo "memory@$1 { device_type = \"memory\"; reg = <$2>; };"; }
check "1 GByte" "$(node 0 '0 0 0x3b400000')" "0+3b400000 total=948 peripherals_are_ram=0"
check "2 GByte" "$(node 0 '0 0 0x3b400000  0 0x40000000 0x40000000')" "0+3b400000 40000000+40000000 total=1972 peripherals_are_ram=0"
check "4 GByte" "$(node 0 '0 0 0x3b400000  0 0x40000000 0xbc000000')" "0+3b400000 40000000+bc000000 total=3956 peripherals_are_ram=0"
check "8 GByte" "$(node 0 '0 0 0x3b400000  0 0x40000000 0xbc000000  1 0 0x80000000  1 0x80000000 0x80000000')" \
  "0+3b400000 40000000+bc000000 100000000+80000000 180000000+80000000 total=8052 peripherals_are_ram=0"
check "two nodes, out of order, unaligned" "$(node 40000000 '0 0x40100000 0x10000000') $(node 0 '0 0 0x3c000000')" \
  "0+3c000000 40200000+fe00000 total=1214 peripherals_are_ram=0"
# the two SD controllers: EMMC2 is the card slot (plat.sdhci), the older Arasan one holds the Wi-Fi chip (plat.sdio); as in the firmware's tree both are below "soc"
soc='soc { #address-cells = <1>; #size-cells = <1>; ranges = <0x7e000000 0x00 0xfe000000 0x1800000>;
  mmc@7e300000 { compatible = "brcm,bcm2835-mmc", "brcm,bcm2835-sdhci"; reg = <0x7e300000 0x100>; interrupts = <0 126 4>; };
  mmc@7e340000 { compatible = "brcm,bcm2711-emmc2"; reg = <0x7e340000 0x100>; interrupts = <0 126 4>; }; };'
check "SD controllers" "$(node 0 '0 0 0x3b400000') $soc" "0+3b400000 total=948 peripherals_are_ram=0 sdhci=fe340000 sdio=fe300000" sdio
exit $fail
