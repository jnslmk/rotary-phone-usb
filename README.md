# Rotary phone controller

An old rotary phone used three ways:

1. **USB-C audio device.** Handset mic and earpiece appear on the PC as a standard USB sound device. Hook changes arrive over CDC serial.
2. **Home Assistant voice satellite.** ESPHome runs over Wi-Fi. Lifting the handset starts the voice assistant and the reply plays in the earpiece.
3. **Passive 3.5 mm listening and DJ cue.** A cable from a mixer's headphone output drives the earpiece directly. This works with no power and no firmware.

The rotary dial is wired to GPIO inputs now so it can be used later.

## Architecture

```
handset (original 4-wire cord)            base PCB
  earpiece ─ EAR_A/EAR_B ──────────► K1 relay (DPDT) ◄── ES8311 OUTP/OUTN (powered, no plug)
  electret ─ MIC_P/MIC_N ──────────► ES8311 MIC1P/N   ◄── 3.5 mm jack L+R sum (unpowered or plug in)
hook switch ───────────────────────► GPIO10
dial nsi/nsa/nsr + aux key ────────► GPIO11..14
3.5 mm panel jack (T/R/S + tip-switch) ► K1 NC contacts, JACK_DET (GPIO1)
USB-C ── ESD ── PTC ── 5 V ── AP2112K 3.3 V ── ESP32-S3-WROOM-1-N16R8
                                  └── ferrite ── 3V3A (codec analog)
expansion header: 5V, 3V3, GND, I2C, IO38–42 (reserved for a future ringer driver)
```

### Changes from the first handoff

| Then | Now | Why |
| --- | --- | --- |
| INMP441 I2S mic in the handset | Electret capsule (2 wires) into the ES8311 mic PGA | The original coiled cord has 4 wires: 2 for the earpiece and 2 for the mic. An I2S mic needs 5 more wires and a ~3 MHz clock in the same cord as the earpiece. The original carbon capsule also works: swap the fitted 0 Ω R11 (electret bias) for R12 (carbon bias, 5 V through 150 Ω). |
| MAX98357A class-D amp | ES8311 differential headphone output, DC-blocked, 33 Ω in series per leg | It drives a linear signal into a 150–300 Ω earpiece without PWM switching noise in the handset cord. The same chip is also the mic ADC. ESPHome supports it (`audio_dac: es8311`, `use_microphone`), and Espressif uses it in reference designs. |
| ESP32-S3 SuperMini on jumpers | ESP32-S3-WROOM-1-N16R8 on a custom PCB | HA voice with a media player wants 8 MB PSRAM. A custom PCB also carries the relay, jack switching and connectors. |

### 3.5 mm jack: standalone and interlock behaviour

- K1 is a non-latching DPDT signal relay with gold contacts. With the coil unpowered, the **NC contacts connect the earpiece to the jack**. Unpowered therefore means passive listening mode.
- The jack is mixed to mono passively: L and R each go through 220 Ω to the earpiece and return on the sleeve. R25 (0 Ω) is in series and R26 (not fitted) is a shunt. Change them to form a divider if a DJ mixer is too loud.
- The jack sleeve does not connect to board GND. A mixer and a PC on the same phone therefore can't form a ground loop.
- Plug detection uses the jack's tip-switch contact. With no plug, JACK_TN touches the tip, which is held at GND through 10 kΩ, so JACK_TN reads low. With a plug in, the 100 kΩ pull-up takes JACK_TN high.
- When JACK_TN is high, Q2 shorts Q1's gate, so **a plug always forces the relay off in hardware**. Firmware also reads it (JACK_DET, GPIO1), so it can report "DJ mode" to HA.
- Use a panel-mount 3.5 mm stereo jack with a normally-closed tip switch (5-pin type, e.g. Lumberg 1503 09 or a generic "PJ-392"). It connects to J3 (JST-XH 4).

### Pin map (ESP32-S3)

| GPIO | Net | | GPIO | Net |
| --- | --- | --- | --- | --- |
| IO4 | I2S_MCLK | | IO10 | HOOK (active low) |
| IO5 | I2S_BCLK | | IO11 | DIAL_NSI (pulse contact) |
| IO6 | I2S_LRCK | | IO12 | DIAL_NSA (off-normal contact) |
| IO7 | I2S_DOUT → codec DSDIN | | IO13 | DIAL_NSR (spare dial contact) |
| IO15 | I2S_DIN ← codec ASDOUT | | IO14 | AUX_KEY (earth/flash key) |
| IO8 | I2C_SDA (codec 0x18, expansion) | | IO1 | JACK_DET (high = plug in) |
| IO9 | I2C_SCL | | IO2 | RELAY_EN (high = earpiece on codec) |
| IO19/20 | USB D-/D+ | | IO21 | Status LED |
| IO38–42 | Expansion header | | IO43/44 | UART header |

These pins stay free: IO0 (boot button only), IO3, IO45 and IO46 (strapping), and IO35–37 (used by the octal PSRAM).

Every phone input has a 10 k pull-up, a 1 k series resistor and a capacitor to GND: 100 nF on hook and aux, 10 nF on the dial contacts, which pulse at 10 Hz with 60/40 break/make timing.

## Firmware plan

The hardware is the same for every mode.

1. **ESPHome first.** Use `i2s_audio`, `audio_dac: es8311` with `use_microphone: true`, `voice_assistant`, and a speaker `media_player`. Hook is a `binary_sensor` that starts and stops the assistant. The dial becomes a pulse counter on NSI, gated by NSA, and each digit fires an HA event. JACK_DET is a `binary_sensor`. RELAY_EN is a `switch` that turns on only when no plug is present.
2. **USB mode.** Use ESP-IDF with `usb_device_uac` (UAC1 mono 48 kHz) plus CDC for `HOOK 1/0` and dial digits. Wrap it as an ESPHome external component, or flash it as a separate firmware. `CONFIG_UAC_SUPPORT_MACOS` must stay off for Windows hosts.

## PCB

The schematic and the footprints are in [`hardware/pcbcraft/`](hardware/pcbcraft/) as a PCBcraft project. They are generated from [`hardware/gen_schematic.py`](hardware/gen_schematic.py) (parts, nets, LCSC numbers) and [`hardware/gen_board.py`](hardware/gen_board.py) (footprints with pad nets), and those scripts are the source of truth. To change the design, edit the tables, regenerate, and re-import:

```sh
cd hardware
python gen_schematic.py && python gen_board.py
pcbcraft-cli import-kicad --board kicad-src/rotary-phone.kicad_pcb kicad-src/rotary-phone.kicad_sch pcbcraft-new   # destination must not exist
```

### Placement and routing

Placement is the `PLACEMENT` table in `gen_board.py` (board 90 × 65 mm, four M3 holes, ESP32 antenna at the top edge with no copper under it). PCBcraft has no autorouter, so `autoroute.py` routes the board with [Freerouting](https://github.com/freerouting/freerouting) and writes the result to `routes.json`:

```sh
python autoroute.py check    # parts overlap or leave the board
python autoroute.py route    # Specctra DSN -> Freerouting -> routes.json (about 5 minutes)
python autoroute.py routes   # rewrite routes.json from the last session (stitching changes only)
```

Rules: VBUS and +5V 0.5 mm, GND and the 3.3 V rails 0.3 mm, signals 0.25 mm, 0.2 mm clearance, 0.6/0.3 mm vias. Freerouting necks some tracks down to 0.15 mm at the 0.4 mm-pitch codec pins, which JLC can make. Vias stay out of SMD pads (`--router.autorouter.via_in_pad=false`; Freerouting otherwise turns it on by itself because of the exposed-pad vias), because JLC leaves vias untented and solder would wick down them; the only vias in pads are the fixed ground vias in the ESP32 and codec exposed pads (order the board with tented vias, JLC's default, so solder under those pads cannot run through). After routing, `autoroute.py` adds ground stitching vias on free spots about 7 mm apart, so both ground pours stay joined where tracks cut them.

`apply_routes.py` writes the outline, tracks, vias and ground pours (both layers, notched under the antenna) into PCBcraft and runs the design check. PCBcraft cannot save headless sessions, so rehearse on a copy and apply to the open editor (Settings > Local MCP > Enable local connection), then save there:

```sh
python apply_routes.py --project /path/to/copy             # rehearsal
python apply_routes.py --connect PORT --token-file FILE    # open editor
```

`routing-preview.png` shows the routed board.

### JLCPCB assembly

Every part on the board has an LCSC number for JLCPCB assembly, except the two not-fitted resistors (R12, R26).

- `bom.csv` lists every part with its footprint, MPN, LCSC number and JLC class (Basic or Extended).
- `jlcpcb-bom.csv` is the assembly BOM in JLC's upload format.
- The pick-and-place file (CPL) can be generated from the placement; it is not written yet.

The footprints in `hardware/footprints/jlc.pretty` are JLC's own EasyEDA footprints, converted with `easyeda2kicad`. `gen_board.py` fixes three things on import:

- The USB-C pads are turned back into plain rectangles.
- The USB-C plastic locating pegs become unplated holes.
- Button pads 1+2 and 3+4 are merged into one contact each.

These pin numbers follow the datasheets:

- K1 (Omron G6K-2F-Y): coil on 1(+) and 8(−), COM on 3 and 6, NC on 2 and 7, NO on 4 and 5.
- D1 (KT-0805G): pad 1 is the anode.

Status: the schematic and the footprints are done, and the board is placed and routed: all 66 nets connect, PCBcraft's design check reports no violations in a rehearsal, and no via sits in an SMD pad. The routes still have to be applied to the project in the open editor and saved. The 90 × 65 mm outline and the mounting holes are placeholders until the phone model is known; changing them means moving parts and routing again.
