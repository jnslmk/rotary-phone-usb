# FeTAp 791-1 fit-check placeholders

Print at 100% in millimetres. Keep the board blanks flat, component blocks up. Use 0.20 mm layers and start with a brim for the tall cell dummy. The seven STLs each contain one closed solid. The [editable SolidCraft document](fetap-fit-placeholders.solidcraft) contains the same parts arranged for inspection.

## USB-only phones

| Print | Fit check |
| --- | --- |
| [Main PCB](main-pcb.stl) | 65 × 48 × 1.6 mm board with the final DOIT module, relay, jack header and other tall top-side parts. Seat it in the [microSD holder](../fetap-compact-microsd-holder.stl). Use the same gauge for both USB-only phones. The J4 and relay blocks give the larger clearance envelope. |
| [TF-01A and latched card](microsd-latched.stl) | Locate the separate coupon under the main PCB with the two pegs up into the PCB and the tab toward the edge. The tab extends about 2.48 mm beyond the board. It represents the card in its latched position. Check straight insertion and eject travel separately. |
| [Rear USB-C pigtail estimate](usb-c-pigtail-estimate.stl) | Ø15 mm flange, Ø11 mm barrel and 18 mm overall depth including a short wire-exit stub. Tape the flange against the rear shell to check the location. Use the actual pigtail to confirm hole size, nut clearance and cable bend. |
| [Lumberg 1503 09 jack](lumberg-1503-09.stl) | For the phone with the 3.5 mm path. Simplified 6 × 6 × 12.6 mm envelope based on the [Lumberg drawing](https://downloads.lumberg.com/datenblaetter/en/1503_09.pdf#page=2). Check the actual jack's nut, solder tails and mated plug before making the opening. |

Use the donor screws and the existing holder to check seating, tie routing, hook and dial travel and shell closure. Align the rear SD coupon using its Ø0.8 mm pegs in the nominal Ø1.0 mm holes. Clear any print flash by hand and use a thin piece of tape to retain the coupon for the test. The clearance blocks use the [native microSD PCBcraft project](../../fetap-battery-split/fetap-s3-main-microsd-review.pc), with nominal or trial heights. Allow additional room for mating plugs, wires, solder tails and smaller parts.

## Optional battery build

| Print | Fit check |
| --- | --- |
| [TPS63070 power PCB](tps63070-power.stl) | 38.3 × 46.5 × 1.6 mm board with blocks for the inductors and near-board wire landings. The [native power board](../../fetap-battery-split/fetap-power-tps63070-2l-review.pc) has no mounting holes. Check the planned insulating retention and harness routing. |
| [Protected 18650 envelope](protected-18650-envelope.stl) | Trial Ø19 × 70 mm cell. Measure the selected protected cell and allow additional space for contacts, wiring, fuse, sensors and retention. |
| [RUN/OFF button estimate](run-off-switch-estimate.stl) | Ø8 mm barrel with a trial Ø10.5 mm head and 22 mm overall depth, including terminals. Verify the selected switch's flange, nut and usable thread against the shell before drilling. |

The USB-C and RUN/OFF bodies use trial dimensions because the suppliers' exact mechanical drawings were unavailable. Use them to check available space before the samples arrive.
