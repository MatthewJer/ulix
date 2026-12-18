# Licence check: sound on the Raspberry Pi 4B (issue #71, checked 2026-12-03)

Nothing was imported or adapted. `arm64/lit/sound.nw` (`audio.c`, `pwmaudio.c`, `play.c`) is new code written from register facts.

| source looked at | licence | use |
|---|---|---|
| FreeBSD `sys/arm/broadcom/bcm2835/bcm2835_audio.c` | BSD-2-Clause, (c) 2015 Oleksandr Tymoshenko | not used: audio through VCHIQ (GPU firmware), excluded by #71 |
| NetBSD `sys/arch/arm/broadcom/bcm2835_vcaudio.c` | BSD-2-Clause | not used: VCHIQ as well |
| FreeBSD `bcm2835_pwm.c` (BSD-2-Clause, (c) 2017 Poul-Henning Kamp), NetBSD `bcm2835_pwm.c` (BSD-2-Clause, The NetBSD Foundation) | BSD-2-Clause | PWM drivers without audio; looked at for register names and the DMA thresholds (NetBSD: 7), no code copied |
| Circle (`rsta2/circle`) | GPL-3.0 (GitHub licence field) | not read, not used |
| Linux device tree `bcm2711.dtsi` (copy in `freebsd-src`) | GPL-2.0 OR MIT | fact only: DMA channel n has interrupt SPI 80+n |
| BCM2711 ARM Peripherals datasheet (Raspberry Pi) | documentation | PWM1 address and registers, GPIO 40/41 ALT0, DREQ 1 and `PACTL_CS`, DMA |

Facts that are not in the datasheet and come from general knowledge of the BCM2835 family: the clock manager registers of the PWM clock
(`0x7e1010a0`, password `0x5a`), PLLD = 750 MHz on the BCM2711, the DMA bus alias `0xC0000000`. The board has to confirm them.

## Addendum 2026-12-18: HDMI audio (issue #74)

Nothing imported. FreeBSD (`bcm2835_audio.c` patches D43399) and NetBSD (`vcaudio`) reach HDMI audio only through VCHIQ. Linux `vc4_hdmi.c` (GPL-2.0-only) was read for register offsets and addresses only (recorded in ARM64-PORT.md section 78); no code taken. Circle (GPL-3.0) not read. Result: no licensed model, no driver written.
