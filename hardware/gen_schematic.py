#!/usr/bin/env python3
"""Generate the rotary-phone controller schematic as KiCad 8 files.

The design lives in the tables below (symbols, parts, nets). Every pin gets a
short wire stub ending in a net label or power symbol, so connectivity is
defined by net names only. Output goes to kicad-src/; import it into PCBcraft
with:  pcbcraft-cli import-kicad kicad-src/rotary-phone.kicad_sch <dest>
"""
import os
import uuid as _uuid

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kicad-src")
PROJECT = "rotary-phone"
NS = _uuid.UUID("6f1c2a52-6a8e-4d8e-9b1c-7e0b6f3d2a11")
G = 2.54
POWER_NETS = {"GND", "+5V", "+3V3", "+3V3A"}


def uid(*parts):
    return str(_uuid.uuid5(NS, "/".join(map(str, parts))))


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


# ---------------------------------------------------------------- symbols --
# Box symbols: pins listed as (number, name, type) per side.
# Two-pin symbols are drawn vertically: pin 1 on top, pin 2 at the bottom.
def box(name, ref, left, right, width=15.24):
    return {"kind": "box", "name": name, "ref": ref, "left": left, "right": right, "width": width}


def two(name, ref, n1="", n2="", t="passive"):
    return {"kind": "two", "name": name, "ref": ref, "pins": [("1", n1, t), ("2", n2, t)]}


P, IN, OUT_PIN, B, W, NC = "passive", "input", "output", "bidirectional", "power_in", "no_connect"

SYMBOLS = {
    "R": two("R", "R"),
    "C": two("C", "C"),
    "FB": two("FerriteBead", "FB"),
    "F": two("Polyfuse", "F"),
    "D": two("D", "D", "K", "A"),
    "LED": two("LED", "D", "A", "K"),  # KT-0805G: pad 1 anode, pad 2 cathode
    "SW": two("SW_Push", "SW"),
    "L": two("L", "L"),
    "SCHOTTKY": two("D_Schottky", "D", "K", "A"),
    "TVS": two("D_TVS", "D", "K", "A"),
    "TVS_BI": two("D_TVS_Bidir", "D"),
    "TP": box("TestPoint", "TP", [("1", "1", P)], [], width=5.08),
    "NMOS": box("NMOS_GSD", "Q", [("1", "G", IN), ("2", "S", P)], [("3", "D", P)], width=7.62),
    "BAV99": box("BAV99", "D", [("1", "A1", P), ("2", "K2", P)], [("3", "IO", P)], width=7.62),
    "CONN2": box("Conn_1x02", "J", [(str(i), f"P{i}", P) for i in range(1, 3)], [], width=5.08),
    "CONN3": box("Conn_1x03", "J", [(str(i), f"P{i}", P) for i in range(1, 4)], [], width=5.08),
    "CONN4": box("Conn_1x04", "J", [(str(i), f"P{i}", P) for i in range(1, 5)], [], width=5.08),
    "CONN6": box("Conn_1x06", "J", [(str(i), f"P{i}", P) for i in range(1, 7)], [], width=5.08),
    "USBC": box(
        "USB_C_Receptacle_USB2.0_16P", "J",
        [("A4B9", "VBUS", W), ("B4A9", "VBUS", W),
         ("A5", "CC1", B), ("B5", "CC2", B), ("A6", "D+", B), ("B6", "D+", B),
         ("A7", "D-", B), ("B7", "D-", B), ("A8", "SBU1", B), ("B8", "SBU2", B)],
        [("A1B12", "GND", W), ("B1A12", "GND", W), ("S1", "SHIELD", P)],
        width=17.78),
    "USBLC6": box("USBLC6-2SC6", "U",
                  [("1", "IO1", P), ("6", "IO1", P), ("3", "IO2", P), ("4", "IO2", P)],
                  [("5", "VBUS", W), ("2", "GND", W)], width=12.7),
    "AP2112K": box("AP2112K-3.3", "U", [("1", "VIN", W), ("3", "EN", IN), ("2", "GND", W)],
                   [("5", "VOUT", "power_out"), ("4", "NC", NC)], width=12.7),
    "TPS2553": box("TPS2553", "U", [("1", "IN", W), ("3", "EN", IN), ("5", "ILIM", P)],
                   [("6", "OUT", "power_out"), ("4", "~FAULT", OUT_PIN), ("2", "GND", W)], width=12.7),
    "TPS61170": box("TPS61170", "U", [("6", "VIN", W), ("5", "CTRL", IN), ("2", "COMP", P)],
                    [("4", "SW", P), ("1", "FB", IN), ("3", "GND", W), ("7", "EP", W)], width=12.7),
    "DRV8871": box("DRV8871", "U", [("5", "VM", W), ("3", "IN1", IN), ("2", "IN2", IN), ("4", "ILIM", P)],
                   [("6", "OUT1", OUT_PIN), ("8", "OUT2", OUT_PIN), ("1", "GND", W), ("7", "PGND", W), ("9", "EP", W)],
                   width=12.7),
    "G6K2": box("Relay_DPDT", "K",
                [("1", "COIL+", P), ("8", "COIL-", P)],
                [("3", "COM1", P), ("2", "NC1", P), ("4", "NO1", P),
                 ("6", "COM2", P), ("7", "NC2", P), ("5", "NO2", P)], width=12.7),
    "ES8311": box("ES8311", "U",
                  [("1", "CCLK", IN), ("19", "CDATA", B), ("20", "CE", IN), ("2", "MCLK", IN),
                   ("6", "SCLK", B), ("8", "LRCK", B), ("9", "DSDIN", IN), ("7", "ASDOUT", OUT_PIN),
                   ("3", "PVDD", W), ("4", "DVDD", W), ("11", "AVDD", W)],
                  [("18", "MIC1P", IN), ("17", "MIC1N", IN), ("12", "OUTP", OUT_PIN), ("13", "OUTN", OUT_PIN),
                   ("16", "VMID", P), ("15", "ADCVREF", P), ("14", "DACVREF", P),
                   ("5", "DGND", W), ("10", "AGND", W), ("21", "EP", W)], width=20.32),
    "WROOM": box("ESP32-S3-WROOM-1", "U",
                 [("2", "3V3", W), ("3", "EN", IN), ("27", "IO0", B), ("39", "IO1", B), ("38", "IO2", B),
                  ("15", "IO3", B), ("4", "IO4", B), ("5", "IO5", B), ("6", "IO6", B), ("7", "IO7", B),
                  ("12", "IO8", B), ("17", "IO9", B), ("18", "IO10", B), ("19", "IO11", B),
                  ("20", "IO12", B), ("21", "IO13", B), ("22", "IO14", B), ("8", "IO15", B),
                  ("9", "IO16", B), ("10", "IO17", B), ("11", "IO18", B)],
                 [("13", "IO19/D-", B), ("14", "IO20/D+", B), ("23", "IO21", B), ("28", "IO35", B),
                  ("29", "IO36", B), ("30", "IO37", B), ("31", "IO38", B), ("32", "IO39", B),
                  ("33", "IO40", B), ("34", "IO41", B), ("35", "IO42", B), ("37", "TXD0", B),
                  ("36", "RXD0", B), ("26", "IO45", B), ("16", "IO46", B), ("24", "IO47", B),
                  ("25", "IO48", B), ("1", "GND", W), ("40", "GND", W), ("41", "GND", W)],
                 width=25.4),
}

# ------------------------------------------------------------------ parts --
# (symbol, value, footprint, mpn, {pin: net or None for no-connect}[, ref])
SHEETS = [
    ("power", "USB-C & power", [
        ("USBC", "USB-C", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", "HRO TYPE-C-31-M-12",
         {"A4B9": "VBUS", "B4A9": "VBUS", "A5": "CC1", "B5": "CC2",
          "A6": "USB_DP_EXT", "B6": "USB_DP_EXT", "A7": "USB_DN_EXT", "B7": "USB_DN_EXT", "A8": None, "B8": None,
          "A1B12": "GND", "B1A12": "GND", "S1": "GND"}, "J1"),
        ("R", "5.1k", "R_0402", "", {"1": "CC1", "2": "GND"}, "R1"),
        ("R", "5.1k", "R_0402", "", {"1": "CC2", "2": "GND"}, "R2"),
        ("USBLC6", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6", "USBLC6-2SC6",
         {"1": "USB_DN_EXT", "6": "USB_DN", "3": "USB_DP_EXT", "4": "USB_DP", "5": "VBUS", "2": "GND"}, "U1"),
        ("C", "100n", "C_0402", "", {"1": "VBUS", "2": "GND"}, "C36"),
        ("F", "PTC 1A hold", "Fuse:Fuse_1206_3216Metric", "nSMD100-16V", {"1": "VBUS", "2": "+5V"}, "F1"),
        # 5 V unidirectional power TVS immediately after PTC F1: clamps hot-plug spikes before AP2112K/TPS2553
        # and trips F1 on sustained overvoltage from a faulty charger.
        ("TVS", "SMF5.0A", "Diode_SMD:D_SOD-123FL", "SMF5.0A", {"1": "+5V", "2": "GND"}, "D14"),
        ("C", "4.7u 25V", "C_0805", "CL21A475KAQNNNE", {"1": "+5V", "2": "GND"}, "C2"),
        ("C", "100n", "C_0402", "", {"1": "+5V", "2": "GND"}, "C3"),
        ("AP2112K", "AP2112K-3.3", "Package_TO_SOT_SMD:SOT-23-5", "AP2112K-3.3TRG1",
         {"1": "+5V", "3": "+5V", "2": "GND", "5": "+3V3", "4": None}, "U2"),
        ("C", "10u", "C_0805", "", {"1": "+3V3", "2": "GND"}, "C4"),
        ("C", "100n", "C_0402", "", {"1": "+3V3", "2": "GND"}, "C6"),
        ("FB", "600R@100MHz", "Inductor_SMD:L_0603_1608Metric", "", {"1": "+3V3", "2": "+3V3A"}, "FB1"),
        ("C", "10u", "C_0805", "", {"1": "+3V3A", "2": "GND"}, "C7"),
        ("C", "100n", "C_0402", "", {"1": "+3V3A", "2": "GND"}, "C8"),
    ]),
    ("mcu", "ESP32-S3", [
        ("WROOM", "ESP32-S3-WROOM-1-N16R8", "RF_Module:ESP32-S3-WROOM-1", "ESP32-S3-WROOM-1-N16R8",
         {"2": "+3V3", "3": "EN", "27": "BOOT", "39": None, "38": None, "15": None,
          "4": "I2S_MCLK_ESP", "5": "I2S_BCLK", "6": "I2S_LRCK", "7": "I2S_DOUT", "12": "I2C_SDA",
          "17": "I2C_SCL", "18": "HOOK", "19": "DIAL_NSI", "20": "DIAL_NSA", "21": None,
          "22": "AUX_KEY", "8": "I2S_DIN", "9": "JACK_DET", "10": "RELAY_EN", "11": None,
          "13": "USB_DN_ESP", "14": "USB_DP_ESP", "23": "LED_STATUS", "28": None, "29": None, "30": None,
          "31": "BELL_EN", "32": "BELL_IN1", "33": "BELL_IN2", "34": "BELL_FAULT", "35": "EXP_IO42",
          "37": "UART_TX_ESP", "36": "UART_RX", "26": None, "16": None, "24": None, "25": None,
          "1": "GND", "40": "GND", "41": "GND"}, "U3"),
        ("C", "10u", "C_0805", "", {"1": "+3V3", "2": "GND"}, "C9"),
        ("C", "100n", "C_0402", "", {"1": "+3V3", "2": "GND"}, "C10"),
        ("R", "10k", "R_0402", "", {"1": "+3V3", "2": "EN"}, "R4"),
        ("C", "1u", "C_0402", "", {"1": "EN", "2": "GND"}, "C11"),
        ("R", "100R", "R_0402", "", {"1": "EN", "2": "RESET_SW"}, "R55"),
        ("SW", "RESET", "TS-1187A", "", {"1": "RESET_SW", "2": "GND"}, "SW1"),
        ("R", "10k", "R_0402", "", {"1": "+3V3", "2": "BOOT"}, "R5"),
        ("SW", "BOOT", "TS-1187A", "", {"1": "BOOT", "2": "GND"}, "SW2"),
        ("R", "330R", "R_0402", "0402WGF3300TCE", {"1": "LED_STATUS", "2": "LED_A"}, "R6"),
        ("LED", "green", "LED_0805", "", {"1": "LED_A", "2": "GND"}, "D1"),
        ("CONN3", "UART", "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical", "",
         {"1": "GND", "2": "UART_TX", "3": "UART_RX"}, "J2"),
        ("R", "100R", "R_0402", "", {"1": "UART_TX_ESP", "2": "UART_TX"}, "R54"),
        ("CONN6", "EXPANSION", "Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical", "",
         {"1": "+5V", "2": "+3V3", "3": "GND", "4": "I2C_SDA_EXT", "5": "I2C_SCL_EXT", "6": "EXP_IO42_EXT"}, "J3"),
        ("USBLC6", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6", "USBLC6-2SC6",
         {"1": "I2C_SDA_EXT", "6": "I2C_SDA", "3": "I2C_SCL_EXT", "4": "I2C_SCL", "5": "+3V3", "2": "GND"}, "U10"),
        ("C", "100n", "C_0402", "", {"1": "+3V3", "2": "GND"}, "C43"),
        ("BAV99", "BAV99", "Package_TO_SOT_SMD:SOT-23", "BAV99,215",
         {"1": "GND", "2": "+3V3", "3": "EXP_IO42_EXT"}, "D8"),
        ("R", "100R", "R_0402", "", {"1": "EXP_IO42_EXT", "2": "EXP_IO42"}, "R53"),
    ]),
    ("audio", "Codec, mic, earpiece driver", [
        ("ES8311", "ES8311", "Package_DFN_QFN:QFN-20-1EP_3x3mm_P0.4mm_EP1.65x1.65mm", "ES8311",
         {"1": "I2C_SCL", "19": "I2C_SDA", "20": "GND", "2": "I2S_MCLK", "6": "I2S_BCLK",
          "8": "I2S_LRCK", "9": "I2S_DOUT", "7": "I2S_DIN", "3": "+3V3", "4": "+3V3", "11": "+3V3A",
          "18": "CODEC_MICP", "17": "CODEC_MICN", "12": "CODEC_OUTP", "13": "CODEC_OUTN",
          "16": "VMID", "15": "ADCVREF", "14": "DACVREF", "5": "GND", "10": "GND", "21": "GND"}, "U4"),
        ("C", "100n", "C_0402", "", {"1": "+3V3", "2": "GND"}, "C12"),
        ("C", "100n", "C_0402", "", {"1": "+3V3", "2": "GND"}, "C13"),
        ("C", "10u", "C_0603", "", {"1": "+3V3", "2": "GND"}, "C14"),
        ("C", "100n", "C_0402", "", {"1": "+3V3A", "2": "GND"}, "C15"),
        ("C", "10u", "C_0603", "", {"1": "+3V3A", "2": "GND"}, "C16"),
        ("C", "1u", "C_0402", "", {"1": "VMID", "2": "GND"}, "C17"),
        ("C", "1u", "C_0402", "", {"1": "ADCVREF", "2": "GND"}, "C18"),
        ("C", "1u", "C_0402", "", {"1": "DACVREF", "2": "GND"}, "C19"),
        ("R", "2.2k", "R_0402", "", {"1": "+3V3", "2": "I2C_SDA"}, "R7"),
        ("R", "2.2k", "R_0402", "", {"1": "+3V3", "2": "I2C_SCL"}, "R8"),
        # Microphone: 2-stage RC electret bias (default) or carbon-capsule bias, chosen by which 0R is fitted.
        ("R", "1k", "R_0402", "", {"1": "+3V3A", "2": "MICB_FILT"}, "R9"),
        ("C", "22u", "C_0805", "", {"1": "MICB_FILT", "2": "GND"}, "C40"),
        ("R", "1.5k", "R_0402", "0402WGF1501TCE", {"1": "MICB_FILT", "2": "MICB_ELECTRET"}, "R48"),
        ("R", "150R 1/4W", "R_1206", "", {"1": "+5V", "2": "MICB_CARBON"}, "R10"),
        ("R", "0R", "R_0402", "", {"1": "MICB_ELECTRET", "2": "MIC_P"}, "R11"),   # electret bias (fitted)
        ("R", "DNP", "R_0402", "", {"1": "MICB_CARBON", "2": "MIC_P"}, "R12"),    # carbon bias: fit 0R, remove the one above
        ("C", "100p", "C_0402", "", {"1": "MIC_P", "2": "GND"}, "C20"),
        ("R", "1k", "R_0402", "", {"1": "MIC_P", "2": "MIC_CLAMP"}, "R49"),
        ("BAV99", "BAV99", "Package_TO_SOT_SMD:SOT-23", "BAV99,215",
         {"1": "GND", "2": "+3V3", "3": "MIC_CLAMP"}, "D7"),
        ("R", "1k", "R_0402", "", {"1": "MIC_CLAMP", "2": "MIC_FLT"}, "R50"),
        ("C", "1u", "C_0402", "", {"1": "MIC_FLT", "2": "CODEC_MICP"}, "C21"),
        ("C", "1u", "C_0402", "", {"1": "MIC_N", "2": "CODEC_MICN"}, "C22"),
        ("R", "0R", "R_0402", "", {"1": "MIC_N", "2": "GND"}, "R13"),
        # Earpiece driver: DC block, post-cap bleeders (anti-pop), and series resistors (tune to earpiece impedance).
        ("C", "22u", "C_0805", "", {"1": "CODEC_OUTP", "2": "OUTP_AC"}, "C23"),
        ("C", "22u", "C_0805", "", {"1": "CODEC_OUTN", "2": "OUTN_AC"}, "C24"),
        ("R", "47k", "R_0402", "0402WGF4702TCE", {"1": "OUTP_AC", "2": "GND"}, "R51"),
        ("R", "47k", "R_0402", "0402WGF4702TCE", {"1": "OUTN_AC", "2": "GND"}, "R52"),
        ("R", "33R", "R_0603", "", {"1": "OUTP_AC", "2": "AMP_P"}, "R14"),
        ("R", "33R", "R_0603", "", {"1": "OUTN_AC", "2": "AMP_N"}, "R15"),
    ]),
    ("switch", "Earpiece relay & 3.5 mm jack", [
        ("G6K2", "G6K-2F-Y DC5", "Relay_SMD:Relay_DPDT_Omron_G6K-2F-Y", "G6K-2F-Y DC5",
         {"1": "+5V", "8": "RELAY_COIL_N", "3": "EAR_A", "2": "JACK_SUM_OUT", "4": "AMP_P",
          "6": "EAR_B", "7": "JACK_SLEEVE", "5": "AMP_N"}, "K1"),
        ("D", "1N4148W", "Diode_SMD:D_SOD-123", "1N4148W", {"1": "+5V", "2": "RELAY_COIL_N"}, "D2"),
        ("NMOS", "AO3400A", "Package_TO_SOT_SMD:SOT-23", "AO3400A",
         {"1": "RELAY_GATE", "2": "GND", "3": "RELAY_COIL_N"}, "Q1"),
        ("R", "10k", "R_0402", "", {"1": "RELAY_EN", "2": "RELAY_GATE"}, "R16"),
        ("R", "100k", "R_0402", "", {"1": "RELAY_GATE", "2": "GND"}, "R17"),
        # Hardware interlock: a plug in the jack forces the relay off (AO3400A + tip-switch clamp/RC filter).
        ("NMOS", "AO3400A", "Package_TO_SOT_SMD:SOT-23", "AO3400A",
         {"1": "JACK_DET_G", "2": "GND", "3": "RELAY_GATE"}, "Q2"),
        ("R", "1k", "R_0402", "", {"1": "JACK_TIP_SW", "2": "JACK_TN"}, "R47"),
        ("BAV99", "BAV99", "Package_TO_SOT_SMD:SOT-23", "BAV99,215",
         {"1": "GND", "2": "+3V3", "3": "JACK_TN"}, "D6"),
        ("R", "47k", "R_0402", "0402WGF4702TCE", {"1": "+3V3", "2": "JACK_TN"}, "R18"),
        ("R", "10k", "R_0402", "", {"1": "JACK_TN", "2": "JACK_DET_G"}, "R19"),
        ("R", "1M", "R_0402", "", {"1": "JACK_DET_G", "2": "GND"}, "R20"),
        ("C", "100n", "C_0402", "", {"1": "JACK_DET_G", "2": "GND"}, "C39"),
        ("R", "10k", "R_0402", "", {"1": "JACK_TN", "2": "JACK_DET"}, "R21"),
        ("C", "100n", "C_0402", "", {"1": "JACK_DET", "2": "GND"}, "C38"),
        ("R", "1k", "R_0402", "", {"1": "JACK_SLEEVE", "2": "GND"}, "R22"),
        # Passive L+R mono sum into the earpiece (works unpowered; 1206 summing resistors + 2.2k DC return).
        ("R", "220R", "R_1206", "1206W4F2200T5E", {"1": "JACK_TIP", "2": "JACK_SUM"}, "R23"),
        ("R", "220R", "R_1206", "1206W4F2200T5E", {"1": "JACK_RING", "2": "JACK_SUM"}, "R24"),
        ("R", "0R", "R_0603", "", {"1": "JACK_SUM", "2": "JACK_SUM_OUT"}, "R25"),
        ("R", "2.2k", "R_0603", "0603WAF2201T5E", {"1": "JACK_SUM_OUT", "2": "JACK_SLEEVE"}, "R26"),
        ("CONN4", "3.5mm JACK", "Connector_JST:JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical", "",
         {"1": "JACK_TIP_EXT", "2": "JACK_RING_EXT", "3": "JACK_SLEEVE_EXT", "4": "JACK_TIP_SW"}, "J4"),
        # Bidirectional 5 V ESD diodes right at J4 (unpowered passive audio safe) + 600R@100MHz RF ferrite beads.
        ("TVS_BI", "LESD5D5.0CT1G", "Diode_SMD:D_SOD-523", "LESD5D5.0CT1G", {"1": "JACK_TIP_EXT", "2": "GND"}, "D9"),
        ("TVS_BI", "LESD5D5.0CT1G", "Diode_SMD:D_SOD-523", "LESD5D5.0CT1G", {"1": "JACK_RING_EXT", "2": "GND"}, "D10"),
        ("TVS_BI", "LESD5D5.0CT1G", "Diode_SMD:D_SOD-523", "LESD5D5.0CT1G", {"1": "JACK_SLEEVE_EXT", "2": "GND"}, "D11"),
        ("FB", "600R@100MHz", "Inductor_SMD:L_0603_1608Metric", "", {"1": "JACK_TIP_EXT", "2": "JACK_TIP"}, "FB4"),
        ("FB", "600R@100MHz", "Inductor_SMD:L_0603_1608Metric", "", {"1": "JACK_RING_EXT", "2": "JACK_RING"}, "FB5"),
        ("FB", "600R@100MHz", "Inductor_SMD:L_0603_1608Metric", "", {"1": "JACK_SLEEVE_EXT", "2": "JACK_SLEEVE"}, "FB6"),
    ]),
    ("phone", "Handset, hook & dial", [
        ("CONN4", "HANDSET", "Connector_JST:JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical", "",
         {"1": "EAR_A_EXT", "2": "EAR_B_EXT", "3": "MIC_P_EXT", "4": "MIC_N_EXT"}, "J5"),
        # Bidirectional 5 V ESD diodes on earpiece pins + 600R@100MHz RF ferrite beads on all four handset cord lines.
        ("TVS_BI", "LESD5D5.0CT1G", "Diode_SMD:D_SOD-523", "LESD5D5.0CT1G", {"1": "EAR_A_EXT", "2": "GND"}, "D12"),
        ("TVS_BI", "LESD5D5.0CT1G", "Diode_SMD:D_SOD-523", "LESD5D5.0CT1G", {"1": "EAR_B_EXT", "2": "GND"}, "D13"),
        ("FB", "600R@100MHz", "Inductor_SMD:L_0603_1608Metric", "", {"1": "EAR_A_EXT", "2": "EAR_A"}, "FB2"),
        ("FB", "600R@100MHz", "Inductor_SMD:L_0603_1608Metric", "", {"1": "EAR_B_EXT", "2": "EAR_B"}, "FB3"),
        ("FB", "600R@100MHz", "Inductor_SMD:L_0603_1608Metric", "", {"1": "MIC_P_EXT", "2": "MIC_P"}, "FB7"),
        ("FB", "600R@100MHz", "Inductor_SMD:L_0603_1608Metric", "", {"1": "MIC_N_EXT", "2": "MIC_N"}, "FB8"),
        ("CONN2", "HOOK", "Connector_JST:JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical", "",
         {"1": "HOOK_EXT", "2": "GND"}, "J6"),
        # FeTAp 791-1 dial (4 wires): nsi and nsr sit in parallel between yellow and green, nsa between
        # white and brown. Each contact pair gets its own ground pin, so no crimp holds two wires.
        ("CONN6", "DIAL", "Connector_JST:JST_XH_B6B-XH-A_1x06_P2.50mm_Vertical", "",
         {"1": "DIAL_NSI_EXT", "2": "GND", "3": "DIAL_NSA_EXT", "4": "GND", "5": "AUX_EXT", "6": "GND"}, "J7"),
        ("USBLC6", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6", "USBLC6-2SC6",
         {"1": "HOOK_EXT", "6": "HOOK_SW", "3": "DIAL_NSI_EXT", "4": "DIAL_NSI_SW", "5": "+3V3", "2": "GND"}, "U8"),
        ("C", "100n", "C_0402", "", {"1": "+3V3", "2": "GND"}, "C41"),
        ("USBLC6", "USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6", "USBLC6-2SC6",
         {"1": "DIAL_NSA_EXT", "6": "DIAL_NSA_SW", "3": "AUX_EXT", "4": "AUX_SW", "5": "+3V3", "2": "GND"}, "U9"),
        ("C", "100n", "C_0402", "", {"1": "+3V3", "2": "GND"}, "C42"),
    ] + [
        part
        for sig, sw, cap, r_pu, r_ser, c_flt in [
            ("HOOK", "HOOK_SW", "10n", "R27", "R28", "C25"),
            ("DIAL_NSI", "DIAL_NSI_SW", "10n", "R29", "R30", "C26"),
            ("DIAL_NSA", "DIAL_NSA_SW", "10n", "R31", "R32", "C27"),
            ("AUX_KEY", "AUX_SW", "10n", "R33", "R34", "C28"),
        ]
        for part in [
            ("R", "2.2k", "R_0402", "", {"1": "+3V3", "2": sw}, r_pu),
            ("R", "1k", "R_0402", "", {"1": sw, "2": sig}, r_ser),
            ("C", cap, "C_0402", "", {"1": sig, "2": "GND"}, c_flt),
        ]
    ]),
    ("iface", "ESP32 interface: series resistors & test points", [
        # USB D-/D+ and codec MCLK: 22R in series, close to the module pins (damping / EMI).
        ("R", "22R", "R_0402", "", {"1": "USB_DN", "2": "USB_DN_ESP"}, "R35"),
        ("R", "22R", "R_0402", "", {"1": "USB_DP", "2": "USB_DP_ESP"}, "R36"),
        ("R", "22R", "R_0402", "", {"1": "I2S_MCLK", "2": "I2S_MCLK_ESP"}, "R37"),
        # Test points (bare pads, not assembled by JLCPCB).
        ("TP", "5V", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "+5V"}, "TP1"),
        ("TP", "3V3", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "+3V3"}, "TP2"),
        ("TP", "3V3A", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "+3V3A"}, "TP3"),
        ("TP", "GND", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "GND"}, "TP4"),
        ("TP", "GND", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "GND"}, "TP5"),
        ("TP", "EN", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "EN"}, "TP6"),
        ("TP", "BOOT", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "BOOT"}, "TP7"),
        ("TP", "VBUS", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "VBUS"}, "TP9"),
        ("TP", "VBST_IN", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "VBST_IN"}, "TP10"),
        ("TP", "I2S_MCLK", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "I2S_MCLK"}, "TP11"),
        ("TP", "I2S_BCLK", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "I2S_BCLK"}, "TP12"),
        ("TP", "I2S_LRCK", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "I2S_LRCK"}, "TP13"),
        ("TP", "I2S_DOUT", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "I2S_DOUT"}, "TP14"),
        ("TP", "I2S_DIN", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "I2S_DIN"}, "TP15"),
    ]),
    ("bell", "Bell driver: current-limited 5 V switch, 28 V boost, H-bridge", [
        # Current-limited, soft-started 5 V switch: off at reset (EN pulled down), ~388 mA nom / 347 mA min (68k).
        ("TPS2553", "TPS2553DBVR", "Package_TO_SOT_SMD:SOT-23-6", "TPS2553DBVR",
         {"1": "+5V", "3": "BELL_EN", "5": "BELL_ILIM", "6": "VBST_IN", "4": "BELL_FAULT", "2": "GND"}, "U5"),
        ("C", "100n", "C_0402", "", {"1": "+5V", "2": "GND"}, "C29"),
        ("C", "4.7u 25V", "C_0805", "CL21A475KAQNNNE", {"1": "+5V", "2": "GND"}, "C37"),
        ("R", "68k", "R_0402", "0402WGF6802TCE", {"1": "BELL_ILIM", "2": "GND"}, "R38"),
        ("R", "100k", "R_0402", "", {"1": "BELL_EN", "2": "GND"}, "R39"),
        ("R", "10k", "R_0402", "", {"1": "+3V3", "2": "BELL_FAULT"}, "R40"),
        ("C", "22u", "C_0805", "", {"1": "VBST_IN", "2": "GND"}, "C30"),
        # Boost to 1.229 V x (1 + 220k/10k) = 28.3 V. CTRL tied to VIN: the boost runs whenever the switch is on.
        ("TPS61170", "TPS61170DRVR", "Package_SON:WSON-6-1EP_2x2mm_P0.65mm", "TPS61170DRVR",
         {"6": "VBST_IN", "5": "VBST_IN", "2": "BST_COMP", "4": "BST_SW", "1": "BST_FB", "3": "GND", "7": "GND"}, "U6"),
        ("C", "100n", "C_0402", "", {"1": "VBST_IN", "2": "GND"}, "C31"),
        ("L", "10uH", "Inductor_SMD:L_4x4mm", "SWPA4030S100MT", {"1": "VBST_IN", "2": "BST_SW"}, "L1"),
        ("SCHOTTKY", "B5819W", "Diode_SMD:D_SOD-123", "B5819W SL", {"1": "VBELL", "2": "BST_SW"}, "D3"),
        ("R", "10k", "R_0402", "", {"1": "BST_COMP", "2": "BST_CC"}, "R41"),
        ("C", "1n", "C_0402", "", {"1": "BST_CC", "2": "GND"}, "C32"),
        ("R", "220k", "R_0402", "", {"1": "VBELL", "2": "BST_FB"}, "R42"),
        ("R", "10k", "R_0402", "", {"1": "BST_FB", "2": "GND"}, "R43"),
        ("C", "4.7u 50V", "C_1206", "", {"1": "VBELL", "2": "GND"}, "C33"),
        # Clamp on the 28 V rail (30 V stand-off, 33.3-36.8 V breakdown): below the 40 V switch and 45 V bridge.
        ("TVS", "SMAJ30A", "Diode_SMD:D_SMA", "SMAJ30A", {"1": "VBELL", "2": "GND"}, "D4"),
        # H-bridge: 4.7k pull-downs overcome ESP32-S3 GPIO39 ~45k WPU (~0.31 V < V_IL), keeping outputs high-Z at reset.
        ("DRV8871", "DRV8871DDAR", "Package_SO:HSOP-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.1mm", "DRV8871DDAR",
         {"5": "VBELL", "3": "BELL_IN1", "2": "BELL_IN2", "4": "BELL_RILIM", "6": "BELL_A", "8": "BELL_B",
          "1": "GND", "7": "GND", "9": "GND"}, "U7"),
        ("C", "100n 50V", "C_0603", "", {"1": "VBELL", "2": "GND"}, "C34"),
        ("C", "4.7u 50V", "C_1206", "", {"1": "VBELL", "2": "GND"}, "C35"),
        # Third parallel 4.7uF 50V X7R 1206 (C29823) on VBELL: compensates ~40-60% DC-bias derating at 28.3 V
        # (~5.7-8.4 uF combined effective across C33/C35/C44, inside TPS61170's 1-10 uF stability window).
        ("C", "4.7u 50V", "C_1206", "", {"1": "VBELL", "2": "GND"}, "C44"),
        ("R", "100k", "R_0402", "", {"1": "BELL_RILIM", "2": "GND"}, "R44"),
        ("R", "4.7k", "R_0402", "0402WGF4701TCE", {"1": "BELL_IN1", "2": "GND"}, "R45"),
        ("R", "4.7k", "R_0402", "0402WGF4701TCE", {"1": "BELL_IN2", "2": "GND"}, "R46"),
        # Bidirectional clamp across the bell coil (+-28 V drive, 30 V stand-off).
        ("TVS_BI", "SMAJ30CA", "Diode_SMD:D_SMA", "SMAJ30CA", {"1": "BELL_A", "2": "BELL_B"}, "D5"),
        ("CONN2", "BELL", "Connector_JST:JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical", "",
         {"1": "BELL_A", "2": "BELL_B"}, "J8"),
        ("TP", "VBELL", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "VBELL"}, "TP8"),
    ]),
]


# ------------------------------------------------------------ JLC sourcing --
# LCSC numbers checked against the JLCPCB parts library on 2026-12-01, bell driver and 6-pin connectors on
# 2026-12-02 (B = Basic, no setup fee).
# Footprints come from EasyEDA via easyeda2kicad and live in footprints/jlc.pretty.
PASSIVES = {
    ("R", "5.1k", "R_0402"): "C25905", ("R", "1M", "R_0402"): "C26083", ("R", "10k", "R_0402"): "C25744",
    ("R", "1k", "R_0402"): "C11702", ("R", "100R", "R_0402"): "C25076", ("R", "330R", "R_0402"): "C25104",
    ("R", "2.2k", "R_0402"): "C25879", ("R", "1.5k", "R_0402"): "C25867", ("R", "47k", "R_0402"): "C25792",
    ("R", "100k", "R_0402"): "C25741",
    ("R", "0R", "R_0402"): "C17168", ("R", "22R", "R_0402"): "C25092", ("R", "33R", "R_0603"): "C23140",
    ("R", "2.2k", "R_0603"): "C4190", ("R", "220R", "R_0603"): "C22962", ("R", "220R", "R_1206"): "C17957",
    ("R", "0R", "R_0603"): "C21189", ("R", "150R 1/4W", "R_1206"): "C17917",
    ("C", "100n", "C_0402"): "C1525", ("C", "1u", "C_0402"): "C52923", ("C", "10n", "C_0402"): "C15195",
    ("C", "100p", "C_0402"): "C1546", ("C", "4.7n", "C_0402"): "C1538", ("C", "10u", "C_0805"): "C15850",
    ("C", "4.7u 25V", "C_0805"): "C1779",
    ("C", "22u", "C_0805"): "C45783", ("C", "10u", "C_0603"): "C19702",
    # Bell driver
    ("R", "68k", "R_0402"): "C36871", ("R", "4.7k", "R_0402"): "C25900",
    ("R", "220k", "R_0402"): "C25767",
    ("C", "1n", "C_0402"): "C1523", ("C", "4.7u 50V", "C_1206"): "C29823", ("C", "100n 50V", "C_0603"): "C14663",
}
PACKAGE_FP = {"R_0402": "R0402", "R_0603": "R0603", "R_1206": "R1206",
              "C_0402": "C0402", "C_0603": "C0603", "C_0805": "C0805", "C_1206": "C1206"}
# symbol key (or symbol key + value) -> (LCSC, footprint)
SINGLES = {
    "USBC": ("C165948", "USB-C_SMD-TYPE-C-31-M-12_1"),
    "USBLC6": ("C7519", "SOT-23-6_L2.9-W1.6-P0.95-LS2.8-BL"),
    "F": ("C70082", "F1206"),
    "TP": ("", "TestPoint_Pad_D1.0mm"),  # no LCSC part: left out of the JLCPCB BOM
    "AP2112K": ("C51118", "SOT-25-5_L2.9-W1.6-P0.95-LS2.8-BL"),
    "FB": ("C1002", "L0603"),
    "WROOM": ("C2913202", "WIRELM-SMD_ESP32-S3-WROOM-1"),
    "SW": ("C318884", "SW-SMD_4P-L5.1-W5.1-P3.70-LS6.5-TL_H1.5"),
    "LED": ("C2297", "LED0805-R-RD"),
    "CONN3": ("C49257", "HDR-TH_3P-P2.54-V-M-1"),
    "CONN6": ("C492405", "HDR-TH_6P-P2.54-V-M"),  # expansion pin header
    ("CONN6", "DIAL"): ("C144397", "CONN-TH_6P-P2.50_B6B-XH-A-LF-SN"),
    "ES8311": ("C962342", "WQFN-20_L3.0-W3.0-P0.40-BL-EP1.7"),
    "G6K2": ("C47190", "RELAY-SMD_G6K-2F-X-XX"),
    "D": ("C81598", "SOD-123F_L2.7-W1.6-LS3.8-RD"),
    "BAV99": ("C2500", "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR"),
    ("NMOS", "AO3400A"): ("C20917", "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR"),
    ("NMOS", "2N7002"): ("C8545", "SOT-23-3_L2.9-W1.3-P1.90-LS2.4-BR"),
    "CONN2": ("C158012", "CONN-TH_B2B-XH-A-LF-SN"),
    "CONN4": ("C144395", "CONN-TH_B4B-XH-A-LF-SN"),
    # Bell driver
    "TPS2553": ("C55266", "SOT-23-6_L2.9-W1.6-P0.95-LS2.8-BR"),
    "TPS61170": ("C15163", "QFN-6_L2.0-W2.0-P0.65-TL-EP"),
    "DRV8871": ("C75864", "SO-8_L4.9-W3.9-P1.27-LS6.0-BL-EP"),
    "L": ("C38117", "IND-SMD_L4.0-W4.0"),
    "SCHOTTKY": ("C8598", "SOD-123_L2.7-W1.6-LS3.7-RD-1"),
    "TVS": ("C113965", "SMA_L4.3-W2.6-LS5.2-RD"),
    ("TVS", "SMF5.0A"): ("C2836403", "SOD-123FL_L2.8-W1.8-LS3.8-RD"),
    "TVS_BI": ("C85104", "SMA_L4.4-W2.6-LS5.0-BI"),
    ("TVS_BI", "LESD5D5.0CT1G"): ("C383211", "SOD-523_L1.2-W0.8-LS1.6-BI"),
}
BASIC = {"C25905", "C26083", "C25744", "C11702", "C25076", "C25104", "C25879", "C25867", "C25792", "C25741",
         "C17168", "C25092", "C23140", "C4190", "C22962", "C17957", "C21189", "C1525", "C52923", "C15195", "C1546",
         "C1538", "C15850", "C1779", "C45783", "C19702", "C1002", "C318884", "C2297", "C81598", "C2500", "C20917",
         "C8545", "C36871", "C25900", "C1523", "C29823", "C14663", "C8598"}


def iter_parts():
    """Yield (sheet_key, sheet_title, idx, ref, skey, value, fp, mpn, conns) in schematic order."""
    explicit = set()
    for _, _, parts in SHEETS:
        for p in parts:
            if len(p) == 6 and p[5]:
                assert p[5] not in explicit, f"duplicate explicit ref {p[5]}"
                explicit.add(p[5])
    counters = {}
    seen = set()
    for key, title, parts in SHEETS:
        for idx, p in enumerate(parts):
            skey, value, fp, mpn, conns = p[:5]
            if len(p) == 6 and p[5]:
                ref = p[5]
            else:
                prefix = SYMBOLS[skey]["ref"]
                while True:
                    counters[prefix] = counters.get(prefix, 0) + 1
                    ref = f"{prefix}{counters[prefix]}"
                    if ref not in explicit:
                        break
            assert ref not in seen, f"duplicate ref {ref}"
            seen.add(ref)
            yield key, title, idx, ref, skey, value, fp, mpn, conns


def jlc(skey, value, fp):
    """Return (LCSC or "", footprint name) for a part; DNP keeps the footprint but no LCSC."""
    if skey in ("R", "C"):
        return ("" if value == "DNP" else PASSIVES[(skey, value, fp)]), PACKAGE_FP[fp]
    return SINGLES.get((skey, value)) or SINGLES[skey]


# ------------------------------------------------------------- geometry ----
def sym_pins(s):
    """Return [(number, name, type, x, y, angle)] with (x, y) the pin end, lib coords (y up)."""
    if s["kind"] == "two":
        (n1, a1, t1), (n2, a2, t2) = s["pins"]
        return [(n1, a1, t1, 0, 3.81, 270), (n2, a2, t2, 0, -3.81, 90)]
    rows = max(len(s["left"]), len(s["right"]))
    top = (rows - 1) * G / 2
    top = round(top / G) * G
    out = []
    hw = s["width"] / 2
    for i, (n, nm, t) in enumerate(s["left"]):
        out.append((n, nm, t, -hw - G, top - i * G, 0))
    for i, (n, nm, t) in enumerate(s["right"]):
        out.append((n, nm, t, hw + G, top - i * G, 180))
    return out


def sym_extent(s):
    pins = sym_pins(s)
    if s["kind"] == "two":
        return (-1.27, 3.81, 1.27, -3.81)
    ys = [p[4] for p in pins]
    hw = s["width"] / 2
    return (-hw, max(ys) + G, hw, min(ys) - G)


def fnum(v):
    v = round(v, 4)
    return ("%g" % v) if v != int(v) else str(int(v))


def font(extra=""):
    return f"(effects (font (size 1.27 1.27)){extra})"


def lib_symbol(key, s):
    lib = f"rotary:{s['name']}"
    pins = sym_pins(s)
    x0, y0, x1, y1 = sym_extent(s)
    body = s["name"]
    hide_names = " (hide yes)" if s["kind"] == "two" else ""
    lines = [f'(symbol {q(lib)}',
             f'  (pin_names (offset 0.508){hide_names})',
             '  (exclude_from_sim no) (in_bom yes) (on_board yes)',
             f'  (property "Reference" {q(s["ref"])} (at {fnum(x1 + 1.27)} {fnum(y0)} 0) {font(" (justify left)")})',
             f'  (property "Value" {q(s["name"])} (at {fnum(x1 + 1.27)} {fnum(y1)} 0) {font(" (justify left)")})',
             f'  (property "Footprint" "" (at 0 0 0) {font(" (hide yes)")})',
             f'  (property "Datasheet" "" (at 0 0 0) {font(" (hide yes)")})',
             f'  (symbol {q(body + "_0_1")}',
             f'    (rectangle (start {fnum(x0)} {fnum(y0)}) (end {fnum(x1)} {fnum(y1)})'
             ' (stroke (width 0.254) (type default)) (fill (type background)))',
             '  )',
             f'  (symbol {q(body + "_1_1")}']
    for n, nm, t, x, y, a in pins:
        length = 1.27 if s["kind"] == "two" else G
        lines.append(f'    (pin {t} line (at {fnum(x)} {fnum(y)} {a}) (length {fnum(length)})'
                     f' (name {q(nm)} {font()}) (number {q(n)} {font()}))')
    lines += ['  )', ')']
    return lib, "\n".join(lines)


def power_lib(net):
    name = f"power:{net}"
    gnd = net == "GND"
    art = ('(polyline (pts (xy 0 0) (xy 0 -1.27) (xy 1.27 -1.27) (xy 0 -2.54) (xy -1.27 -1.27) (xy 0 -1.27))'
           ' (stroke (width 0) (type default)) (fill (type none)))') if gnd else \
          ('(polyline (pts (xy -0.762 1.27) (xy 0 2.54) (xy 0.762 1.27)) (stroke (width 0) (type default)) (fill (type none)))'
           ' (polyline (pts (xy 0 0) (xy 0 2.54)) (stroke (width 0) (type default)) (fill (type none)))')
    vy = -3.81 if gnd else 3.556
    body = net
    return name, "\n".join([
        f'(symbol {q(name)} (power global)',
        '  (pin_names (offset 0) (hide yes)) (exclude_from_sim no) (in_bom yes) (on_board yes)',
        f'  (property "Reference" "#PWR" (at 0 -6.35 0) {font(" (hide yes)")})',
        f'  (property "Value" {q(net)} (at 0 {fnum(vy)} 0) {font()})',
        f'  (property "Footprint" "" (at 0 0 0) {font(" (hide yes)")})',
        f'  (property "Datasheet" "" (at 0 0 0) {font(" (hide yes)")})',
        f'  (symbol {q(body + "_0_1")} {art})',
        f'  (symbol {q(body + "_1_1")} (pin power_in line (at 0 0 0) (length 0) (name {q(net)} {font()}) (number "1" {font()})))',
        ')'])


# --------------------------------------------------------------- layout ----
def label_len(net):
    return len(net) * 1.1 + 3


def build():
    os.makedirs(OUT, exist_ok=True)
    root_uuid = uid("root")
    all_parts = list(iter_parts())
    sheet_nets = {}
    by_sheet = {}
    for item in all_parts:
        key, _, _, _, _, _, _, _, conns = item
        sheet_nets.setdefault(key, set()).update(n for n in conns.values() if n)
        by_sheet.setdefault(key, []).append(item)
    net_sheets = {}
    for key, nets in sheet_nets.items():
        for n in nets:
            net_sheets.setdefault(n, set()).add(key)

    bom = []
    blocks = []
    for page, (key, title, _) in enumerate(SHEETS, start=2):
        block_uuid = uid("block", key)
        path = f"/{root_uuid}/{block_uuid}"
        used_syms = {}
        used_power = {}
        items = []
        x_cursor, y_cursor, row_h = 20.32, 25.4, 0
        page_w = 400
        pwr_n = 0
        for _, _, idx, ref, skey, value, fp, mpn, conns in by_sheet.get(key, []):
            s = SYMBOLS[skey]
            lib, text = lib_symbol(skey, s)
            used_syms[lib] = text
            pins = sym_pins(s)
            x0, y0, x1, y1 = sym_extent(s)
            missing = {p[0] for p in pins} ^ set(conns)
            assert not missing, (key, skey, value, missing)
            left_margin = max([label_len(conns[p[0]] or "") for p in pins if p[5] == 0] + [0]) + G
            right_margin = max([label_len(conns[p[0]] or "") for p in pins if p[5] == 180] + [0]) + G
            if s["kind"] == "two":
                w = 7.62 + 6
                h = 7.62 + 2 * (G + max(label_len(conns["1"] or ""), label_len(conns["2"] or "")))
                left_margin = right_margin = 3
            else:
                w = (x1 - x0) + 2 * G + left_margin + right_margin
                h = (y0 - y1) + 10.16
            if x_cursor + w > page_w:
                x_cursor = 20.32
                y_cursor += row_h + 5.08
                row_h = 0
            ox = x_cursor + (left_margin + G - x0 if s["kind"] == "box" else w / 2)
            oy = y_cursor + (y0 if s["kind"] == "box" else h / 2)
            ox = round(ox / G) * G
            oy = round(oy / G) * G
            x_cursor += w + 5.08
            row_h = max(row_h, h)

            lcsc, fpname = jlc(skey, value, fp)
            fp = f"jlc:{fpname}"
            bom.append((ref, value, fp, mpn, lcsc, title))
            su = uid("sym", key, idx)
            props = [
                f'  (property "Reference" {q(ref)} (at {fnum(ox + x1 + 1.27)} {fnum(oy - y0)} 0) {font(" (justify left)")})',
                f'  (property "Value" {q(value)} (at {fnum(ox + x1 + 1.27)} {fnum(oy - y1)} 0) {font(" (justify left)")})',
                f'  (property "Footprint" {q(fp)} (at {fnum(ox)} {fnum(oy)} 0) {font(" (hide yes)")})',
            ]
            if mpn:
                props.append(f'  (property "MPN" {q(mpn)} (at {fnum(ox)} {fnum(oy)} 0) {font(" (hide yes)")})')
            if lcsc:
                props.append(f'  (property "LCSC" {q(lcsc)} (at {fnum(ox)} {fnum(oy)} 0) {font(" (hide yes)")})')
            items.append("\n".join(
                [f'(symbol (lib_id {q(lib)}) (at {fnum(ox)} {fnum(oy)} 0) (unit 1)',
                 '  (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp ' + ("yes" if value == "DNP" else "no") + ')',
                 f'  (uuid {q(su)})'] + props +
                [f'  (pin {q(p[0])} (uuid {q(uid("pin", key, idx, p[0]))}))' for p in pins] +
                [f'  (instances (project {q(PROJECT)} (path {q(path)} (reference {q(ref)}) (unit 1))))', ')']))

            for n, nm, t, px, py, a in pins:
                ex, ey = ox + px, oy - py
                net = conns[n]
                if net is None:
                    items.append(f'(no_connect (at {fnum(ex)} {fnum(ey)}) (uuid {q(uid("nc", key, idx, n))}))')
                    continue
                dx, dy = {0: (-G, 0), 180: (G, 0), 270: (0, -G), 90: (0, G)}[a]
                sx, sy = ex + dx, ey + dy
                items.append(f'(wire (pts (xy {fnum(ex)} {fnum(ey)}) (xy {fnum(sx)} {fnum(sy)}))'
                             f' (stroke (width 0) (type default)) (uuid {q(uid("w", key, idx, n))}))')
                lu = uid("l", key, idx, n)
                if net in POWER_NETS:
                    plib, ptext = power_lib(net)
                    used_power[plib] = ptext
                    pwr_n += 1
                    pref = f"#PWR{page}{pwr_n:03d}"
                    if net == "GND":
                        rot = {0: 270, 180: 90, 270: 180, 90: 0}[a]
                    else:
                        rot = {0: 90, 180: 270, 270: 0, 90: 180}[a]
                    items.append("\n".join([
                        f'(symbol (lib_id {q(plib)}) (at {fnum(sx)} {fnum(sy)} {rot}) (unit 1)',
                        '  (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)',
                        f'  (uuid {q(lu)})',
                        f'  (property "Reference" {q(pref)} (at {fnum(sx)} {fnum(sy)} 0) {font(" (hide yes)")})',
                        f'  (property "Value" {q(net)} (at {fnum(sx)} {fnum(sy - 3.81)} 0) {font()})',
                        f'  (pin "1" (uuid {q(uid("pp", key, idx, n))}))',
                        f'  (instances (project {q(PROJECT)} (path {q(path)} (reference {q(pref)}) (unit 1))))',
                        ')']))
                    continue
                ang = {0: 180, 180: 0, 270: 90, 90: 270}[a]
                just = "right" if ang in (180, 270) else "left"
                if len(net_sheets[net]) > 1:
                    items.append(f'(global_label {q(net)} (shape bidirectional) (at {fnum(sx)} {fnum(sy)} {ang})'
                                 f' {font(f" (justify {just})")} (uuid {q(lu)}))')
                else:
                    items.append(f'(label {q(net)} (at {fnum(sx)} {fnum(sy)} {ang})'
                                 f' {font(f" (justify {just} bottom)")} (uuid {q(lu)}))')
        paper = "A3" if y_cursor + row_h < 280 else "A2"
        child = "\n".join([
            '(kicad_sch (version 20231120) (generator "eeschema") (generator_version "8.0")',
            f'(uuid {q(uid("file", key))})',
            f'(paper {q(paper)})',
            f'(title_block (title {q(title)}))',
            '(lib_symbols',
            *used_syms.values(), *used_power.values(),
            ')',
            *items,
            ')'])
        fname = f"{key}.kicad_sch"
        with open(os.path.join(OUT, fname), "w") as f:
            f.write(child + "\n")
        blocks.append((block_uuid, title, fname, page))

    root_items = []
    for i, (bu, title, fname, page) in enumerate(blocks):
        x = 30.48 + (i % 3) * 76.2
        y = 30.48 + (i // 3) * 50.8
        root_items.append("\n".join([
            f'(sheet (at {fnum(x)} {fnum(y)}) (size 50.8 25.4) (fields_autoplaced yes)',
            ' (stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0000))',
            f' (uuid {q(bu)})',
            f' (property "Sheetname" {q(title)} (at {fnum(x)} {fnum(y - 0.7)} 0) {font(" (justify left bottom)")})',
            f' (property "Sheetfile" {q(fname)} (at {fnum(x)} {fnum(y + 26)} 0) {font(" (justify left top)")})',
            f' (instances (project {q(PROJECT)} (path {q("/" + root_uuid)} (page {q(str(page))}))))',
            ')']))
    root = "\n".join([
        '(kicad_sch (version 20231120) (generator "eeschema") (generator_version "8.0")',
        f'(uuid {q(root_uuid)})', '(paper "A4")',
        '(title_block (title "Rotary phone USB/HA controller"))',
        '(lib_symbols)', *root_items,
        '(sheet_instances (path "/" (page "1")))',
        ')'])
    with open(os.path.join(OUT, f"{PROJECT}.kicad_sch"), "w") as f:
        f.write(root + "\n")

    with open(os.path.join(OUT, "..", "bom.csv"), "w") as f:
        f.write("Reference,Value,Footprint,MPN,LCSC,JLC class,Sheet\n")
        for ref, value, fp, mpn, lcsc, title in bom:
            cls = "" if not lcsc else ("Basic" if lcsc in BASIC else "Extended")
            f.write(",".join(f'"{c}"' for c in (ref, value, fp, mpn, lcsc, cls, title)) + "\n")
    # JLCPCB assembly BOM: one row per LCSC part, DNP parts left out.
    groups = {}
    for ref, value, fp, mpn, lcsc, title in bom:
        if lcsc:
            groups.setdefault((lcsc, value, fp.split(":", 1)[1]), []).append(ref)
    with open(os.path.join(OUT, "..", "jlcpcb-bom.csv"), "w") as f:
        f.write("Comment,Designator,Footprint,LCSC Part #\n")
        for (lcsc, value, fpname), refs in sorted(groups.items(), key=lambda g: g[1][0]):
            f.write(f'"{value}","{",".join(refs)}","{fpname}","{lcsc}"\n')
    return bom, net_sheets


if __name__ == "__main__":
    bom, nets = build()
    print(f"{len(bom)} parts, {len(nets)} nets -> {OUT}")
