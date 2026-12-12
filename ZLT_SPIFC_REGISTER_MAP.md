# ZLT T30 Plus — SPIFC register map and release gates

Status: hardware unverified, NOT FLASH READY. This document records the upstream
ZX297520V3 driver implementation, not a manufacturer TRM. It is not a verified
ZLT T30 Plus PCB schematic.

Source: https://github.com/WifiChan/7520v3-u-boot/blob/main/failsafe/zx_flash.c
Audited driver blob: 9e074beb84867ca015c692f8d2ff12265c5e6b41

## Register map from source

Base 0x01407000, offsets in bytes:
| Offset | Register | Purpose in source |
|---|---|---|
| 0x00 | SFC_VER_REG | Controller version |
| 0x04 | SFC_START | Start / wait for command |
| 0x08 | SFC_EN | Controller enable |
| 0x0C | SFC_CTRL0 | FIFO and controller settings |
| 0x10 | SFC_CTRL1 | Address/dummy/read/write phases |
| 0x14 | SFC_CTRL2 | Address length and transfer mode |
| 0x18 | SFC_BYTE_NUM | Data length minus one |
| 0x1C | SFC_ADDR | Flash address |
| 0x20 | SFC_INS | Flash command |
| 0x24 | SFC_TIMING | Timing settings |
| 0x28 | SFC_INT_EN | Interrupt enable |
| 0x2C | SFC_INT_RAW | Raw command completion |
| 0x30 | SFC_INT_SW_CLR | Clear pending interrupts |
| 0x34 | SFC_SW | FIFO status |
| 0x38 | SFC_DATA | FIFO data |

Clock select per upstream: 0x01400024 bits 6:4. Pinmux per upstream:
0x0013C028 bits 11:6. The upstream HW CS is GPIO93; GPIO86 is another
board-specific CS option, not enabled in the candidate. The upstream comment
describes GPIO93–98 as CS, CLK, DATA0..3; the actual PCB pads and voltage
are NOT verified. Do not treat this as a wiring instruction.

## GD25Q16C device (Tenda F3)

16 Mbit (2 MiB), 2.7–3.6 V, JEDEC C8 40 15, 256-byte page, 4 KiB sector.
SOP8 pin functions: 1 CS#, 2 SO/IO1, 3 WP#/IO2, 4 GND, 5 SI/IO0,
6 SCLK, 7 HOLD#/IO3, 8 VCC. This is the target chip pinout only, not the
ZLT PCB pinout. Verify supply and logic levels and bus isolation before wiring.
Datasheet: https://www.mouser.com/datasheet/2/870/gd25q16c_v3_2_20210513-1668164.pdf

Read-only candidate: no automatic SPI probe, no NAND fallback/unlock, no QE
writes, no erase/program handlers. Explicit external probe uses two JEDEC reads;
only C8 40 15 accepted. Every backup read validates bounds and repeats ID.
Do not activate the probe until external chip select, isolation, and I/O
voltage are physically verified. H25S16 (Tenda F6) remains unsupported
until its identity and voltage are confirmed.

## Release gates

1. Confirm Stage1/Stage2 RAM boot on exact board; no persistent flash changes.
2. Confirm actual SPI pads and logic voltage, and isolate router's internal flash.
3. Confirm JEDEC twice and two independent 2,097,152-byte backups match.
4. Only after these gates, integrate/enable destructive operations for the
   verified external target; test erased bytes, page program, full readback.
Cloud compile and host tests do not certify these physical gates.

FCC schematic listing (metadata only): https://fccid.io/2A5LO-ZLTT30PLUS
