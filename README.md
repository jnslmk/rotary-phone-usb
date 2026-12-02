# Rotary phone controller

An old rotary phone used three ways:

1. **USB-C audio device.** Handset mic and earpiece appear on the PC as a standard USB sound device. Hook changes arrive over CDC serial.
2. **Home Assistant voice satellite.** ESPHome runs over Wi-Fi. Lifting the handset starts the voice assistant and the reply plays in the earpiece.
3. **Passive 3.5 mm listening and DJ cue.** A cable from a mixer's headphone output drives the earpiece directly. This works with no power and no firmware.

The board also reads the original rotary dial and rings the original bell. See [Rotary dial](#rotary-dial-fetap-791-1) and [Bell](#bell-ringer).

## Architecture

```
handset (original 4-wire cord)            base PCB
  earpiece ─ EAR_A/EAR_B ──────────► K1 relay (DPDT) ◄── ES8311 OUTP/OUTN (powered, no plug)
  electret ─ MIC_P/MIC_N ──────────► ES8311 MIC1P/N   ◄── 3.5 mm jack L+R sum (unpowered or plug in)
hook switch ───────────────────────► GPIO10
dial nsi‖nsr, nsa + spare key ─────► GPIO11, GPIO12, GPIO14
bell (EWk 71, two coils) ◄── DRV8871 H-bridge (GPIO39/40) ◄── 28.3 V TPS61170 boost
3.5 mm panel jack (T/R/S + tip-switch) ► K1 NC contacts, JACK_DET (GPIO1)
USB-C ── ESD ── PTC ── 5 V ─┬─ AP2112K 3.3 V ── ESP32-S3-WROOM-1-N16R8
                            │         └── ferrite ── 3V3A (codec analog)
                            └─ TPS2553 switch, 220 mA limit (EN = GPIO38, FAULT = GPIO41) ── boost
expansion header: 5V, 3V3, GND, I2C, IO42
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
- Use a panel-mount 3.5 mm stereo jack with a normally-closed tip switch (5-pin type, e.g. Lumberg 1503 09 or a generic "PJ-392"). It connects to J4 (JST-XH 4).

### Pin map (ESP32-S3)

| GPIO | Net | | GPIO | Net |
| --- | --- | --- | --- | --- |
| IO4 | I2S_MCLK | | IO10 | HOOK (active low) |
| IO5 | I2S_BCLK | | IO11 | DIAL_NSI (pulse contact) |
| IO6 | I2S_LRCK | | IO12 | DIAL_NSA (off-normal contact) |
| IO7 | I2S_DOUT → codec DSDIN | | IO14 | AUX_KEY (spare input; the FeTAp 791-1 has no earth key) |
| IO15 | I2S_DIN ← codec ASDOUT | | IO1 | JACK_DET (high = plug in) |
| IO8 | I2C_SDA (codec 0x18, expansion) | | IO2 | RELAY_EN (high = earpiece on codec) |
| IO9 | I2C_SCL | | IO21 | Status LED |
| IO19/20 | USB D-/D+ | | IO38 | BELL_EN (high = 5 V switch and boost on) |
| IO43/44 | UART header | | IO39 | BELL_IN1 (DRV8871 IN1) |
| IO42 | Expansion header | | IO40 | BELL_IN2 (DRV8871 IN2) |
| | | | IO41 | BELL_FAULT (low = 5 V switch in current limit) |

These pins stay free: IO0 (boot button only), IO3, IO45 and IO46 (strapping), IO13 (was DIAL_NSR, see below), and IO35–37 (used by the octal PSRAM).

IO38–41 have no internal pull at reset (input only, ESP32-S3 hardware design guidelines, table "IO Pin Default Configuration"), so the board's 100 k pull-downs hold BELL_EN, BELL_IN1 and BELL_IN2 low until firmware drives them. In USB-OTG download boot mode the ROM drives IO38 low and IO40 (MTDO) high; with BELL_EN low the boost has no input, so the bridge has no supply and nothing rings.

Every phone input has a 10 k pull-up, a 1 k series resistor and a capacitor to GND: 100 nF on hook and aux, 10 nF on the dial contacts.

### Rotary dial (FeTAp 791-1)

**Check result.** The three contacts are named correctly, but two assumptions in the old circuit were wrong:

- **nsr is not a separate signal.** nsr (Nummernschalter-Ruhe- or Reduzierkontakt) sits *in parallel with* nsi inside the dial and bridges it during the two idle pulses at the end of each run-down, so the line sees exactly n breaks and a pause of at least 200 ms between digits ([Wikipedia: Nummernschalter](https://de.wikipedia.org/wiki/Nummernschalter); [elektronikbasteln: Funktion Telefon](https://elektronikbasteln.pl7.de/funktion-telefon): "Es gibt manchmal noch einen weiteren Kontakt parallel zum nsi"). The 4-wire dial brings out nsi‖nsr on one wire pair, so a separate NSR input can never see anything. It is removed (R/C network and GPIO13).
- **nsa is the muting contact.** nsa (Arbeits- or Abschaltkontakt) is open at rest, closes as soon as the finger plate moves and stays closed until the run-down ends; in the phone it shorts the speech circuit so the pulses are not heard in the earpiece (same sources). So nsa is both the off-normal and the short-circuit/muting contact; nsr is the idle-pulse contact.
- **Each contact pair is isolated.** The old connector put the dial's two contacts and the spare key on one shared ground pin, so two or three wires would have had to share one crimp. J7 is now a 6-pin JST-XH with a ground pin per contact.
- nsi is closed at rest and opens once per pulse: 100 ms per pulse, break:make 1.6:1 (about 62/38 ms), tolerated 90–110 ms and 1.3:1 to 1.9:1 (Wikipedia, above). The inputs keep their 10 k pull-up, 1 k series resistor and 10 nF: the edges take about 0.1 ms, far below the 38 ms make time. Firmware debounces contact bounce. The pull-up gives the contacts 0.33 mA wetting current; old silver contacts that read unreliably should be cleaned (Volker's restoration notes below), or the pull-up lowered to 2.2 k.

**Wire colours.** The dial's contact block has four wires: nsi and nsr on **yellow and green**, nsa on **white and brown** ([Volker's FeTAp 791-1 restoration](https://elektronikbasteln.pl7.de/restaurierung-eines-waehlscheibentelefons-fe-tap-791-1-baujahr-1985): "Oben die Kontakte des nsi und nsr mit den gelben und grünen Kabel. Unten der nsa mit dem weißen und braunen Kabel."). This is a single photo caption from one 1985 phone, so check it with the ohmmeter test below. Within a pair the polarity does not matter.

| J7 pin | Net | Dial wire | Reads |
| --- | --- | --- | --- |
| 1 | DIAL_NSI_SW → GPIO11 | yellow (nsi‖nsr) | low at rest; high for each pulse break |
| 2 | GND | green (nsi‖nsr) | |
| 3 | DIAL_NSA_SW → GPIO12 | white (nsa) | high at rest; low while the dial is off normal |
| 4 | GND | brown (nsa) | |
| 5 | AUX_SW → GPIO14 | spare (no earth key on this phone) | low when shorted to pin 6 |
| 6 | GND | spare return | |

Before connecting, confirm the pairs with an ohmmeter: yellow–green reads 0 Ω at rest and opens while the dial runs down, white–brown is open at rest and closed while the dial is wound. Unplug the dial from the original PCB first; the original phone circuit must not stay connected.

**Adapter lead.** The dial plugs into the phone's PCB through a 4-tab flat connector ("NS"). Its tab pitch is not documented in any source found, so the board has no flat-tab footprint. Make a short lead: four female flat (Faston-type) receptacles sized to the tabs on the dial's plug, or cut the dial's plug off, crimped into a 6-way JST-XH housing (XHP-6) as in the table. Use SXH-002T-P0.6 contacts for thin wire (AWG 30–26) or SXH-001T-P0.6 (AWG 28–22).

### Bell (ringer)

**What the bell needs.** The FeTAp 791-1 has a polarised two-coil electromagnetic bell of the EWk 71 family. On the line it rings from the exchange's ringing voltage, nominally 60 V at 25 Hz, through a 1 µF capacitor ([elektronikbasteln: Funktion Telefon](https://elektronikbasteln.pl7.de/funktion-telefon); [mikrocontroller.net: Spannung für Klingel in FeTAp 791](https://www.mikrocontroller.net/topic/286164)). Measured coil resistances (both coils in series):

| Source | Bell | DC resistance |
| --- | --- | --- |
| [mikrocontroller.net #286164](https://www.mikrocontroller.net/topic/286164) (Flow, 2013) | FeTAp 612 bell | 1635 Ω, 1.9 mH |
| [Vintage-Tel-ESP32 bell driver](https://github.com/edgarallan/Vintage-Tel-ESP32/blob/main/hardware/bell_driver.md) | Italian SIP two-coil bell | ≈1700 Ω |
| [elektronikbasteln: Funktion Telefon](https://elektronikbasteln.pl7.de/funktion-telefon) | FeTAp 611 circuit diagram | ≈900 Ω DC, ≈3000 Ω at 25 Hz |

How much drive is enough: in the same FeTAp 791 thread, Klaus reports that his EWk 71u bell rings from about 20 Vpp at 10 Hz and estimates 40 Vpp for 25 Hz. AVM's FRITZ!Box rings such phones with 32 V rms at 25 Hz and at most 10 mA (elektronikbasteln). Hobby projects without a line use a boost converter and an H-bridge: Vintage-Tel-ESP32 runs an XL6009 boost at 26–28 V into an L298N bridge (24–26 V on the coils, under 15 mA), and [Bart Slinger's Bluetooth rotary phone](https://www.bartslinger.com/esp8266/bluetooth-rotary-phone) uses an XL6009 at 30 V with an A4988 bridge. Mikrocontroller.net threads [#372539](https://www.mikrocontroller.net/topic/372539) and [#68512](https://www.mikrocontroller.net/topic/68512) agree that a square wave is fine and that reversing the coil polarity is better than switching it on and off.

**Topology.** A square wave of ±V from an H-bridge gives 2V peak to peak, so a 28.3 V rail gives 56.6 Vpp, about 40 % above Klaus's 25 Hz estimate and in the range the hobby projects use. Its 25 Hz fundamental is 36 V peak (25.5 V rms).

```
+5V ─ C29 ─ U5 TPS2553 ─ VBST_IN ─ L1 10 µH ─┬─ D3 B5819W ─┬─ VBELL 28.3 V ─ C34/C35 ─ U7 DRV8871 VM
        EN ◄ BELL_EN (100 k pull-down)       │             ├─ C33 4.7 µF, D4 SMAJ30A clamp     OUT1 ─┬─ D5 ─┬─ J8 pin 1 (bell)
     FAULT ► BELL_FAULT (10 k pull-up)       U6 TPS61170 SW│  R42 220 k / R43 10 k ─► FB      OUT2 ─┴ SMAJ30CA ┴─ J8 pin 2 (bell)
      ILIM ─ R38 120 k                       CTRL = VIN    │  R41 10 k + C32 1 nF ─► COMP    IN1/IN2 ◄ GPIO39/40 (100 k pull-downs)
                                                                                            ILIM ─ R44 330 k
```

- **Off at reset.** BELL_EN is pulled down, so U5 is off and the boost has no input; VBELL is 0 V. IN1 and IN2 are pulled down (100 k on the board plus the DRV8871's internal 100 k), so the bridge outputs are high-Z and the DRV8871 sleeps.
- **Soft start and current limit.** U5 soft-starts and limits the 5 V draw of the whole bell circuit to 223 mA nominal (195–255 mA, TPS2553 datasheet equations 1–3 with R_ILIM = 120 k), with auto-retry and a FAULT output on GPIO41. The TPS61170 ramps its reference in 32 steps and halves its switch current limit for the first 5 ms. The DRV8871 limits the coil current to 64 kV / 330 k ≈ 0.19 A, so a shorted bell lead is chopped by the bridge and the input limit holds.
- **Clamps.** D4 (SMAJ30A, 30 V stand-off, 33.3–36.8 V breakdown) clamps VBELL below the TPS61170's 40 V switch and the DRV8871's 45 V rating. D5 (SMAJ30CA, bidirectional) clamps the coil leads; the coil's turn-off energy returns through the bridge's body diodes into C34/C35.
- **Voltage ratings at VBELL = 28.3 V (28.8 V at the 1.254 V reference maximum):** TPS61170 switch 40 V, output up to 38 V; B5819W 40 V; DRV8871 VM 45 V operating, 50 V absolute; SMAJ30A/30CA 30 V stand-off; C33/C35 50 V X7R 1206, C34 50 V; R42 50 V. On the 5 V side the TPS2553 is rated 6.5 V and the TPS61170 input 18 V.

**Parts (JLCPCB).**

| Ref | Part | LCSC | Class |
| --- | --- | --- | --- |
| U5 | TPS2553DBVR, current-limited switch, SOT-23-6 | C55266 | Extended |
| U6 | TPS61170DRVR, 1.2 MHz boost, 40 V switch, WSON-6 | C15163 | Extended |
| U7 | DRV8871DDAR, H-bridge 6.5–45 V, HSOP-8 | C75864 | Extended |
| L1 | SWPA4030S100MT, 10 µH, 4 × 4 mm | C38117 | Extended |
| D3 | B5819W SL, 40 V 1 A Schottky | C8598 | Basic |
| D4 | SMAJ30A, unidirectional TVS | C113965 | Extended |
| D5 | SMAJ30CA, bidirectional TVS | C85104 | Extended |
| C33, C35 | 4.7 µF 50 V X7R 1206 | C29823 | Basic |
| C34 | 100 nF 50 V 0603 | C14663 | Basic |
| J8 | JST B2B-XH-A, bell | C158012 | Extended |

No basic part in JLC's library covers a 28 V boost or a 30 V H-bridge (the common MT3608 has a 28 V maximum output, the L9110S and DRV8833 bridges stop at about 11 V), so the three ICs are extended parts, each with thousands in stock on 2026-12-02.

**Bell connector.** J8 is a 2-pin JST-XH. Connect the two outer leads of the series-connected coils (the bell's own two wires) to pins 1 and 2; polarity does not matter because the drive alternates. If the bell has a third lead (a centre tap or the W terminal), leave it unconnected. For the bell's thin wires use SXH-002T-P0.6 contacts (AWG 30–26).

**Current budget (USB 2.0, 500 mA).**

| Load | Current from 5 V | Source |
| --- | --- | --- |
| ESP32-S3-WROOM-1, Wi-Fi TX peak | 355 mA | Espressif WROOM-1 datasheet |
| Codec, LDO, LED, pull-ups | ≈15 mA | estimate |
| Relay K1 coil | 21 mA, only off-hook in codec mode (0 while ringing: the handset is on the hook) | Omron G6K datasheet |
| Bell, ringing | ≤17 mA in the coil at 28.3 V (0.49 W) → ≈115–130 mA at 5 V, assuming 85–75 % boost efficiency | coil 1635 Ω |
| **Ringing, worst coincident peak** | **≈500 mA** | |
| Bell circuit, hard ceiling | 255 mA (TPS2553 maximum) | |

The coil figure is a DC upper bound; the coils' inductance lowers the real current at 25 Hz. The worst case (Wi-Fi TX peak during a ring half-cycle) touches 500 mA only for the length of a TX burst; the average is far lower. A fault in the bell circuit cannot take more than 255 mA, so even then the board stays inside the 750 mA polyfuse.

**Firmware.** Ring sequence: set BELL_EN high, wait about 10 ms for VBELL, then alternate IN1=1/IN2=0 and IN1=0/IN2=1 every half period (20 ms at 25 Hz), for example 1 s ringing and 4 s pause; finish with IN1=IN2=0 and BELL_EN low. Never drive IN1 and IN2 high together for long (that brakes the coil). Start at 25 Hz and tune by ear between 10 and 25 Hz: the Vintage-Tel-ESP32 author found 11 Hz best on his bell, and Klaus's EWk 71u rang from 20 Vpp at 10 Hz. A low BELL_FAULT while ringing means the bell circuit is in current limit. Keep RELAY_EN off while ringing.

## Firmware plan

The hardware is the same for every mode.

1. **ESPHome first.** Use `i2s_audio`, `audio_dac: es8311` with `use_microphone: true`, `voice_assistant`, and a speaker `media_player`. Hook is a `binary_sensor` that starts and stops the assistant. The dial becomes a pulse counter on NSI, gated by NSA, and each digit fires an HA event. The bell is a `switch` (or a script) that runs the ring sequence in [Bell](#bell-ringer) on GPIO38–40, for example from an HA automation on an incoming call or a doorbell. JACK_DET is a `binary_sensor`. RELAY_EN is a `switch` that turns on only when no plug is present.
2. **USB mode.** Use ESP-IDF with `usb_device_uac` (UAC1 mono 48 kHz) plus CDC for `HOOK 1/0` and dial digits. Wrap it as an ESPHome external component, or flash it as a separate firmware. `CONFIG_UAC_SUPPORT_MACOS` must stay off for Windows hosts.

## PCB

The schematic and the footprints are in [`hardware/pcbcraft/`](hardware/pcbcraft/) as a PCBcraft project. They are generated from [`hardware/gen_schematic.py`](hardware/gen_schematic.py) (parts, nets, LCSC numbers) and [`hardware/gen_board.py`](hardware/gen_board.py) (footprints with pad nets), and those scripts are the source of truth. To change the design, edit the tables, regenerate, and re-import:

```sh
cd hardware
python gen_schematic.py && python gen_board.py
pcbcraft-cli import-kicad --board kicad-src/rotary-phone.kicad_pcb kicad-src/rotary-phone.kicad_sch pcbcraft-new   # destination must not exist
```

### Placement and routing

Placement is the `PLACEMENT` table in `gen_board.py` (board 90 × 65 mm, four M3 holes, three fiducials). The ESP32-S3 module sits flush with the top edge, and `ANTENNA_KEEPOUT` (x 63.5–84.5, y 0–7 mm: the module's 6.5 mm antenna area across its full width plus 1 mm each side) has no copper, via or pour on either layer. PCBcraft has no autorouter, so `autoroute.py` routes the board with [Freerouting](https://github.com/freerouting/freerouting) and writes the result to `routes.json`:

```sh
python autoroute.py check    # parts overlap or leave the board
python autoroute.py route    # Specctra DSN -> Freerouting -> routes.json (10 to 40 minutes; re-run if it ends with unrouted connections)
python autoroute.py routes   # rewrite routes.json from the last session (cleaning or stitching changes only)
```

Rules: VBUS and +5V 0.5 mm, the bell boost's input and switch node 0.4 mm (the most the 0.65 mm-pitch TPS61170 pins allow), GND, the 3.3 V rails, VBELL and the bell lines 0.3 mm, signals 0.25 mm, 0.2 mm clearance, 0.6/0.3 mm vias. Freerouting necks some tracks down to 0.15 mm at the 0.4 mm-pitch codec pins, which JLC can make. Vias stay out of SMD pads (`--router.autorouter.via_in_pad=false`; Freerouting otherwise turns it on by itself because of the exposed-pad vias), because JLC leaves vias untented and solder would wick down them; the only vias in pads are the fixed ground vias in the ESP32 and codec exposed pads (order the board with tented vias, JLC's default, so solder under those pads cannot run through).

Bottom layer: B.Cu is meant to be a near-solid ground plane (Espressif's two-layer guidance), so the DSN carries an `autoroute_settings` scope that makes Freerouting prefer F.Cu: trace cost 20 per mm on B.Cu against 1 on F.Cu (`LAYER_COSTS`) and via cost 100 (`VIA_COST`). Freerouting honours it: B.Cu holds 4.9 % of the track length (159 of 3243 mm), with one run over 10 mm (EN, the static reset line, 18.9 mm along the module's left edge). B.Cu keepouts (`BCU_KEEPOUTS`) keep tracks off the module body, the LDO area, the codec's supply filter and the codec analog side (U4 and the rows below it up to y = 27 mm); the exposed-pad ground vias sit inside two of them on purpose, which is why Freerouting reports 26 unfixable violations instead of 13 (13 vias against their own exposed pad, 13 against these keepouts). A fifth keepout (`bell_boost`) keeps the plane whole under the bell boost converter; two of the fixed bell ground vias (`BELL_GND_VIAS`) touch it, which brings the count to 28. The fiducials get F.Cu keepouts, so no track enters their mask openings. The boost's high di/dt paths are fixed wires in the DSN (`FIXED_WIRES`: L1 → U6 SW → D3, D3 → C33, C33 ground → U6 ground, C30 → L1); left to itself, Freerouting ran the switch node 16 mm round the block through two vias. Known trade-off: the USB pair still hops to B.Cu for about 25 mm in several places, and since the bell driver went in it is 111/103 mm long (D-/D+), which does not matter at full speed. Forcing it to F.Cu (`USB_LAYER = "F.Cu"`, a `use_layer` class) or a second keepout over the codec rows left one connection unrouted in every try, and raising the B.Cu cost above 20 made Freerouting detour the analog mic nets (66 mm for a 4 mm connection) or leave connections open. The codec keepout also stops at y = 27 mm for the same reason: with it down to y = 33 mm the mic nets inside it had no way out.

After routing, `autoroute.py` cleans every track (no segment under 0.1 mm, because PCBcraft's zone fill fails on shorter ones; collinear segments are merged, stubs a few micrometres long are welded, which can move a track end by up to 0.1 mm but keeps it on its pad or via, and each fix keeps the clearance Freerouting left), then adds ground stitching vias on free spots: a 5 mm grid within 3 mm of the module, near the USB path (J1, U1, R35/R36, the USB tracks), within 6 mm of the codec and within 2 mm of the bell driver's switching parts (U5, U6, L1, D3, C33, U7), a 9 mm grid elsewhere, and an edge row 1 to 1.5 mm in. The edge row is complete only along the top edge (about 5 mm apart); on the other edges Freerouting ran tracks along the outline, so it has gaps of up to 45 mm. Vias keep 0.8 mm from other copper and stay off part bodies, the antenna area, mounting holes, fiducials (2 mm) and test points, Both ground pours stay joined: the bottom pour is one piece of 5293 mm² with no islands. Freerouting rounds coordinates, which can leave a via a few micrometres inside the 0.2 mm clearance; `nudge_vias` moves such a via (and the track ends on it) out by that amount.

`apply_routes.py` writes the outline, tracks, vias and ground pours (both layers, notched under the antenna) into PCBcraft and runs the design check. PCBcraft cannot save headless sessions, so rehearse on a copy and apply to the open editor (Settings > Local MCP > Enable local connection), then save there:

```sh
python apply_routes.py --project /path/to/copy             # rehearsal
python apply_routes.py --connect PORT --token-file FILE    # open editor
```

`routing-preview.png` shows the routed board.

### 3D view

`python gen_3d.py` writes `board-3d.html`, an orbitable three.js model of the routed board. Open it in a browser. It draws copper, pads, vias and silkscreen from the generators and `routes.json`. Each part is a simplified body sized from its footprint courtyard, with a nominal datasheet height; these are not vendor 3D models. PCBcraft's own 3D render does not show part models yet ([pcbcraft#86](https://github.com/tangency-labs/pcbcraft/issues/86)).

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
- D3 (B5819W), D4 (SMAJ30A): pad 1 is the cathode (VBELL). D5 (SMAJ30CA) is bidirectional.
- U5 (TPS2553 SOT-23-6): 1 IN, 2 GND, 3 EN, 4 FAULT, 5 ILIM, 6 OUT. U6 (TPS61170 WSON-6): 1 FB, 2 COMP, 3 GND, 4 SW, 5 CTRL, 6 VIN, 7 pad. U7 (DRV8871 HSOP-8): 1 GND, 2 IN2, 3 IN1, 4 ILIM, 5 VM, 6 OUT1, 7 PGND, 8 OUT2, 9 pad.
- J7 (dial) uses JLC's B6B-XH-A footprint with the correct 2.5 mm pitch; the previous 5-pin footprint had 2.54 mm pitch, which a 2.5 mm JST-XH header does not fit.

Status: the schematic and the footprints are done, and the board, with the bell driver, is placed and routed in `hardware/pcbcraft/`: Freerouting reports 0 incomplete connections for all 77 nets, PCBcraft's design check reports no violations after reloading the saved project, no via sits in an SMD pad, B.Cu is a near-solid ground plane (4.9 % of the track length), and the ESP32 antenna sits flush with the top edge in a copper-free area. About 25 mm of the USB pair still runs on B.Cu (the router could not close the board with it pinned to the top), which is acceptable at USB full speed. The 90 × 65 mm outline and the mounting holes are placeholders until the phone model is known; changing them means moving parts and routing again.
