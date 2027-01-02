# Rotary phone controller

An old rotary phone used three ways:

1. **USB-C audio device.** Handset mic and earpiece appear on the PC as a standard USB sound device. Hook changes arrive over CDC serial.
2. **Home Assistant voice satellite.** ESPHome runs over Wi-Fi. Lifting the handset starts the voice assistant and the reply plays in the earpiece.
3. **Passive 3.5 mm listening and DJ cue.** A cable from a mixer's headphone output drives the earpiece directly. This works with no power and no firmware.

The board also reads the original rotary dial and rings the original bell. See [Rotary dial](#rotary-dial-fetap-791-1) and [Bell](#bell-ringer).

## FeTAp 791-1 fit trial

Use the [printable fit models](hardware/fit-models/README.md) and [PCB pre-order checklist](docs/pcb-preorder-checklist.md) to sign off the donor phone and fabrication files.

See [FeTAp prototype sourcing and antenna choice](docs/fetap-prototype-sourcing.md) for the compact-board quotes, hidden antenna fit and battery planning.

The [routed board](hardware/kicad-src/rotary-phone.kicad_pcb) and [PCBcraft project](hardware/pcbcraft) use the accepted trial 5 profile, slot, drills and eight GU lands. The [unrouted fit coupon](hardware/kicad-src/rotary-phone-fetap-fit.kicad_pcb) retains its original USB socket and component layout for comparison.

Print the [A4 template](hardware/fetap-fit.svg) and verify both 50 mm lines. With the bells on the right, align the eight switch pins. Check the two large holes, centre hole, 20 × 5.5 mm slot and bell clearance against the original. Check the switch body, cradle travel and USB plug access in the case before routing.

Trial 5 moves both switch rows 0.20 mm right and 0.35 mm up based on photos of the original board over trial 4. The large holes remain 21 mm below the top of the GU shelf and the centre hole remains 35.25 mm below that edge. The paper buckled at the rear pins, so the spare 1:1 strip adds 6 mm of support beyond the dashed board edge. Pre-punch the eight 1.4 mm pin holes before trimming the strip. The extra margin is for paper only. Verify the hole heights and 43.2 mm horizontal spacing directly against the original board before routing.

The photo shows about 18.5 pixels per 5 mm square at paper height. The raised PCB appears larger. The trial assumes a 5 mm pitch for adjacent contacts spaced about 18.9 pixels apart, giving 3.78 pixels/mm at board height. A 1% scale error shifts a feature 1 mm over 100 mm. The assumed 1.4 mm pin drills, 3.8 mm mounting holes and 2.2 mm centre hole need physical measurement. GU1 has eight isolated plated pads. Identify the dry contact pair by continuity in both cradle positions before connecting it to J6.

Edit [fetap_fit.py](hardware/fetap_fit.py) in millimetres from the upper left of the bounding box. From `hardware/`, run `python3 gen_board.py --fetap-fit`, `python3 fetap_fit.py` and `python3 -m unittest test_fetap_fit`. Do not reuse the rectangular board's routes or fabrication files.

## Architecture

```
handset (original 4-wire cord)            base PCB
  earpiece ─ EAR_A/B ─ ESD (D12/13) ─ FB2/3 ──► K1 relay (DPDT, GPIO17) ◄── ES8311 OUTP/OUTN (powered, no plug)
  electret ─ MIC_P/N ─ FB7/8 ─────────────────► ES8311 MIC1P/N          ◄── 3.5 mm jack L+R sum (unpowered or plug in)
hook switch ── ESD (U8) ──────────────────────► GPIO10
dial nsi‖nsr, nsa + spare key (U8/9)──────────► GPIO11, GPIO12, GPIO14
bell (EWk 71, two coils) ◄── DRV8871 H-bridge (GPIO39/40) ◄── 28.3 V TPS61170 boost (3× C29823)
3.5 mm panel jack (T/R/S + tip-switch) ─ ESD (D9-11) ─ FB4-6 ► K1 NC contacts, JACK_DET (GPIO16)
USB-C harness ── J1 (VBUS) ── 1 A PTC ── TVS (D14 SMF5.0A) ── 5 V ─┬─ AP2112K 3.3 V ── ESP32-S3-WROOM-1-N16R8
                                                           │         └── ferrite ── 3V3A (codec analog)
                                                           └─ TPS2553 switch, ~388 mA nom limit (EN = GPIO38, FAULT = GPIO41) ── boost
expansion header: 5V, 3V3, GND, I2C (ESD U10), IO42 (ESD D8/R53)
```

### Changes from the first handoff

| Then | Now | Why |
| --- | --- | --- |
| INMP441 I2S mic in the handset | Electret capsule (2 wires) into the ES8311 mic PGA | The original coiled cord has 4 wires: 2 for the earpiece and 2 for the mic. An I2S mic needs 5 more wires and a ~3 MHz clock in the same cord as the earpiece. The original carbon capsule also works: swap the fitted 0 Ω R11 (electret bias) for R12 (carbon bias, 5 V through 150 Ω R10). |
| MAX98357A class-D amp | ES8311 differential headphone output, DC-blocked (C23/C24), 47 kΩ bleeders (R51/R52), 33 Ω in series per leg (R14/R15) | It drives a linear signal into a 150–300 Ω earpiece without PWM switching noise in the handset cord. The same chip is also the mic ADC. Espressif uses it in reference designs; see the [ESPHome ES8311 microphone caveat](#firmware-plan) (`esphome#17695`) before enabling `use_microphone`. |
| ESP32-S3 SuperMini on jumpers | ESP32-S3-WROOM-1-N16R8 on a custom PCB | HA voice with a media player wants 8 MB PSRAM. A custom PCB also carries the relay, jack switching, ESD protection, bell driver and connectors. |

### 3.5 mm jack: standalone and interlock behaviour

- K1 is a non-latching DPDT signal relay with gold contacts. With the coil unpowered, the **NC contacts connect the earpiece (`EAR_A`/`EAR_B`) to `JACK_SUM_OUT` and `JACK_SLEEVE`**. Unpowered therefore means passive listening mode.
- The jack is mixed to mono passively: L (`JACK_TIP`) and R (`JACK_RING`) each go through **220 Ω 1206 resistors (`R23`, `R24`)** to `JACK_SUM`, through **`R25` (0 Ω, 0603)** to `JACK_SUM_OUT`, and return on `JACK_SLEEVE`. **`R26` (2.2 kΩ, 0603) is fitted** across `JACK_SUM_OUT` and `JACK_SLEEVE` to provide a DC continuity/return path (and mild shunt load); adjust `R25`/`R26` to form a deeper divider if a DJ mixer is too loud.
- **Ground lift (`R22` = 1 kΩ):** `JACK_SLEEVE` returns to board `GND` through `R22` (1 kΩ, inside the analog partition) rather than a hard ground tie, while `JACK_TIP` stays isolated from direct board `GND`. A mixer and a PC on the same phone therefore cannot form a ground loop, while the jack still has a DC reference for plug detection and ESD clamping.
- **Tip-switch ESD/audio protection and plug detection:** `J4.4` (`JACK_TIP_SW`) feeds **`R47` (1 kΩ)** into `JACK_TN`, which is clamped between `GND` and `+3V3` by **`D6` (`BAV99`)** and pulled up to `+3V3` by **`R18` (47 kΩ)**.
  - **No plug (`JACK_DET = 0`):** The jack's NC tip switch contacts `JACK_TIP`, pulling `JACK_TN` low (~0.28 V) through `R47` (1 kΩ) + `R23` (220 Ω) + `R25` (0 Ω) + `R26` (2.2 kΩ) + `R22` (1 kΩ) (4.42 kΩ total DC path to `GND`). `Q2` stays firmly off.
  - **Plug in (`JACK_DET = 1`):** The tip switch opens, and `R18` (47 kΩ) pulls `JACK_TN` to `+3V3`. `R21` (10 kΩ) + `C38` (100 nF) low-pass filter `JACK_DET` into **`GPIO16`** so firmware can report "DJ mode" to HA.
- **Hardware interlock (`Q2 = AO3400A`):** `JACK_TN` also feeds `Q2`'s gate (`JACK_DET_G`) through `R19` (10 kΩ) + `R20` (1 MΩ) + `C39` (100 nF). When a plug is present (`JACK_DET_G ≈ 3.12 V`), `Q2` (`AO3400A`, logic-level N-MOSFET, `R_DS(on) < 52 mΩ` at 2.5 V) shorts `Q1`'s gate (`RELAY_GATE`) cleanly against **`R16` (10 kΩ)** and `R17` (100 kΩ), so **a plug always forces the relay off in hardware** with wide margin even if firmware drives `RELAY_EN` high.
- Use a **panel-mount 4-pin switched TRS jack** (tip, ring, sleeve, and NC tip-switch) wired to `J4` (`JST-XH 4`: pin 1 `JACK_TIP`, pin 2 `JACK_RING`, pin 3 `JACK_SLEEVE`, pin 4 `JACK_TIP_SW`), a **5-pin dual-break TRS jack** (e.g. Lumberg 1503 09, wiring Tip/Ring/Sleeve/Tip-switch to `J4.1–J4.4` and leaving the Ring-switch pin unconnected), or an **optional 5-pin isolated-switch TRS jack** (tying the isolated NC switch pair between `J4.4` and `J4.3` or `GND`). Do not use a 3-pin unswitched TRS jack, which has no tip switch.

### Pin map (ESP32-S3)

| GPIO | Net | | GPIO | Net |
| --- | --- | --- | --- | --- |
| IO4 | I2S_MCLK (via 22 Ω R37) | | IO10 | HOOK (active low) |
| IO5 | I2S_BCLK | | IO11 | DIAL_NSI (pulse contact) |
| IO6 | I2S_LRCK | | IO12 | DIAL_NSA (off-normal contact) |
| IO7 | I2S_DOUT → codec DSDIN | | IO14 | AUX_KEY (spare input; the FeTAp 791-1 has no earth key) |
| IO15 | I2S_DIN ← codec ASDOUT | | IO16 | JACK_DET (U3 pin 9; high = plug in; disable WPD) |
| IO8 | I2C_SDA (codec 0x18, expansion) | | IO17 | RELAY_EN (U3 pin 10; high = earpiece on codec) |
| IO9 | I2C_SCL | | IO21 | Status LED (via 330 Ω R6) |
| IO19/20 | USB D-/D+ (via 22 Ω R35/R36) | | IO38 | BELL_EN (high = 5 V switch and boost on) |
| IO43/44 | UART header (TX via 100 Ω R54) | | IO39 | BELL_IN1 (DRV8871 IN1; 4.7 kΩ R45 pull-down) |
| IO42 | Expansion header (via 100 Ω R53) | | IO40 | BELL_IN2 (DRV8871 IN2; 4.7 kΩ R46 pull-down) |
| | | | IO41 | BELL_FAULT (low = 5 V switch in current limit) |

These pins stay free: `IO0` (boot button only), **`IO1` (U3 pin 39) and `IO2` (U3 pin 38)** (freed by moving `JACK_DET`/`RELAY_EN` to `IO16`/`IO17`, U3 pins 9/10), `IO3`, `IO13` (was `DIAL_NSR`), `IO18`, `IO45`–`IO48`, and `IO35`–`IO37` (used by the octal PSRAM).

**GPIO reset/pull caveats:**

- **`GPIO16` (`JACK_DET`):** Firmware **must keep `GPIO16`'s internal weak pull-down (`WPD`) disabled**. Because `R18` is 47 kΩ and `R21` is 10 kΩ, enabling the ESP32-S3's ~45 kΩ internal `WPD` forms a divider that pulls `JACK_DET` down to ~1.45 V, below `V_IH`.
- **`GPIO39` (`MTCK` / `BELL_IN1`) and `GPIO38–41`:** `IO38`, `IO40`, and `IO41` have no internal pull enabled by default at reset (except `MTDO/IO40` driven high in USB-OTG download boot), whereas **`GPIO39 (MTCK)` enables an internal ~45 kΩ weak pull-up (`WPU`) when `EFUSE_DIS_PAD_JTAG=0`**. `R45` and `R46` are therefore **4.7 kΩ** pull-downs on `BELL_IN1`/`BELL_IN2` (~0.31 V < `V_IL` against the ~45 kΩ WPU), and `R39` (100 kΩ) holds `BELL_EN` (`GPIO38`) low. With `BELL_EN` low, `U5` stays off and `VBST_IN = 0 V` at reset and in USB-OTG download boot mode, so the H-bridge has no supply and nothing rings.

All four phone switch inputs (`HOOK`, `DIAL_NSI`, `DIAL_NSA`, `AUX_KEY`) pass through `USBLC6-2SC6` ESD arrays (`U8`, `U9`, decoupled by `C41`, `C42` 100 nF) into **2.2 kΩ pull-ups** (`R27`, `R29`, `R31`, `R33`), **1 kΩ series resistors** (`R28`, `R30`, `R32`, `R34`), and **10 nF capacitors to GND** (`C25`–`C28`).

### Rotary dial (FeTAp 791-1)

**Check result.** The three contacts are named correctly, but two assumptions in the old circuit were wrong:

- **nsr is not a separate signal.** nsr (Nummernschalter-Ruhe- or Reduzierkontakt) sits *in parallel with* nsi inside the dial and bridges it during the two idle pulses at the end of each run-down, so the line sees exactly n breaks and a pause of at least 200 ms between digits ([Wikipedia: Nummernschalter](https://de.wikipedia.org/wiki/Nummernschalter); [elektronikbasteln: Funktion Telefon](https://elektronikbasteln.pl7.de/funktion-telefon): "Es gibt manchmal noch einen weiteren Kontakt parallel zum nsi"). The 4-wire dial brings out nsi‖nsr on one wire pair, so a separate NSR input can never see anything. It is removed (R/C network and GPIO13).
- **nsa is the muting contact.** nsa (Arbeits- or Abschaltkontakt) is open at rest, closes as soon as the finger plate moves and stays closed until the run-down ends; in the phone it shorts the speech circuit so the pulses are not heard in the earpiece (same sources). So nsa is both the off-normal and the short-circuit/muting contact; nsr is the idle-pulse contact.
- **Each contact pair is isolated.** The old connector put the dial's two contacts and the spare key on one shared ground pin, so two or three wires would have had to share one crimp. J7 is now a 6-pin JST-XH with a ground pin per contact.
- nsi is closed at rest and opens once per pulse: 100 ms per pulse, break:make 1.6:1 (about 62/38 ms), tolerated 90–110 ms and 1.3:1 to 1.9:1 (Wikipedia, above). With the 2.2 kΩ pull-ups (`R27`, `R29`, `R31`, `R33`), 1 kΩ series resistors (`R28`, `R30`, `R32`, `R34`), and 10 nF capacitors (`C25`–`C28`), RC edges are well under 0.1 ms (far below the 38 ms make time) and the contacts receive **1.5 mA** wetting current at 3.3 V; firmware debounces contact bounce, and tarnished silver contacts should still be cleaned (Volker's restoration notes below).

**Wire colours.** The dial's contact block has four wires: nsi and nsr on **yellow and green**, nsa on **white and brown** ([Volker's FeTAp 791-1 restoration](https://elektronikbasteln.pl7.de/restaurierung-eines-waehlscheibentelefons-fe-tap-791-1-baujahr-1985): "Oben die Kontakte des nsi und nsr mit den gelben und grünen Kabel. Unten der nsa mit dem weißen und braunen Kabel."). This is a single photo caption from one 1985 phone, so check it with the ohmmeter test below. Within a pair the polarity does not matter.

| J7 pin | Net | Dial wire | Reads |
| --- | --- | --- | --- |
| 1 | DIAL_NSI_EXT → U8 → DIAL_NSI_SW → GPIO11 | yellow (nsi‖nsr) | low at rest; high for each pulse break |
| 2 | GND | green (nsi‖nsr) | |
| 3 | DIAL_NSA_EXT → U9 → DIAL_NSA_SW → GPIO12 | white (nsa) | high at rest; low while the dial is off normal |
| 4 | GND | brown (nsa) | |
| 5 | AUX_EXT → U9 → AUX_SW → GPIO14 | spare (no earth key on this phone) | low when shorted to pin 6 |
| 6 | GND | spare return | |

Before connecting, confirm the pairs with an ohmmeter: yellow–green reads 0 Ω at rest and opens while the dial runs down, white–brown is open at rest and closed while the dial is wound. Unplug the dial from the original PCB first; the original phone circuit must not stay connected.

**Adapter lead.** The dial plugs into the phone's PCB through a 4-tab flat connector ("NS"). Its tab pitch is not documented in any source found, so the board has no flat-tab footprint. Make a short lead: four female flat (Faston-type) receptacles sized to the tabs on the dial's plug, or cut the dial's plug off, crimped into a 6-way JST-XH housing (XHP-6) as in the table. Use SXH-002T-P0.6 contacts for thin wire (AWG 30–26) or SXH-001T-P0.6 (AWG 28–22).

**FeTAp 791-1 hook switch (`GU`) & handset capsule notes.**

- **Cradle switch.** All eight GU1 lands are individually isolated. With power disconnected, record continuity between every pair with the cradle released and pressed before choosing a contact. J6 remains the active-low HOOK_EXT/GND input. Check the selected pair for isolation and confirm the firmware sense.
- **Earpiece *Gehörschutz* clipping diodes:** The original FeTAp 791-1 handset earpiece capsule contains **antiparallel acoustic-shock protection (*Gehörschutz*) diodes** across the coil inside the capsule, clamping earpiece voltage to roughly ±0.7 V peak. Both passive 3.5 mm listening and ES8311 DAC output should stay below that threshold for undistorted audio (adjust `R25`/`R26` or ES8311 DAC gain accordingly).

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
+5V ─ C29/C37 ─ U5 TPS2553 ─ VBST_IN ─ L1 10 µH ─┬─ D3 B5819W ─┬─ VBELL 28.3 V ─ C34/C35 ─ U7 DRV8871 VM
           EN ◄ BELL_EN (100 k pull-down R39)    │             ├─ C33 4.7 µF, D4 SMAJ30A     OUT1 ─┬─ D5 ─┬─ J8 pin 1 (bell)
        FAULT ► BELL_FAULT (10 k pull-up R40)    U6 TPS61170 SW│  R42 220 k / R43 10 k ─► FB OUT2 ─┴ SMAJ30CA ┴─ J8 pin 2 (bell)
         ILIM ─ R38 68 k                         CTRL = VIN    │  R41 10 k + C32 1 nF ─► COMP IN1/IN2 ◄ GPIO39/40 (4.7 k R45/46 pull-downs)
                                                 C30 22 u      │                              ILIM ─ R44 100 k
```

- **Off at reset.** `BELL_EN` is pulled down by `R39` (100 kΩ), so `U5` is off and the boost has no input; `VBELL` is 0 V. `IN1` (`GPIO39`) and `IN2` (`GPIO40`) have **4.7 kΩ pull-downs (`R45`, `R46`)** in parallel with the DRV8871's internal 100 kΩ, overcoming `GPIO39 (MTCK)`'s ~45 kΩ internal `WPU` (~0.31 V < `V_IL`) so the bridge outputs remain high-Z and the DRV8871 sleeps.
- **Soft start and current limit.** `C37` (4.7 µF 25 V) + `C29` (100 nF) decouple `+5V` directly at `U5.1`, and `C30` (22 µF) + `C31` (100 nF) buffer `VBST_IN` for boost startup. `U5` soft-starts and limits the 5 V draw of the bell circuit via **`R38` = 68 kΩ (`~347 mA` min / `~388 mA` nom)** with auto-retry and a `FAULT` output on `GPIO41` (`R40` 10 kΩ pull-up). The TPS61170 ramps its reference in 32 steps and halves its switch current limit for the first 5 ms. The DRV8871 (`R44` = 100 kΩ) limits the coil current to `64 kV / 100 kΩ = 0.64 A`, while `U5` enforces the ~347–388 mA 5 V input ceiling.
- **Clamps.** `D4` (`SMAJ30A`, 30 V stand-off, 33.3–36.8 V breakdown) clamps `VBELL` below the TPS61170's 40 V switch and the DRV8871's 45 V rating. `D5` (`SMAJ30CA`, bidirectional) clamps the coil leads; the coil's turn-off energy returns through the bridge's body diodes into `C34`/`C35`.
- **Voltage ratings & DC-bias derating at VBELL = 28.3 V (28.8 V at the 1.254 V reference maximum):** TPS61170 switch 40 V, output up to 38 V; B5819W 40 V; DRV8871 VM 45 V operating, 50 V absolute; SMAJ30A/30CA 30 V stand-off; C34 50 V 0603; R42 50 V. Because `C29823` (Fenghua `1206B475K500NT`, 4.7 µF 50 V X7R 1206, Basic) derates by ~40–60 % at 28.3 V DC bias (~1.9–2.8 µF effective each), **three parallel `C29823` capacitors (`C33`, `C44` at `D3` + `C35` at `U7.5`)** give ~5.7–8.4 µF combined effective capacitance at 28.3 V (even under harsh 70 % derating ≥ 4.2 µF), keeping the boost comfortably centered inside the TPS61170's 1–10 µF stability window while providing extra VM bulk for bell-coil turn-off energy. On the 5 V side `D14` (`SMF5.0A`, right after PTC `F1`) clamps hot-plug spikes and trips `F1` on sustained overvoltage before `U2` (`AP2112K`, 6.5 V abs max) and `U5` (`TPS2553`, 7.0 V abs max); `C2`/`C37` are 25 V 0805 and the TPS61170 input is 18 V.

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
| C33, C35, C44 | 4.7 µF 50 V X7R 1206 (3× parallel for 28.3 V DC-bias margin) | C29823 | Basic |
| C34 | 100 nF 50 V 0603 | C14663 | Basic |
| C30 | 22 µF 0805 (VBST_IN) | C45783 | Basic |
| C37 | 4.7 µF 25 V 0805 (U5.1 +5V bulk) | C1779 | Basic |
| R38 | 68 kΩ 0603 (`0603WAF6802T5E`) | C23231 | Basic |
| R45, R46 | 4.7 kΩ 0603 (`0603WAF4701T5E`) | C23162 | Basic |
| R42 | 220 kΩ 0603 (`0603WAF2203T5E`) | C22961 | Basic |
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
| Bell circuit 5 V limit (`U5`, `R38 = 68 kΩ`) | ≈347 mA min / ≈388 mA nom | TPS2553 datasheet |

The coil figure is a DC upper bound; the coils' inductance lowers the real current at 25 Hz. The worst case (Wi-Fi TX peak during a ring half-cycle) touches 500 mA only for the length of a TX burst; the average is far lower. `U5` bounds bell faults inside the **1 A hold polyfuse (`F1`, `nSMD100-16V`)**.

**Firmware.** Ring sequence: set `BELL_EN` (`GPIO38`) high, wait about 10 ms for `VBELL`, then alternate `IN1=1/IN2=0` and `IN1=0/IN2=1` every half period (20 ms at 25 Hz), for example 1 s ringing and 4 s pause; finish with `IN1=IN2=0` and `BELL_EN` low. Never drive `IN1` and `IN2` high together for long (that brakes the coil). Start at 25 Hz and tune by ear between 10 and 25 Hz: the Vintage-Tel-ESP32 author found 11 Hz best on his bell, and Klaus's EWk 71u rang from 20 Vpp at 10 Hz. A low `BELL_FAULT` (`GPIO41`) while ringing means the bell circuit is in current limit. Keep `RELAY_EN` (`GPIO17`) off while ringing.

**Pause microSD writes while ringing.** This is a firmware requirement for boards with the microSD socket. Wi-Fi TX (355 mA), the other loads (15 mA) and the bell (115–130 mA) already reach about 500 mA, and a card write adds an assumed 100 mA or more, which is above the USB 2.0 limit.

1. Before you raise `BELL_EN`, let any write in progress finish and flush it.
2. While `BELL_EN` is high, start no card writes. This includes log and file-system metadata writes. Hold the data in PSRAM.
3. Resume writes after `BELL_EN` is low.

The repository has no firmware yet, so nothing enforces this. Check the 5 V rail under Wi-Fi, SD and bell load on the bench.

## Firmware plan

The hardware is the same for every mode.

1. **ESPHome first.** Use `i2s_audio`, `audio_dac: es8311`, `voice_assistant`, and a speaker `media_player`.
   - **Warning (`esphome#17695`):** Do **not** set `use_microphone: true` in ESPHome's `es8311` DAC configuration — in `esphome#17695`, `use_microphone: true` sets `DMIC_ON=1` on the ES8311, silencing the analog microphone on `MIC1P`/`MIC1N`. Keep `DMIC_ON=0` (analog ADC input) via patched/custom ES8311 init or external component until fixed upstream.
   - Do not write to the microSD card while the bell rings. See [Bell](#bell-ringer).
   - Configure `JACK_DET` on **`GPIO16` with internal pull-down (`WPD`) disabled** (`R21` 10 kΩ + ~45 kΩ WPD would drop below `V_IH`). `RELAY_EN` is on **`GPIO17`** and should turn on only when no plug is present (`JACK_DET == 0`).
   - `HOOK` (`GPIO10`) starts and stops the assistant (check/invert NO vs NC polarity depending on the `GU` switch wiring). The dial becomes a pulse counter on `DIAL_NSI` (`GPIO11`), gated by `DIAL_NSA` (`GPIO12`), firing HA events per digit. The bell runs the sequence in [Bell](#bell-ringer) on `GPIO38`–`GPIO40`.
2. **USB mode.** Use ESP-IDF with `espressif/usb_device_uac` (**UAC 2.0**, not UAC 1.0) mono 48 kHz plus CDC for `HOOK 1/0` and dial digits. Wrap it as an ESPHome external component or flash it as a standalone firmware.
   - **DWC2 endpoint ceiling & OS trade-off:** Combining UAC 2.0 (speaker feedback / mic isochronous endpoints) with USB CDC hits the ESP32-S3 DWC2 controller's **`5/5` IN endpoint ceiling**, leaving no spare IN endpoints. Watch **`CONFIG_UAC_SUPPORT_MACOS`** vs Windows host compatibility: enabling `CONFIG_UAC_SUPPORT_MACOS` alters endpoint/feedback descriptor layout for macOS UAC 2.0 hosts, which breaks enumeration/playback on Windows hosts (keep `CONFIG_UAC_SUPPORT_MACOS` off for Windows).
3. **Flashing & boot recovery.** `J2` is a bare 3-pin `GND`/`UART_TX`/`UART_RX` header with **no USB-UART DTR/RTS auto-reset circuit**. Enter ROM download mode manually by holding `SW2` (`BOOT`, `GPIO0`) while pressing `SW1` (`RESET`, `EN`), or implement **1200-baud CDC auto-reset / boot recovery** in firmware when the native USB CDC port is available.

## PCB

Make PCB design changes in [PCBcraft](hardware/pcbcraft) as described in [AGENTS.md](AGENTS.md). The [split battery retrofit](hardware/fetap-battery-split/README.md) has its own native projects.

To reproduce the archived REV A generation and import, use the commands below with a fresh import destination and the official [PCBcraft CLI 0.3.0 release](https://github.com/tangency-labs/pcbcraft/releases/tag/v0.3.0). On `mini-pc`, `nas-ansible` installs it. Use `--initialize-baseline` once after verifying the imported schematic and package mappings.

```sh
cd hardware
python3 gen_schematic.py
python3 gen_board.py --with-routes
pcbcraft-cli import-kicad --board kicad-src/rotary-phone.kicad_pcb kicad-src/rotary-phone.kicad_sch pcbcraft-new
python3 apply_routes.py --project pcbcraft-new --existing-routes --initialize-baseline
```

### Design rationale & protection summary

- **Stackup.** The 1.6 mm JLC04161H-7628 board routes signals on F.Cu and B.Cu. In1.Cu and In2.Cu are dedicated to GND. All three GND pours including B.Cu follow the stepped perimeter and exclude the antenna. Refill before checking or plotting.
- **USB and power.** The rear panel USB-C socket serves PC USB audio, CDC and ROM flashing. Keep the 500 mA design budget. The harness must provide separate 5.1 kΩ pull-downs on CC1 and CC2 because J1 leaves both CC pins open. J1 feeds VBUS through F1 to the D14-protected rail. U1 and C36 sit by J1. Data goes through U1 and the 22 Ω R35/R36 pair to GPIO19 (D−) and GPIO20 (D+). Keep SW1, SW2 and the J2 UART fallback accessible.
- **Bell driver:** `R38 = 68 kΩ` (`C23231`) sets `U5` to ~347 mA min / ~388 mA nom; `C37` (`4.7 µF 25 V`, `C1779`) + `C29` buffer `U5.1`, and `C30 = 22 µF` buffers `VBST_IN`. Three parallel `4.7 µF 50 V` X7R 1206 capacitors (`C33`, `C44`, `C35`, `C29823` Basic) keep effective `VBELL` capacitance at ~5.7–8.4 µF under 28.3 V DC bias. `R44 = 100 kΩ` sets `DRV8871` coil limit (0.64 A), and `R45`/`R46 = 4.7 kΩ` (`C23162`) hold `BELL_IN1`/`BELL_IN2` low against `GPIO39`'s ~45 kΩ `WPU`. `U6.7` and `U7.9` each connect to two adjacent GND vias through top copper. Check both device temperatures during sustained ringing in the closed case. `VBST_IN` (`20.32 mm`, with `TP10`) and `BST_SW` (`4.72 mm`, `0` vias) run at `0.40 mm`, `VBELL` (`33.24 mm`, `0.40 mm`) stays `100% F.Cu` along `D3/C33/C44 → TP8 → R42 → D4 → C35/C34 → U7.5`, and `R42`/`R43` sit `3.94/4.46 mm` body (`6.10/7.57 mm` pad) clear of `J8`.
- **Handset audio, 3.5 mm jack ESD/RF filtering & relay:** External user-touched audio lines on `J4` (`JACK_TIP_EXT`/`RING_EXT`/`SLEEVE_EXT`) and `J5` (`EAR_A_EXT`/`EAR_B_EXT`) are protected right at the connectors by **5× bidirectional 5 V ESD diodes (`D9`–`D13`, `LESD5D5.0CT1G`, `C383211`, SOD-523, ±30 kV IEC 61000-4-2, 15 pF)** with dedicated local GND vias — bidirectional so bipolar passive 3.5 mm audio never clips even when unpowered — followed inline by **7× `600 Ω @ 100 MHz` 0603 RF ferrite beads (`FB2`–`FB8`, `C1002` Basic, ≤ 0.45 Ω DCR)** on `EAR_A`, `EAR_B`, `MIC_P`, `MIC_N`, `JACK_TIP`, `JACK_RING`, and `JACK_SLEEVE` to block 2.4 GHz Wi-Fi / USB / boost common-mode RF between `J1` and external audio cables. Two-stage electret bias RC filter (`R9 1 kΩ` + `C40 22 µF` + `R48 1.5 kΩ`) isolates `MICB_ELECTRET` from `+3V3A`; `R49`/`R50` (1 kΩ) + `D7` (`BAV99`) clamp `MIC_P`, and `R51`/`R52` (47 kΩ) bleed `OUTP_AC`/`OUTN_AC` after `C23`/`C24`. Differential pairs stay 100 % on `F.Cu`: `AMP_P`/`AMP_N` (`23.83/23.81 mm`, `0.02 mm` skew) and `CODEC_OUTP`/`CODEC_OUTN` (`7.65/7.48 mm`, `0.17 mm` skew). `K1_FCU_KEEPOUTS` / `K1_BODY_KEEPOUT` keep non-audio tracks off `K1`.
- **External interfaces.** U8/U9 protect the hook and dial inputs. U10 protects expansion I²C. TP1–TP15 expose power, ground, EN, BOOT and the five I²S signals.

### Placement and routing

The ESP32 antenna faces the left edge. J1, the upright headers, relay, bell inductor and wire connectors are in the lower half. [enclosure.py](hardware/enclosure.py) reserves the fixed cradle and mounting ears from the photos. Tracks and vias also avoid a 6.5 mm radius at each boss. Under the moving arm, the measured gaps are 5 mm released and 11 mm pressed. The check reserves 1 mm and keeps connectors and probe pads outside the sweep. The upper half uses a provisional 3.2 mm height limit. Check the actual lid over the 3.1 mm ESP, both hanger pockets, dial, screw heads, plug heights and cable bends with the case closed.

### Rear USB harness BOM and installation

Use this harness with the REV A main board and the main board in the [FeTAp two-set build](docs/fetap-bom/README.md). Plug it directly into J1.

| Qty for two phones | Part |
|---:|---|
| 2 | [AliExpress LAJQTAO nut-mount USB-C female pigtail](https://www.aliexpress.com/item/1005007329672182.html), six-wire variant listed as `6Pin to PH 2.0`. The shop reports shipping to Germany. Confirm the selected variant's delivered total at checkout. |
| 2 | JST PHR-6 housings, if replacing the supplied plug |
| 8 | JST PH crimp contacts sized for the pigtail wire, four per replacement housing |
| Up to 4 | 5.1 kΩ resistors for CC termination, one per CC line that lacks a built-in pull-down |

Hand-fit J1 (JST B6B-PH-K-S, 2 mm pitch). Use the [JST PH drawing, page 3](https://www.jst.com/wp-content/uploads/2025/06/ePH.pdf#page=3) to identify the housing positions. Pin 1 is on the right on the assembled board viewed from above.

| J1 | Harness connection |
|---|---|
| 1 | GND |
| 2 | USB 2.0 D+ |
| 3 | USB 2.0 D− |
| 4 | Leave empty |
| 5 | Leave empty |
| 6 | VBUS |

The listing does not establish the wire order or CC termination. Before crimping, use a USB-C breakout and a meter to identify VBUS, GND, D+, D−, CC1 and CC2. Verify data continuity in both plug orientations and verify CC1 and CC2 are separate. If either CC line has no pull-down, fit its own 5.1 kΩ resistor to harness GND and insulate the splice. Verify both resistances and check that VBUS and GND are not shorted before connecting J1. Keep the data pair short and twisted up to the terminations.

Measure the actual socket, nut and wire clearance before cutting the rear wall. Check that the harness reaches J1 clear of the antenna and moving arms. Test USB-C-to-C enumeration in both plug orientations, flashing and recovery, then audio, CDC and bell load.

### Archived routing

The archived REV A Specctra session records the selected grid-routed paths. For historical reproduction, `routes` combines these with the fixed paths and stitching.

```sh
python3 autoroute.py check    # placement, keepouts, connector gaps, and FIXED_WIRES clearance check
python3 autoroute.py dsn      # write kicad-src/rotary-phone.dsn
python3 autoroute.py routes   # rewrite routes.json from kicad-src/rotary-phone.ses (cleaning/stitching only)
python3 autoroute.py audit    # print track/via, width, USB, audio, keepout, and clearance metrics
```

The routed revision has 156 schematic parts, 96 nets, 1095 segments and 254 vias. USB D+/D− copper totals 18.23/19.18 mm, all on F.Cu. Both inner planes separate the outer layers. Review the 10 projected bottom crossings under USB, 10 analog crossing pairs, I²S return vias up to 4.96 mm away and the 77 mm `I2S_MCLK` route during signal and noise testing.

The main 3V3 trunk runs from `U2.5` past `C6` and `C4` to `C9`/`C10` and `U3.2`: 59.7 mm, 0.65 mm on F.Cu and 0.80 mm on B.Cu, two vias at each of its two layer changes, about 38 mΩ of track. It stays clear of the codec area; the codec and other loads branch off it.

The top silkscreen carries the board name, revision, date and logo. `BOARD_REV`, `BOARD_DATE` and the logo geometry are in `gen_board.py`; PCBcraft's importer drops board graphics, so `apply_routes.py` adds them natively.

`apply_routes.py` configures the four-layer JLCPCB stackup and ground pours, applies the assembly settings, and checks PCBcraft's routed copper and nets against `routes.json`. With `--existing-routes`, it keeps matching imported tracks and vias. PCBcraft's KiCad importer skips the source pours because their island-area threshold cannot be imported. The script adds the three native GND pours (`Inner 1`, `Inner 2`, `Bottom`), refills them, runs `pcb.check_design`, and verifies full `pcb.export_fabrication` output before saving. Top stays pour-free over the continuous `Inner 1` GND plane so dense 0603 pad gaps do not create sub-micron slivers.

For a historical placement-only REV A import, omitting `--existing-routes` applies the recorded tracks and vias over MCP. The headless script saves after route, fill, and electrical validation, then reopens the project to verify the save. Use `--dry-run` to perform the same checks without writing the project.

```sh
python3 apply_routes.py --project pcbcraft-new --existing-routes --dry-run
python3 apply_routes.py --connect PORT --token-file FILE --existing-routes
```

After live validation, save from the editor. Run the placement check and routing audit for the mechanical keepouts, relay constraints and return paths.

PCBcraft reports zero ERC and DRC findings. The top legend uses clearance-checked pin-1 dots, cathode bars and test-point rings. The generator keeps crowded vendor outlines on the fabrication layer. All three ground zones refill and fabrication export succeeds. KiCad 9.0.2 reports zero opens after refill. A standalone check without library tables reports footprint library lookup warnings.

[Earlier routing preview](hardware/routing-preview.png) shows the previous layout without pours. The 3D view below shows the current layout.

### 3D view

Run `python3 gen_3d.py` and open [board-3d.html](hardware/board-3d.html). Cycle **Hanger estimate** through released, pressed and hidden. The translucent boxes show clearance envelopes. Only the arm gaps are measured. Body sizes, housing heights and shell clearance require a physical fit check.

### JLCPCB assembly

The 139 JLCPCB placements group into 56 BOM rows. Chip resistors and small capacitors are 0603 or larger, for hand reflow. Hand-install J1 and the salvaged GU mechanism. Purchase the panel cable separately using the [rear USB harness BOM](#rear-usb-harness-bom-and-installation). The fifteen test pads and DNP R12 are excluded from assembly.

Export from the saved PCBcraft board. Run this command from `hardware/`.

```sh
python3 export_assembly.py --project pcbcraft --output-dir ../.codex-tmp/assembly
```

The script uses PCBcraft's native BOM and placement output. `bom.csv` includes the DNP resistor and test points for reference. `jlcpcb-bom.csv` groups fitted parts by LCSC number, value, and footprint. `jlcpcb-cpl.csv` uses the native footprint origins, rotation, board origin, and side. The two JLCPCB files must contain the same 139 designators. In the native grouped BOM, the bare test pads appear as footprint records. Their position-file exclusion keeps them out of the native placement export.

J1 uses the [KiCad JST PH footprint](https://github.com/KiCad/kicad-footprints/blob/master/Connector_JST.pretty/JST_PH_B6B-PH-K_1x06_P2.00mm_Vertical.kicad_mod) under [CC BY-SA 4.0 with the KiCad library exception](https://www.kicad.org/libraries/license/). Other production footprints come from EasyEDA via `easyeda2kicad`.

- Tactile button pads 1+2 and 3+4 (`SW1`, `SW2`) are merged into one contact each.

These pin numbers follow the datasheets:

- `K1` (`Omron G6K-2F-Y DC5`, `C47190`): coil is **polarized** on `1(+)` and `8(−)`, COM on `3` and `6`, NC on `2` and `7`, NO on `4` and `5`.
- `D1` (`LED0805-R-RD`, `C2297`): pad `1` (`+x` in footprint) is the anode; pad `2` (`-x`) is the cathode.
- `D3` (`B5819W`, `C8598`), `D4` (`SMAJ30A`, `C113965`), `D14` (`SMF5.0A`, `C2836403`): pad `1` is the cathode (`VBELL` / `+5V`). `D5` (`SMAJ30CA`, `C85104`) and `D9`–`D13` (`LESD5D5.0CT1G`, `C383211`) are bidirectional.
- `D6`, `D7`, `D8` (`BAV99`, `C2500`): `1` `GND`, `2` `+3V3`, `3` clamped signal.
- `U1`, `U8`, `U9`, `U10` (`USBLC6-2SC6`, `C7519`): `1`/`6` IO1, `3`/`4` IO2, `2` `GND`, `5` `VBUS` (`U1`) or `+3V3` (`U8`–`U10`).
- `U5` (`TPS2553`, `C55266`): `1` IN, `2` GND, `3` EN, `4` FAULT, `5` ILIM, `6` OUT. `U6` (`TPS61170`, `C15163`): `1` FB, `2` COMP, `3` GND, `4` SW, `5` CTRL, `6` VIN, `7` EP. `U7` (`DRV8871`, `C75864`): `1` GND, `2` IN2, `3` IN1, `4` ILIM, `5` VM, `6` OUT1, `7` PGND, `8` OUT2, `9` EP.
- `J7` (dial) uses JLC's `B6B-XH-A` (`C144397`) footprint with `2.50 mm` pitch and `1.00 mm` drills; `J2` uses `1.70 mm` pads with `1.10 mm` drills; `J2`–`J8` all have a square Pad 1 and a Pin-1 silkscreen triangle.

#### JLCPCB checks before ordering

- **Verify CPL alignment and rotation in JLCPCB's 2D preview** before confirming PCBA:
  - **`SW1`/`SW2` (`C318884`, `TS-1187A`):** A 90° CPL rotation error rotates the internally bridged pin pairs across pads 1–3, **shorting `RESET_SW`/`BOOT` (and loading `+3V3` via `R4`/`R5`) directly to `GND`**.
  - **`D1` (`LED0805-R-RD`, `C2297`) & `D14` (`SMF5.0A`, `C2836403`):** Check **180°** polarity alignment (`D1` pad 1 anode; `D14` pad 1 cathode on `+5V`).

  - **`U4` (`WQFN-20`, `C962342`):** Check Pin-1 dot orientation at `90°` placement.
  - **`K1` (`G6K-2F-Y DC5`, `C47190`):** Coil pins `1(+)` / `8(−)` are polarized; confirm 0° vs 180° against the Pin-1 triangle.
  - **`J7` vs `J4/J5/J6/J8`:** EasyEDA's `B6B-XH-A` (`J7`) defines Pin 1 on `-x` (`0°` 3D model rotation), whereas `B4B-XH-A` (`J4`, `J5`) and `B2B-XH-A` (`J6`, `J8`) define Pin 1 on `+x` (`180°` 3D model rotation). Verify keyway/Pin-1 alignment separately for `J7` vs `J4/J5/J6/J8`.
- **Exposed pads.** PCBcraft writes four stencil openings for `U4.21` (64% paste coverage) and two for `U6.7` (about 87%, using TI's 1.00 × 0.70 mm opening dimensions). `U3` retains its nine sourced apertures. Keep the existing solid opening for `U7.9` because its 8 mm² land is already smaller than TI's 9.21 mm² PowerPAD stencil example at 0.125 mm thickness. Confirm the stencil with the assembler. [TPS61170 stencil drawing](https://www.ti.com/lit/ds/symlink/tps61170.pdf#page=36), [DRV8871 stencil drawing](https://www.ti.com/lit/ds/symlink/drv8871.pdf#page=26).
- **Via finish.** The current layout uses 254 standard tented vias and no via-in-pad fill or cap. The exposed pads connect through top copper to 4 adjacent GND vias at U3, 3 at U4, and 2 each at U6 and U7. The drill and solder-mask Gerbers show zero via holes in pad openings. If JLCPCB offers solder-mask plugging as the default, confirm ordinary mask coverage on the closer legacy vias in the production files. [JLCPCB via covering](https://jlcpcb.com/help/article/pcb-via-covering)

Prototype only. Confirm the physical fit, harness polarity, GU continuity, USB behavior, analog noise and bell power budget before fabrication or assembly approval.
