# FeTAp panel harness prototype

The [current build](README.md) uses one external RUN/OFF button, with RESET and BOOT onboard. This guide records the earlier separate-panel prototype.

Select **Split panel harness** in [the microSD main project](fetap-s3-main-microsd-review.pc) for both BOM and pick-and-place export. Verify J12 and J13 are fitted and F1, U2, SW1 and SW2 are omitted. Keep the [split power wiring](README.md) at F1 and U2. Mask the unused switch paste apertures for hand stencilling or have the assembler omit paste there. The **Split battery harness** variant retains the local buttons and omits J13.

## Parts outside the PCB assembly

| Qty | Part | Installation |
| ---: | --- | --- |
| 1 | [Adafruit 6070 microSD panel extender](https://www.adafruit.com/product/6070) | Insert the card-shaped end into J12. Mount the round reader beside USB-C on the rear insert. |
| 1 | [JST SH](https://www.jst-mfg.com/product/pdf/eng/eSH.pdf) SHR-04V-S-B housing with four pre-crimped leads | Mate directly with J13, the 1 mm pitch BM04B-SRSS-TB vertical header on the rear. |
| 2 | [Adafruit 1505 normally open momentary pushbuttons](https://www.adafruit.com/product/1505) | Label RESET and BOOT. Recess in the underside with both actuators clear of the table. |
| 1 set | Heat shrink and insulated cable clamps | Insulate the button terminals and secure the harness to the holder. |

These are prototype selections. Mock up the reader barrel, nut and approximately 18 cm ribbon alongside the USB plug before cutting the insert. Check the actual panel cutouts and depth against the parts. Reserve room for two fingers to hold BOOT and tap RESET while USB is connected.

## Button wiring

Use the revised pin order below. The previous inline cable paired positions 1–2 and 3–4 and is incompatible. Leave all SW1 and SW2 lands bare. J13 sits at (12.2, 3.775) mm on the back. In the PCBcraft bottom view with the microSD opening at the top, pin 1 is the rightmost signal pad. Check pin numbers against the JST drawing and verify continuity before applying power. Wire colours vary.

| J13 pin | Net | Panel contact |
| ---: | --- | --- |
| 1 | RESET_SW | RESET NO |
| 2 | BOOT | BOOT NO |
| 3 | GND | RESET common |
| 4 | GND | BOOT common |

Pair each signal with its own return. Keep both pairs away from bell wiring and the antenna. Neither switch needs a supply wire. Plug in before seating the board and leave slack for removal. Check the rear holder rail, mated height, cable bend and base clearance with the real connector. Pull on the housing when unplugging. Verify the J13 land pattern, paste, pin 1 and bottom-side placement rotation against the actual part before ordering.

## Card routing and bring-up

Feed the ribbon through the [holder opening](../fit-models/fetap-compact-microsd-holder.stl) at the 48 mm edge. Allow a gentle bend and clamp the ribbon clear of the push-eject socket. Check that closing the case cannot unlatch the insert or pinch the flex. Keep it away from the converters and bell leads. Leave J12's card-detect contacts unused. Treat the external card as removable only with power off until firmware supports safe unmount and reinitialization.

1. With the harness unplugged, verify both buttons are open at rest. RESET closes only 1–3 and BOOT only 2–4. Check both together.
2. Connect the harness and verify normal startup, RESET, and USB recovery by holding BOOT, tapping RESET and releasing BOOT. Reset again to return to normal operation.
3. Start SPI at 400 kHz for initialization. Try 1 MHz for transfers first. Compare file checksums and card supply voltage at the remote end against a directly inserted card. Increase speed only after testing sustained recording and playback with Wi-Fi and ringing active. Check for false resets, audio interference and failed writes. Test panel ESD immunity before release.

Closed-shell fit, cable retention, switch operation and SD performance still need a physical prototype.
