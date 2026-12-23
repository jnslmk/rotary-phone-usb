"""Component-side clearance estimates in trial-5 coordinates (millimetres)."""

# Photo envelopes registered to the two 43.2 mm pitch mounting bosses.
# These intentionally include space beyond the visible plastic.
GU_FIXED = {
    "mechanism": (69, 0, 112, 43),
    "left_ear": (60, 13, 74, 28),
    "right_ear": (103, 13, 118, 28),
}
ARM = (37, 24, 141, 43)
RELEASED = 5
PRESSED = 11
MARGIN = 1
# Provisional placement limit for the low shell, not a measured shell height.
UPPER_LIMIT = 3.2


def overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def conflicts(boxes, parts):
    """Use complete footprint bounds including pads, not just component origins."""
    for ref, _, _, footprint, _ in parts:
        bounds = boxes[ref]
        for name, fixed in GU_FIXED.items():
            if overlaps(bounds, fixed):
                yield f"{ref} overlaps {name}"
        if ref.startswith("TP"):
            height = 0
        else:
            style, height = BODY[footprint]
            if style == "header":
                height += 6  # exposed pin above the insulator
        if bounds[1] < 41 and height > UPPER_LIMIT:
            yield f"{ref} too tall for upper shell"
        if overlaps(bounds, ARM) and (ref.startswith(("TP", "J")) or height > RELEASED - MARGIN):
            yield f"{ref} obstructs hanger travel or access"


# footprint -> (style, body height mm)
BODY = {
    "R0402": ("res", 0.35), "R0603": ("res", 0.45), "R1206": ("res", 0.55),
    "C0402": ("cap", 0.5), "C0603": ("cap", 0.8), "C0805": ("cap", 1.25),
    "L0603": ("ind", 0.8), "F1206": ("ptc", 0.85), "LED0805-R-RD": ("led", 0.8),
    "SOD-123F_L2.7-W1.6-LS3.8-RD": ("diode", 1.0),
    "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR": ("ic", 1.0), "SOT-23-6_L2.9-W1.6-P0.95-LS2.8-BL": ("ic", 1.1),
    "SOT-25-5_L2.9-W1.6-P0.95-LS2.8-BL": ("ic", 1.1), "WQFN-20_L3.0-W3.0-P0.40-BL-EP1.7": ("qfn", 0.75),
    "WIRELM-SMD_ESP32-S3-WROOM-1": ("module", 3.1), "B6B-PH-K-S": ("xh", 6.0),
    "RELAY-SMD_G6K-2F-X-XX": ("relay", 5.2), "SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5": ("switch", 1.5),
    "HDR-TH_3P-P2.54-V-M-1": ("header", 2.5), "HDR-TH_6P-P2.54-V-M": ("header", 2.5),
    "CONN-TH_B2B-XH-A-LF-SN": ("xh", 7.0), "CONN-TH_B4B-XH-A-LF-SN": ("xh", 7.0),
    "CONN-TH_6P-P2.50_B6B-XH-A-LF-SN": ("xh", 7.0),
    # Bell driver
    "C1206": ("cap", 1.6), "SOT-23-6_L2.9-W1.6-P0.95-LS2.8-BR": ("ic", 1.1),
    "QFN-6_L2.0-W2.0-P0.65-TL-EP": ("qfn", 0.8), "SO-8_L4.9-W3.9-P1.27-LS6.0-BL-EP": ("ic", 1.6),
    "IND-SMD_L4.0-W4.0": ("ind", 3.0), "SOD-123_L2.7-W1.6-LS3.7-RD-1": ("diode", 1.1),
    "SOD-123FL_L2.8-W1.8-LS3.8-RD": ("diode", 1.1), "SOD-523_L1.2-W0.8-LS1.6-BI": ("diode", 0.7),
    "SMA_L4.3-W2.6-LS5.2-RD": ("diode", 2.3), "SMA_L4.4-W2.6-LS5.0-BI": ("diode", 2.3),
}
