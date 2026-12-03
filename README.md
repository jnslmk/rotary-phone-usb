# Rotary phone controller

An old rotary phone used three ways:

1. **USB-C audio device.** Handset mic and earpiece appear on the PC as a standard USB sound device. Hook changes arrive over CDC serial.
2. **Home Assistant voice satellite.** ESPHome runs over Wi-Fi. Lifting the handset starts the voice assistant and the reply plays in the earpiece.
3. **Passive 3.5 mm listening and DJ cue.** A cable from a mixer's headphone output drives the earpiece directly. This works with no power and no firmware.

The board also reads the original rotary dial and rings the original bell. See [Rotary dial](#rotary-dial-fetap-791-1) and [Bell](#bell-ringer).

## Architecture

```
handset (original 4-wire cord)            base PCB
  earpiece ─ EAR_A/EAR_B ──────────► K1 relay (DPDT, GPIO17) ◄── ES8311 OUTP/OUTN (powered, no plug)
  electret ─ MIC_P/MIC_N ──────────► ES8311 MIC1P/N          ◄── 3.5 mm jack L+R sum (unpowered or plug in)
hook switch ── ESD (U8) ───────────► GPIO10
dial nsi‖nsr, nsa + spare key (U8/9)► GPIO11, GPIO12, GPIO14
bell (EWk 71, two coils) ◄── DRV8871 H-bridge (GPIO39/40) ◄── 28.3 V TPS61170 boost
3.5 mm panel jack (T/R/S + tip-switch) ► K1 NC contacts, JACK_DET (GPIO16)
USB-C ── ESD (U1) ── 1 A PTC ── 5 V ─┬─ AP2112K 3.3 V ── ESP32-S3-WROOM-1-N16R8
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

- **Hook switch (`GU`) wiring:** In the FeTAp 791-1, the `GU` (*Gabelumschalter*) cradle switch is **soldered directly to the original main PCB with no wire harness and no free isolated contact pair**. Integrating it requires a manual mechanical/wiring decision: either cut/lift tracks on the original PCB to isolate a clean dry contact pair, or mount a dedicated microswitch/reed switch actuated by the cradle plunger and wire it to `J6` (`HOOK_EXT` / `GND`). Because `HOOK` (`GPIO10`) has a 2.2 kΩ pull-up (`R27`), `J6` is **active-low** (`HOOK = 0` when `J6.1` shorts to `J6.2 GND`); configure firmware's `inverted` / NO-vs-NC sense to match whichever contact (normally open vs normally closed when on-hook) is wired to `J6`.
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
- **Voltage ratings at VBELL = 28.3 V (28.8 V at the 1.254 V reference maximum):** TPS61170 switch 40 V, output up to 38 V; B5819W 40 V; DRV8871 VM 45 V operating, 50 V absolute; SMAJ30A/30CA 30 V stand-off; C33/C35 50 V X7R 1206, C34 50 V 0603; R42 50 V. On the 5 V side the TPS2553 is rated 6.5 V, C2/C37 are 25 V 0805, and the TPS61170 input is 18 V.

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
| C30 | 22 µF 0805 (VBST_IN) | C45783 | Basic |
| C37 | 4.7 µF 25 V 0805 (U5.1 +5V bulk) | C1779 | Basic |
| R38 | 68 kΩ 0402 (`0402WGF6802TCE`) | C36871 | Basic |
| R45, R46 | 4.7 kΩ 0402 (`0402WGF4701TCE`) | C25900 | Basic |
| R42 | 220 kΩ 0402 | C25767 | Extended |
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

## Firmware plan

The hardware is the same for every mode.

1. **ESPHome first.** Use `i2s_audio`, `audio_dac: es8311`, `voice_assistant`, and a speaker `media_player`.
   - **Warning (`esphome#17695`):** Do **not** set `use_microphone: true` in ESPHome's `es8311` DAC configuration — in `esphome#17695`, `use_microphone: true` sets `DMIC_ON=1` on the ES8311, silencing the analog microphone on `MIC1P`/`MIC1N`. Keep `DMIC_ON=0` (analog ADC input) via patched/custom ES8311 init or external component until fixed upstream.
   - Configure `JACK_DET` on **`GPIO16` with internal pull-down (`WPD`) disabled** (`R21` 10 kΩ + ~45 kΩ WPD would drop below `V_IH`). `RELAY_EN` is on **`GPIO17`** and should turn on only when no plug is present (`JACK_DET == 0`).
   - `HOOK` (`GPIO10`) starts and stops the assistant (check/invert NO vs NC polarity depending on the `GU` switch wiring). The dial becomes a pulse counter on `DIAL_NSI` (`GPIO11`), gated by `DIAL_NSA` (`GPIO12`), firing HA events per digit. The bell runs the sequence in [Bell](#bell-ringer) on `GPIO38`–`GPIO40`.
2. **USB mode.** Use ESP-IDF with `espressif/usb_device_uac` (**UAC 2.0**, not UAC 1.0) mono 48 kHz plus CDC for `HOOK 1/0` and dial digits. Wrap it as an ESPHome external component or flash it as a standalone firmware.
   - **DWC2 endpoint ceiling & OS trade-off:** Combining UAC 2.0 (speaker feedback / mic isochronous endpoints) with USB CDC hits the ESP32-S3 DWC2 controller's **`5/5` IN endpoint ceiling**, leaving no spare IN endpoints. Watch **`CONFIG_UAC_SUPPORT_MACOS`** vs Windows host compatibility: enabling `CONFIG_UAC_SUPPORT_MACOS` alters endpoint/feedback descriptor layout for macOS UAC 2.0 hosts, which breaks enumeration/playback on Windows hosts (keep `CONFIG_UAC_SUPPORT_MACOS` off for Windows).
3. **Flashing & boot recovery.** `J2` is a bare 3-pin `GND`/`UART_TX`/`UART_RX` header with **no USB-UART DTR/RTS auto-reset circuit**. Enter ROM download mode manually by holding `SW2` (`BOOT`, `GPIO0`) while pressing `SW1` (`RESET`, `EN`), or implement **1200-baud CDC auto-reset / boot recovery** in firmware when the native USB CDC port is available.

## PCB

The schematic and the footprints are in [`hardware/pcbcraft/`](hardware/pcbcraft/) as a PCBcraft project. They are generated from [`hardware/gen_schematic.py`](hardware/gen_schematic.py) (parts, nets, LCSC numbers) and [`hardware/gen_board.py`](hardware/gen_board.py) (footprints with pad nets), and those scripts are the source of truth. To change the design, edit the tables, regenerate, and re-import:

```sh
cd hardware
python3 gen_schematic.py && python3 gen_board.py
pcbcraft-cli import-kicad --board kicad-src/rotary-phone.kicad_pcb kicad-src/rotary-phone.kicad_sch pcbcraft-new   # destination must not exist
```

### Design rationale & protection summary

- **USB-C & power:** `J1` shield (`S1`) connects directly to `GND` (no RC shield network), its plastic locating pegs use **0.65 mm** unplated holes, and `J1_SHELL_KEEPOUT` keeps unrelated `F.Cu` copper out from under the metal shell. `U1` (`USBLC6-2SC6`) is wired **flow-through** (`USB_DN_EXT`/`USB_DP_EXT` → `USB_DN`/`USB_DP`) with **`C36` (100 nF, `C1525`) on `VBUS` directly at `U1.5`** (`2.18 mm` pad-to-pad, local GND via, closing checklist item G31). `F1` is a **1 A hold PTC** (`nSMD100-16V`, `C70082`). `C2` (`4.7 µF 25 V`, `C1779`) and `C3` (`100 nF`) decouple `+5V` at `U2` (`AP2112K-3.3`, rotated 270° with open GND copper to the right and a thermal via cluster; `C5` removed, leaving `C4` `10 µF` + `C6` `100 nF` on `+3V3`). Power trunks run `+5V` at `0.50 mm`, `+3V3` main trunk at `0.65 mm` with `0.35 mm` star branches (`0.18 mm` pad entry at `U4`), and `+3V3A` at `0.30 mm` through `FB1`. `R55` (100 Ω) limits `C11` (1 µF) discharge into `SW1` (`RESET`), which sits close to `U3.3` so `EN` routes `9.72 mm` (`0.00 mm` on `B.Cu`). `R54` (100 Ω) protects `UART_TX`, and `R6` (330 Ω) drives green LED `D1`.
- **Bell driver:** `R38 = 68 kΩ` (`C36871`) sets `U5` to ~347 mA min / ~388 mA nom; `C37` (`4.7 µF 25 V`, `C1779`) + `C29` buffer `U5.1`, and `C30 = 22 µF` buffers `VBST_IN`. `R44 = 100 kΩ` sets `DRV8871` coil limit (0.64 A), and `R45`/`R46 = 4.7 kΩ` (`C25900`) hold `BELL_IN1`/`BELL_IN2` low against `GPIO39`'s ~45 kΩ `WPU`. `U6.7` has `2` EP vias and `U7.9` has `6` EP vias (3×2 grid). `VBST_IN` (`17.37 mm`) and `BST_SW` (`4.72 mm`, `0` vias) run at `0.40 mm`, `VBELL` (`29.18 mm`, `0.40 mm`) stays `100% F.Cu` along `D3/C33 → TP8 → R42 → D4 → C35/C34 → U7.5`, and `R42`/`R43` sit `≥ 2 mm` from `J8` (`4.00/4.63 mm` body, `6.44/7.77 mm` pad).
- **Handset audio & relay:** Two-stage electret bias RC filter (`R9 1 kΩ` + `C40 22 µF` + `R48 1.5 kΩ`) isolates `MICB_ELECTRET` from `+3V3A`; `R49`/`R50` (1 kΩ) + `D7` (`BAV99`) clamp `MIC_P` (`MIC_CLAMP`), and `R51`/`R52` (47 kΩ) bleed `OUTP_AC`/`OUTN_AC` after `C23`/`C24` to prevent turn-on/relay pops. Dedicated `CODEC_GND_VIAS` (`18` vias) sit directly at `C7.2`, `C8.2`, `C12–C20`, `C38–C40`, `Q1.2`, `Q2.2`, `D6.1`, `D7.1`, `R13`, `R17`, `R20.2`, `R22`, `R51`, `R52`, and `SW1.2` (raw footprint pad 3). Differential pairs stay 100 % on `F.Cu`: `AMP_P`/`AMP_N` (`23.83/23.81 mm`, `0.02 mm` skew) and `CODEC_OUTP`/`CODEC_OUTN` (`7.60/7.48 mm`, `0.12 mm` skew). `K1_FCU_KEEPOUTS` / `K1_BODY_KEEPOUT` keep non-audio tracks off `K1`, and `9` `BCU_KEEPOUTS` preserve the bottom ground plane under the codec, mic chain, supply filter, jack/relay area, LDO, module, and bell boost.
- **Dial/hook/expansion & DFM:** `U8`/`U9` (`USBLC6-2SC6`) + `C41`/`C42` (100 nF) sit directly north of `J6`/`J7` ahead of inline RC columns (`2.2 kΩ` pull-ups `R27/29/31/33`, `1 kΩ` series `R28/30/32/34`, `10 nF` `C25–C28`), keeping `*_EXT` (`4.59–5.57 mm`) and `*_SW` (`6.60 mm`) 100 % on `F.Cu` with `0` vias. `U10` (`USBLC6-2SC6`) + `C43` (100 nF) clamp `I2C_SDA_EXT`/`I2C_SCL_EXT` (`2.96/3.23 mm` `F.Cu`, `0` vias) and `R53` (`100 Ω`) + `D8` (`BAV99`) clamp `EXP_IO42_EXT` (`5.80 mm` `F.Cu`, `0` vias) at `J3`. Bottom connector gaps are widened (`J4↔J5 = 2.11 mm`, `J5↔J6 = 2.08 mm`, `J6↔J7 = 2.22 mm`, `J7↔J3 = 2.75 mm`). `J2`–`J8` have square Pad 1 + `0.20 mm` Pin-1 silkscreen triangles, `J7` (`B6B-XH-A`) drills are fixed to `1.00 mm`, `J2` pads are enlarged to `1.70 mm`, `U4`/`K1` silkscreens are pulled back clear of pads, and `_place_references` avoids all pads, outlines, and neighbouring labels.

### Placement and routing

Placement is the `PLACEMENT` table in `gen_board.py` (board 90 × 65 mm, four M3 holes `H1–H4`, three fiducials `FID1–FID3`). The ESP32-S3 module sits flush with the top edge, and `ANTENNA_KEEPOUT` (x 63.5–84.5, y 0–7.0 mm: the module's 6.5 mm antenna area across its full width plus 1 mm each side) has no copper, via or pour on either layer. PCBcraft has no autorouter, so `autoroute.py` routes the board with [Freerouting](https://github.com/freerouting/freerouting) and writes `routes.json`:

```sh
python3 autoroute.py check    # placement, keepouts, connector gaps, and FIXED_WIRES clearance check
python3 autoroute.py dsn      # write kicad-src/rotary-phone.dsn
python3 autoroute.py route    # Specctra DSN -> Freerouting -> routes.json (10 to 40 minutes; re-run if incomplete)
python3 autoroute.py routes   # rewrite routes.json from kicad-src/rotary-phone.ses (cleaning/stitching only)
python3 autoroute.py audit    # print track/via, width, USB, audio, keepout, and clearance metrics
```

Rules and measured `HEAD` metrics (`137` parts, `128` assembled JLC parts, `91` nets, `1097` tracks / `1097` segments, `229` vias):

- **Widths & clearances:** `VBUS`/`+5V` `0.50 mm`, `+3V3` `0.65 mm` main trunk / `0.35 mm` star branches (`0.18 mm` neckdown at `U4`), `+3V3A` `0.30 mm` (`0.18 mm` at `U4`), `VBST_IN`/`BST_SW`/`VBELL` `0.40 mm`, `GND`/`RELAY_COIL_N`/`BELL_A/B` `0.30 mm`, USB and signals `0.25 mm` (`0.18 mm` QFN escapes at `U4`), `0.20 mm` minimum clearance, `0.6/0.3 mm` vias. Measured minimums: via-to-other-net-track **`0.2000 mm`**, track-to-track and pad-to-track **`0.2017 mm`**, edge clearance **`0.6010 mm`**, short segments (`< 0.1 mm`) **`0`**, unexpected vias in SMD pads **`0`** (`--router.autorouter.via_in_pad=false` and `--router.autorouter.via_touching_pad=false`).
- **Bottom layer (`B.Cu`) & keepouts:** `LAYER_COSTS` weights `B.Cu` 20× `F.Cu` (`VIA_COST = 100`). Total routed length is **`3024.65 mm`**: **`F.Cu = 2579.99 mm`**, **`B.Cu = 444.66 mm` (`14.70 %`)**, with 12 connected `B.Cu` runs over 10 mm (longest: `98.16 mm` `+3V3` star trunk, `30.49 mm` `BELL_B`, `24.25 mm` `I2C_SCL`, `20.48 mm` `VBUS`, `20.01 mm` `I2C_SDA`; `EN` is `9.72 mm` with `0.00 mm` on `B.Cu`). All 9 `BCU_KEEPOUTS` (`analog_filter`, `codec_analog`, `mic_analog`, `mic_traces`, `jack_relay`, `jack_handset_bottom`, `ldo`, `module`, `bell_boost`) have `0` `B.Cu` track entries. Keepouts `ANTENNA_KEEPOUT` (`0` tracks, `0` vias), `H1–H4 r=3.5 mm` (`0` tracks, `0` vias), `J1` metal-shell `F.Cu` (`0` non-GND tracks, `0` inner tracks, `0` vias), and `K1` `F.Cu`/body (`0` non-audio tracks, `0` pad-keepout tracks, `0` vias) all pass cleanly. Analog/codec `B.Cu` crossings = `3` (`+3V3A` under `AMP_N`, `AMP_P`, `MIC_N`), `I2S_MCLK/I2S_*` `B.Cu` crossings = `0`, `I2C/+5V` analog-zone intrusions = `0`.
- **USB pair:** `USB_DP`/`USB_DN` (`U1 → R35/R36`) measure `55.89/54.67 mm` (`0.00 mm` `B.Cu`, skew `1.22 mm`), `USB_DP_ESP`/`USB_DN_ESP` `2.42/2.42 mm` (`0.00 mm` `B.Cu`), and `USB_DP_EXT`/`USB_DN_EXT` `10.89/12.11 mm` (`1.88 mm` `B.Cu` pin-swap bridge on `USB_DP_EXT` across `2` vias at `J1 → U1`). Total `USB_DP`/`USB_DN` (`+EXT/+ESP`) length is **`69.20/69.20 mm` (`0.00 mm` skew)**, `10.36 mm` min distance from `ANTENNA_KEEPOUT`, with `32` `B.Cu` crossings beneath the `F.Cu` USB traces (acceptable at USB 2.0 full speed).
- **Cleaning & stitching:** `autoroute.py` welds `< 0.1 mm` stubs, removes `< 0.1 mm` segments (`MIN_SEGMENT`), deduplicates segments, nudges rounded vias back to `0.20 mm` clearance (`nudge_vias`), places `21` fixed exposed-pad GND vias (`U3.41`: `9`, `U4.21`: `4`, `U6.7`: `2`, `U7.9`: `6`) and `103` `FIXED_VIAS`, and adds `105` grid/edge GND stitching vias (`5 mm` dense grid around `U3`, `U4`, USB, and bell; `9 mm` sparse elsewhere; `EDGE_PITCH = 5.0 mm` edge row, complete along top/bottom except keepouts/holes, with connector gaps on left/right up to `48 mm` along the right edge around `J2`/`J8`). The bottom `GND` pour forms one ~5023 mm² connected plane (unconnected islands removed).

`apply_routes.py` writes the stackup (1.6 mm, 35 µm finished copper, so `pcb.analyze_track_capacity` and `pcb.analyze_voltage_drop` can run), the board outline, tracks, vias and ground pours (both layers, notched under the antenna) into PCBcraft, refills both zones, and runs `pcb.check_design`. Because `pcbcraft-cli` cannot save headless sessions, rehearse headless refill + DRC on a copy (`--project`), then apply live (`--connect`) to an open PCBcraft editor (`Settings > Local MCP > Enable local connection`) and save/reload there to verify DRC (`total: 0`, `zones: 2`):

```sh
python3 apply_routes.py --project /path/to/copy             # headless rehearsal (zone refill + DRC)
python3 apply_routes.py --connect PORT --token-file FILE    # apply to open editor, then save & reload
```

`routing-preview.png` shows an earlier routing preview (note it does not draw the GND pours).

### 3D view

`python3 gen_3d.py` writes `board-3d.html`, an orbitable three.js model of the routed board. Open it in a browser. It draws copper, pads, vias and silkscreen from the generators and `routes.json`. Each part is a simplified body sized from its footprint courtyard, with a nominal datasheet height; these are not vendor 3D models. PCBcraft's own 3D render does not show part models yet ([pcbcraft#86](https://github.com/tangency-labs/pcbcraft/issues/86)).

### JLCPCB assembly

Every part on the board has an LCSC number for JLCPCB assembly, except the one DNP resistor (`R12`) and eight bare test pads (`TP1`–`TP8`) — **`137` parts total (`128` assembled across `59` BOM rows: `103` Basic, `25` Extended)**.

- `bom.csv` lists all `137` parts with footprint, MPN, LCSC number and JLC class (`Basic` or `Extended`).
- `jlcpcb-bom.csv` is the `128`-part (`59`-line) assembly BOM in JLC's upload format.
- The pick-and-place file (CPL) can be generated from `PLACEMENT` in `gen_board.py`; it is not committed yet.

The footprints in `hardware/footprints/jlc.pretty` are JLC's own EasyEDA footprints, converted with `easyeda2kicad`. `gen_board.py` fixes three things on import:

- The USB-C pads are turned back into plain rectangles.
- The USB-C plastic locating pegs become `0.65 mm` unplated holes.
- Tactile button pads 1+2 and 3+4 (`SW1`, `SW2`) are merged into one contact each.

These pin numbers follow the datasheets:

- `K1` (`Omron G6K-2F-Y DC5`, `C47190`): coil is **polarized** on `1(+)` and `8(−)`, COM on `3` and `6`, NC on `2` and `7`, NO on `4` and `5`.
- `D1` (`LED0805-R-RD`, `C2297`): pad `1` (`+x` in footprint) is the anode; pad `2` (`-x`) is the cathode.
- `D3` (`B5819W`, `C8598`), `D4` (`SMAJ30A`, `C113965`): pad `1` is the cathode (`VBELL`). `D5` (`SMAJ30CA`, `C85104`) is bidirectional.
- `D6`, `D7`, `D8` (`BAV99`, `C2500`): `1` `GND`, `2` `+3V3`, `3` clamped signal.
- `U1`, `U8`, `U9`, `U10` (`USBLC6-2SC6`, `C7519`): `1`/`6` IO1, `3`/`4` IO2, `2` `GND`, `5` `VBUS` (`U1`) or `+3V3` (`U8`–`U10`).
- `U5` (`TPS2553`, `C55266`): `1` IN, `2` GND, `3` EN, `4` FAULT, `5` ILIM, `6` OUT. `U6` (`TPS61170`, `C15163`): `1` FB, `2` COMP, `3` GND, `4` SW, `5` CTRL, `6` VIN, `7` EP. `U7` (`DRV8871`, `C75864`): `1` GND, `2` IN2, `3` IN1, `4` ILIM, `5` VM, `6` OUT1, `7` PGND, `8` OUT2, `9` EP.
- `J7` (dial) uses JLC's `B6B-XH-A` (`C144397`) footprint with `2.50 mm` pitch and `1.00 mm` drills; `J2` uses `1.70 mm` pads with `1.10 mm` drills; `J2`–`J8` all have a square Pad 1 and a Pin-1 silkscreen triangle.

**Pre-order JLCPCB CPL & paste checks:**

- **Verify CPL rotations in JLCPCB's 2D preview** before confirming PCBA:
  - **`SW1`/`SW2` (`C318884`, `TS-1187A`):** A 90° CPL rotation error rotates the internally bridged pin pairs across pads 1–3, **shorting `RESET_SW`/`BOOT` (and loading `+3V3` via `R4`/`R5`) directly to `GND`**.
  - **`D1` (`LED0805-R-RD`, `C2297`):** Check **180°** polarity alignment (pad 1 anode vs cathode marking).
  - **`U4` (`WQFN-20`, `C962342`):** Check Pin-1 dot orientation at `90°` placement.
  - **`K1` (`G6K-2F-Y DC5`, `C47190`):** Coil pins `1(+)` / `8(−)` are polarized; confirm 0° vs 180° against the Pin-1 triangle.
  - **`J7` vs `J4/J5/J6/J8`:** EasyEDA's `B6B-XH-A` (`J7`) defines Pin 1 on `-x` (`0°` 3D model rotation), whereas `B4B-XH-A` (`J4`, `J5`) and `B2B-XH-A` (`J6`, `J8`) define Pin 1 on `+x` (`180°` 3D model rotation). Verify keyway/Pin-1 alignment separately for `J7` vs `J4/J5/J6/J8`.
- **Exposed pads (`U3`, `U4`, `U6`, `U7`):** Order with **tented vias** (JLC's default) so solder does not wick down the `0.6/0.3 mm` EP vias (`21` total). Because the EasyEDA footprints for `U4` (`1.70 × 1.70 mm` EP), `U6` (`1.00 × 1.60 mm` EP), and `U7` (`3.20 × 2.50 mm` EP) export a solid full-pad `F.Paste` aperture, consider editing the Gerber paste layer to a **windowpane solder-paste aperture** (especially on `U4` EP alongside its `4` small vias, and `U6`/`U7` EPs) to prevent QFN floating or solder voids during reflow.

Status: the schematic, footprints, placement, and routing are done at `HEAD` (`137` parts / `128` assembled, `91` nets, `1097` tracks, `229` vias) and applied in `hardware/pcbcraft/`: `autoroute.py check` reports `0` placement problems, `autoroute.py audit` passes all keepout and `>= 0.200 mm` clearance checks, PCBcraft's reload DRC reports `total: 0` across `zones: 2`, `0` unexpected vias sit in SMD pads, `B.Cu` is a near-solid ground plane (`14.70 %` track share, `0` entries in the 9 `BCU_KEEPOUTS`), and the ESP32 antenna sits flush with the top edge in a copper-free area. `USB_DP`/`USB_DN` (+ESP) stay 100 % on `F.Cu` (`69.20/69.20 mm` matched total with `1.88 mm` `B.Cu` bridge on `USB_DP_EXT` at `J1`). The 90 × 65 mm outline, `H1–H4` mounting holes, and FeTAp 791-1 `GU` hook switch wiring remain open until matched to the target telephone enclosure.
