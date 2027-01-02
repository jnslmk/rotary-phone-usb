# FeTAp 791-1 printable fit models

Use the [main PCB and part placeholders](placeholders/README.md) for the current 65 × 48 mm compact board. The same main PCB gauge serves both USB-only phones. The [pre-order checklist](../../docs/pcb-preorder-checklist.md) covers the phone and bench checks.

Print the [microSD holder](fetap-compact-microsd-holder.stl) at 100% in millimetres, without mirroring. After printing, flip it so the original print-bed face faces the components. Use the donor screws and check alignment, pin clearance and screw engagement. Start with 0.20 mm layers and keep supports clear of the tie tunnels. The compact PCB and GU plate share the same seating plane.

The opening at the y = 48 mm board edge spans x = 38–58 mm and clears the TF-01A card path below the seating plane. Check push-to-eject travel and finger access with the actual socket and donor shell. Confirm the trial boss and GU positions on the phone.

## Regenerate the holder

From the repository root, run `uv run --with manifold3d==4.0.0 --with numpy==2.5.5 --with trimesh==5.2.6 python hardware/fit-models/generate.py`. The generator checks that the holder is a single closed solid and clears the nominal microSD socket and card path.
