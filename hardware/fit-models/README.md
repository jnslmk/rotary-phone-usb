# FeTAp 791-1 printable fit models

Print the model for the PCB you intend to order. The [pre-order checklist](../../docs/pcb-preorder-checklist.md) covers the phone and bench checks.

| Print | Fit check |
| --- | --- |
| [Compact holder](fetap-compact-holder.stl) | Trial GU plate and open PCB frame. Flip it after printing so the original flat print-bed face faces the components. Use the donor screws and check alignment, pin clearance and screw engagement. |
| [Compact microSD holder](fetap-compact-microsd-holder.stl) | Trial holder for the rear microSD candidate. The opening at the y = 48 mm board edge spans x = 38–58 mm and clears the TF-01A card path below the seating plane. Check push-to-eject travel and finger access with the actual socket and donor shell. |
| [Compact WROOM gauge](fetap-compact-wroom-gauge.stl) | 65 × 48 × 1.6 mm board blank with raised clearance blocks for the WROOM module, connectors and other taller parts. Use in the compact holder with the blocks facing up. |
| [Compact DOIT gauge](fetap-compact-doit-gauge.stl) | Same board and blocks, with the shorter cabled-antenna DOIT ESPS3-32E body. The split main board now uses a 25.5 mm module, so check it with the WROOM gauge. |
| [Stepped REV A outline gauge](fetap-rev-a-outline-gauge.stl) | 132.5 × 82 × 1.6 mm overall. Check the footprint, mounting holes, GU pin holes and tab slot. Place the GU shelf at the rear and the gongs on the right. Mock up component heights separately. |

STLs use millimetres. Print at 100% without mirroring and verify the dimensions with calipers. For the holder, start with 0.20 mm layers and inspect the support ledges and tie tunnels in the slicer. Keep supports clear of the tunnels or remove them before fitting. The compact board and GU plate share the same seating plane.

The compact clearance blocks use footprint courtyards and nominal heights. They omit parts below 1.5 mm, mated plugs, cable bends, solder-pin protrusion, and solder standoff. Use the actual mating parts to mark and check those spaces. The donor boss and GU positions are trial dimensions that need confirmation on the phone.

## Regenerate

From the repository root, run `uv run --with manifold3d==4.0.0 --with numpy==2.5.5 --with trimesh==5.2.6 python hardware/fit-models/generate.py`. The generator checks each solid and tests the compact gauges against the holder at the shared seating plane.

[compact-placement.json](compact-placement.json) records the modeled part origins and rotations from the routed 65 × 48 mm KiCad trial, in board-local millimetres. Update it if that layout moves. The stepped gauge reuses the tracked REV A geometry in [fetap_fit.py](../fetap_fit.py).
