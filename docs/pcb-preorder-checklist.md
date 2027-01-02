# FeTAp 791-1 PCB pre-order checklist

Record the result, measured value or evidence link, and initials for each applicable check. Close the donor fit, bell and CAM checks before releasing the order.

## 1. Lock the build and dry-fit the donor phone

- [ ] Record the board revision and choose the stepped REV A or the 65 × 48 mm compact board. Record the exact U3 part number, antenna, and assembly scope.
- [ ] For the compact main board, print the [fit models](../hardware/fit-models/README.md) at 100% in millimetres and measure the gauge before fitting it.
- [ ] Fit the gauge in the actual base. Check screw engagement, boss heights, the cradle switch pin pattern and underside solder-pin clearance. For stepped REV A, check all three mounting holes and the tab slot. For the compact holder, verify the support ledges, tie routing, and GU retention.
- [ ] Close the shell using the actual plugs, wires and strain relief. Check lid and dial clearance, full hook travel with the handset on and off, free bell motion, rear USB plug access, and cable reach and bend radius before cutting the shell.
- [ ] Check the module antenna’s clearance from metal and harnesses. Check the exact land pattern and placement origin against copper, mask and paste. The split main board’s ESPS3-32-N16R8 placement follows JLCPCB’s footprint origin, which is not the body center; confirm it in the placement preview. For a cabled-antenna module, also dry-fit the RF plug, cable and radiator. [Espressif layout guidance](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html)
- [ ] For the microSD main board, print the [microSD holder](../hardware/fit-models/fetap-compact-microsd-holder.stl) and dry-fit a sample TF-01A socket with a card. Check straight insertion, full push-to-eject travel and finger access in the closed-down holder and base. The manufacturer drawing omits the ejected card position.
- [ ] Check floor clearance below the TF-01A. The socket is up to 1.90 mm tall, so its shell sits about 0.3 mm below the 1.6 mm seating ledges.
- [ ] Meter the isolated GU dry contact and record its sense in both hook positions. Verify dial pulse and off-normal pairs, mic capsule type and bias selection, and switched TRS wiring. Meter USB VBUS, GND, D+, D− and both CC resistances against a breakout before applying power. [Wiring and fit reference](../README.md)

## 2. Prove the bell and power budget on the bench

- [ ] Disconnect the donor ringer from the stock circuit. Identify the two outer leads of the series coils and record DC resistance. The [bell design](../README.md#bell-ringer) uses about 1.64 kΩ as a reference. Check the clapper’s free travel and leave any centre tap isolated.
- [ ] Use a current-limited bench H-bridge to drive the mounted bell at the planned ±28.3 V (56.6 Vpp). Start at 25 Hz and sweep down to 10 Hz. Record the voltage and frequency that reliably start both gongs from rest and sound right with the shell closed. Repeat at the intended ring cadence, starting with 1 s on and 4 s off.
- [ ] Repeat with a representative 5 V-powered boost and bridge. Capture `VBELL`, `BST_SW`, 5 V current and `BELL_FAULT` at startup, polarity reversal and shutdown. Use a differential probe across the coil or measure both bridge outputs relative to circuit ground and subtract them. Check for supply droop, faults and margin below the TPS61170’s 40 V switch limit. D4’s breakdown range is 33.3–36.8 V and its specified clamp is 48.4 V at rated pulse current. Record the actual transient. [D4 specification](https://www.lcsc.com/product-detail/C113965.html) · [TPS61170 datasheet](https://www.ti.com/lit/ds/symlink/tps61170.pdf)
- [ ] Check peak current and voltage droop on the intended USB source with representative ESP32 startup and Wi-Fi load, including during ringing. REV A estimates about 500 mA at the coincident peak. Verify the chosen module’s startup separately, especially with DOIT. Confirm reset and bootloader entry leave the bell quiet.

## Battery builds: check the cell's charge temperature limit

**Chosen build:** keep the second temperature window (U15, U16, R78–R83) and the B3435 sensors, and use any common protected cell rated for charging to at least 45 °C.

Do this before you buy cells. The other rows of the table apply only if you later leave the window off the [power board](../hardware/fetap-battery-split/README.md#charging-and-usb-on-the-power-board). USB-only builds skip this section.

- [ ] Record the exact cell model, its protection circuit, the datasheet revision and the **charge** temperature range. The discharge range is higher and does not count.
- [ ] Match the charge range to the board you build:

| Power board | Charging allowed, by calculation | Cell must be rated for charging to |
| --- | --- | --- |
| Second window fitted (U15, U16, R78–R83) | about 6–42 °C | at least 45 °C |
| Second window left off, **B3950** sensor on J10.3 | about 3.5–47 °C, hot end 44–51 °C with charger tolerance | at least 55 °C |
| Second window left off, B3435 sensor on J10.3 | about 0–51 °C, hot end 47–55 °C with charger tolerance | 60 °C |

- [ ] Check that the cell allows charging down to 0 °C. Without the window, a B3435 sensor can let the charger run down to about −1 °C. A B3950 sensor stops at about 2–5 °C.
- [ ] For a protected cell, check the rating of the finished cell as sold, not only of the bare cell inside it.
- [ ] Put the 10 kΩ sensor in contact with the cell. Without the window, use a B3950 part on J10.3, such as MF52B 103F3950 ([LCSC C394021](https://www.lcsc.com/product-detail/C394021.html)), in place of the B3435 part in the BOM.
- [ ] Bench test the cutoff without heating a cell. Connect a battery emulator to the pack terminals and watch the charge current. Replace one sensor with a variable resistor, hold the other input at 10 kΩ, and record where charging stops. On J10.4 (the window), expect about 5.3 kΩ at the hot end and 22 kΩ at the cold end. On J10.3 (the charger), expect about 4.0 kΩ (3.5–4.6 kΩ) and 28 kΩ.

### What cells are usually rated for

0–45 °C is the common rating. None of the five datasheets checked on 2027-01-02 says 55 °C. This is a small sample of bare cells, not a market survey.

| Cell | Charge range | Datasheet |
| --- | --- | --- |
| Samsung INR18650-35E | 0–45 °C, cell surface | [PDF](https://cdn.shopify.com/s/files/1/0613/3327/4870/files/35eDatasheet.pdf) |
| Panasonic NCR18650B | 0–45 °C | [PDF](https://files.batteryjunction.com/frontend/files/Panasonic-NCR18650B.pdf) |
| LG INR18650 MJ1 | 0–45 °C | [PDF](https://cdn-reichelt.de/documents/datenblatt/D500/LG18650MJ1_DS-EN.pdf) |
| Samsung INR18650-30Q | 0–50 °C, cell surface | [PDF](https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/196/samsung_5F00_30q_5F00_data_5F00_sheet.pdf) |
| Molicel INR-18650-P28A (unprotected) | 0–60 °C | [PDF](https://www.nkon.nl/amfile/file/download/file/121/product/3518) |

The build needs a protected cell. The 60 °C cell in this table is unprotected, so it would need its own protection circuit.

## 3. Approve fabrication and assembly

- [ ] Refill the zones and check ERC, DRC and connectivity on the selected revision. Record the report and disposition any remaining findings.
- [ ] Review the matching Gerbers and plated/non-plated drills in CAM. Verify measured board dimensions, outline and any slots, every copper layer (four on the main board, two on the selected split power board), solder mask, via coverage, exposed-pad paste apertures and legible pin-1/polarity marks.
- [ ] For PCBA, match every fitted reference across the BOM and placement file. Verify `SW1/SW2` contact orientation, `D1/D3/D4/D14` polarity, `K1` coil orientation, IC pin 1 and keyed headers in the vendor preview. Confirm the hand-fit parts, DNPs, part availability, and any rail and stencil requirements. [REV A assembly checks](../README.md#jlcpcb-checks-before-ordering)
- [ ] For the microSD main board, check `J12` side, rotation, card mouth direction (toward the y = 48 mm edge) and both Ø1.0 mm non-plated peg holes in the vendor preview and drill files. Compare the TF-01A land pattern with a sample part. Confirm C91145 stock.
- [ ] To ship the LCSC parts with the JLCPCB boards, have LCSC support confirm the combined shipment and its cost to Germany **before paying for either order**. The JLCPCB order must go to LCSC's Hong Kong address, which cannot be changed after checkout. [LCSC process](https://www.lcsc.com/faqs/notice/combine-lcsc-jlcpcb-orders) · [two-phone order](fetap-bom/README.md#two-phone-usb-only-order)
- [ ] Record the approved archive and BOM/placement revisions, order quantity, assembly scope and delivered total. Approve production against these exact files.

## First assembled unit

Record results before ordering a larger run.

- [ ] Verify USB enumeration and recovery in both plug orientations.
- [ ] Verify hook and dial events, handset audio and powered/unpowered jack behavior.
- [ ] Repeat the bell scope captures.
- [ ] Check closed-case Wi-Fi and audio noise.
- [ ] Measure regulator, module, boost and bridge temperatures during representative use.

For the battery build, use a battery emulator and a USB current meter. See [charging and USB](../hardware/fetap-battery-split/README.md#charging-and-usb-on-the-power-board).

- [ ] Plug in USB with the phone switched off. Confirm that it charges and draws no more than 500 mA.
- [ ] Repeat with the emulator below the cutoff voltage, as an empty battery. Confirm that charging starts.
- [ ] Hold `USB_SUSPEND` (TP16) at 3.3 V. Confirm that charging stops and the board draws less than 2.5 mA from USB. About 1.3–1.4 mA is expected.
- [ ] With the phone on, confirm that `IO42` is high with USB plugged in and low without it, and that the gauge answers at `0x36`.

For the microSD main board:

- [ ] Inspect the `J12` solder joints, including pads 1–8, the shell lands and the seating of both pegs.
- [ ] Insert, latch and eject a card repeatedly in the installed holder. Check that the shell closes without pressing on the socket or the card.
- [ ] With firmware support, write and read back files and compare checksums. Start SPI at 400 kHz and raise the clock only after error-free transfers with Wi-Fi and ringing active.
- [ ] Record and play back audio during card reads and writes, and listen for noise. `MIC_P` runs under the socket body.
- [ ] Check for resets or failed writes with ringing near the loaded battery cutoff, with firmware [pausing card writes while the bell rings](../README.md#bell-ringer). To stress-test overlapping writes and ringing, disable the pause and use a supply rated for at least 1 A, not a USB 2.0 port.
