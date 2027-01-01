# FeTAp 791-1 PCB pre-order checklist

Record the result, measured value or evidence link, and initials for each applicable check. Close the donor fit, bell and CAM checks before releasing the order.

## 1. Lock the build and dry-fit the donor phone

- [ ] Record the board revision and choose the stepped REV A or the 65 × 48 mm compact board. Record the exact U3 part number, antenna, and assembly scope.
- [ ] Print the matching [fit models](../hardware/fit-models/README.md) at 100% in millimetres. Measure the board gauge before fitting it.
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

## 3. Approve fabrication and assembly

- [ ] Refill the zones and check ERC, DRC and connectivity on the selected revision. Record the report and disposition any remaining findings.
- [ ] Review the matching Gerbers and plated/non-plated drills in CAM. Verify measured board dimensions, outline and any slots, every copper layer (four on the main board, two on the selected split power board), solder mask, via coverage, exposed-pad paste apertures and legible pin-1/polarity marks.
- [ ] For PCBA, match every fitted reference across the BOM and placement file. Verify `SW1/SW2` contact orientation, `D1/D3/D4/D14` polarity, `K1` coil orientation, IC pin 1 and keyed headers in the vendor preview. Confirm the hand-fit parts, DNPs, part availability, and any rail and stencil requirements. [REV A assembly checks](../README.md#jlcpcb-checks-before-ordering)
- [ ] For the microSD main board, check `J12` side, rotation, card mouth direction (toward the y = 48 mm edge) and both Ø1.0 mm non-plated peg holes in the vendor preview and drill files. Compare the TF-01A land pattern with a sample part. Confirm C91145 stock.
- [ ] Record the approved archive and BOM/placement revisions, order quantity, assembly scope and delivered total. Approve production against these exact files.

## First assembled unit

Record results before ordering a larger run.

- [ ] Verify USB enumeration and recovery in both plug orientations.
- [ ] Verify hook and dial events, handset audio and powered/unpowered jack behavior.
- [ ] Repeat the bell scope captures.
- [ ] Check closed-case Wi-Fi and audio noise.
- [ ] Measure regulator, module, boost and bridge temperatures during representative use.

For the microSD main board:

- [ ] Inspect the `J12` solder joints, including pads 1–8, the shell lands and the seating of both pegs.
- [ ] Insert, latch and eject a card repeatedly in the installed holder. Check that the shell closes without pressing on the socket or the card.
- [ ] With firmware support, write and read back files and compare checksums. Start SPI at 400 kHz and raise the clock only after error-free transfers with Wi-Fi and ringing active.
- [ ] Record and play back audio during card reads and writes, and listen for noise. `MIC_P` runs under the socket body.
- [ ] Check for resets or failed writes during card writes with ringing near the loaded battery cutoff.
