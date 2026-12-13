#!/usr/bin/env python3
"""
Soziale Gesundheit — DIN-A2-Hochformat mit zwei Dreiecken untereinander.

  Obere Haelfte:  Krankheit
  Untere Haelfte: Gesundheit

Zusammenhang mit der YAML
-----------------------------------------
Die YAML ist die inhaltliche Quelle (Titel, Schlagwort, Schlagsatz).
A2 und A0 lesen sie. Layout (Bogenindex, Seite, Zeilenumbruch) bleibt hier.

Halbkreis-Index  <->  YAML
  Gesund / Krank:
    7  Geist -> Recht                dm-01g / dm-01k
    4  Geist -> Wirtschaft           dm-02g / dm-02k
    6  Recht -> Geist                dm-03g / dm-03k
    0  Recht -> Wirtschaft           dm-04g / dm-04k
    1  Wirtschaft -> Recht           dm-05g / dm-05k
    3  Wirtschaft -> Geist           dm-06g / dm-06k
    8  Geist + Recht -> Wirtschaft   dm-07g / dm-07k  (nur Label)
    5  Geist + Wirtschaft -> Recht   dm-08g / dm-08k  (nur Label)
    2  Recht + Wirtschaft -> Geist   dm-09g / dm-09k  (nur Label)

A0 ruft build_a2() als Bibliothek auf.

Klint-Fuellungen: assets/soziale-gesundheit/web/
dreieck-krankheit.jpg und dreieck-gesundheit.jpg. Fehlen sie,
bleibt die graue Flaeche. Hintergrund: hintergrund.jpg.
SVG und PDF nutzen web/; <image> nur mit href (kein xlink:href).
"""
import argparse
import base64
import math
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import xml.sax.saxutils as xml

from poster_i18n import current_language, peek_lines, t, t_lines, translate_fields

# ---------------------------------------------------------------- Seite (DIN A2 Hochformat)
# 1 SVG-Einheit = 0.1 mm  →  A2 = 420×594 mm = 4200×5940 Einheiten
PAGE_W = 4200.0
PAGE_H = 5940.0
PAGE_MARGIN = 80.0
HALF_GAP = 60.0              # Abstand zwischen Krankheits- und Gesundheits-Haelfte

MAIN_TITLE_LINES = [
    "Gesundheit und Krankheit",
    "des sozialen Zusammenlebens",
]
MAIN_TITLE_WIDTH_FRAC = 0.90  # Anteil der Seitenbreite (laengste Zeile)
A2_TITLE_WIDTH_FRAC = 0.72    # A2: Titel mit Rand, damit er ins Bild passt
MAIN_TITLE_DRAW_BUMP = 10.0   # gezeichnete Schrift, Layout der Halbkreise bleibt
MAIN_TITLE_DRAW_DY = 10.0     # ganz klein wenig nach unten
# Deutsch auf A0: Titel so groß wie der englische, Layout der Halbkreise bleibt.
# „Krankheit“ darunter: halbe eigene Schrifthöhe nach unten, durchsichtiger.
DE_TITLE_MATCH_EN = True
DE_TITLE_DY_LH = 0.25          # eine Viertel Zeilenhöhe nach unten
KRANK_WM_DY_FRAC = 0.5
KRANK_WM_OPACITY = 0.40


def _fitted_title_font(lines, frac):
    """Schriftgröße, bei der die längste Zeile frac der Seitenbreite einnimmt."""
    n = max((len(s) for s in lines), default=1) or 1
    return ((frac * PAGE_W) / (0.52 * n)) * 0.85

# ---------------------------------------------------------------- Dreiecks-Parameter
SIDE   = 1400.0 * 1.15       # Seitenlaenge (+15%)
R      = 87.5                # Radius der Halbkreise
OFFSET = 240.0               # Aussenversatz der Eck-Halbkreise
MEDIAN_OFFSET = 340.0        # Aussenversatz der mittleren (Median-)Halbkreise
CORNER_T = 0.155             # Kantenanteil Eck-Halbkreise (kleiner = naeher an Ecke)
ROTATE_LABELS = False
LABEL_ARC_PAD = 10.0

BG         = "#f4f1ea"
# Fallback, falls Hintergrundbild nicht lesbar ist
SECTION_WATERMARK = "#ddd9ce"
WATERMARK_SCALE = 2.0        # Hintergrundworte relativ zur Hauptueberschrift
WATERMARK_DARKEN = 0.10      # 10 % dunkler als die BG-Farbe an der Textstelle
WATERMARK_OPACITY = 0.6      # Krankheit / Gesundheit
TRI_FILL   = "#9b9b9b"
TRI_STROKE = "#6f6f6f"
_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ASSISTANT = os.path.dirname(os.path.dirname(_DIR))
YAML_PATH = os.path.join(
    _ASSISTANT, "sources", "typologies", "soziale-gesundheit.yaml")
SG_ASSETS = os.path.join(_DIR, "assets", "soziale-gesundheit")
HINTERGRUND_NAME = "hintergrund.jpg"
TRI_KRANK_NAME = "dreieck-krankheit.jpg"
TRI_GESUND_NAME = "dreieck-gesundheit.jpg"
FONT_DERIVED_FILE = os.path.join(
    _DIR, "assets", "fonts", "SpecialElite-Regular.ttf")
FONT_DERIVED_BASENAME = "SpecialElite-Regular.ttf"


def sg_path(*parts):
    return os.path.join(SG_ASSETS, *parts)


def raster_paths(res):
    """Hintergrund und Dreiecke fuer Aufloesung a0, a2 oder web."""
    return {
        "bg": sg_path(res, HINTERGRUND_NAME),
        "krank": sg_path(res, TRI_KRANK_NAME),
        "gesund": sg_path(res, TRI_GESUND_NAME),
    }
ARC_COLOR  = "#2b2b2b"
TXT_COLOR  = "#2b2b2b"
FONT       = "Georgia, 'Times New Roman', serif"
# Leitprinzipien am Dreieck (Wettbewerb, Vorrechte, …)
FONT_DERIVED = "Special Elite"
FONT_SIZE  = 18
LINE_H     = 22
BLOCK_FONT = 24
BLOCK_LH   = 34
BLOCK_A2_FONT_BUMP = 7       # A2: Schlagwort/Schlagsatz +5, dann +2
BLOCK_SATZ_BUMP = 3          # A2: Schlagsatz 3 px größer als Schlagwort
SATZ_WRAP_SAMPLE = (
    "Das Recht erzeugt nichts — es braucht Versorgung. Persönliche Versorgung.")
BLOCK_WRAP_MAX_LINES = 1     # A2 setzt 2; A0 bleibt Einzeiler
BLOCK_ITEM_GAP_FRAC = 0.15   # Luft zwischen Schlagwort-Paaren
BLOCK_SATZ_AFTER = 2.0       # extra Abstand unter jedem Schlagsatz
BLOCK_PAD  = 60
BLOCK_PAD_LEFT = 28          # linke 7-Zeiler naeher an den Strahlen
BLOCK_PAD_RIGHT = 48
BLOCK_SIDE_GAP_LETTERS = 17  # A2: Abstand 7-Zeiler ↔ Halbkreis (20 − 3)
GESUND_SHIFT_LETTERS = 5     # A2: Gesundheits-Dreieck nach links (ohne Titel/BG)
RAD_FONT   = 22
RAD_GAP    = 14
V_FONT_SIZE = 46
V_GAP      = 85
INNER_FONT = 70              # Leitprinzipien im Dreieck

BLOCK_NUDGE = {
    0: (0, -150),
    6: (0, -150),
}
# Feinschliff nach Zoom-Fit (Krankheit / Gesundheit), dx>0 rechts, dy>0 unten
BLOCK_FIT_NUDGE_KRANK = {}
# Anteil an Blockbreite/-hoehe, dx<0 links, dy<0 oben
BLOCK_FIT_NUDGE_FRAC_KRANK = {
    0: (-0.15, 0.15),   # dm-04k
    1: (-0.25, -0.15),  # dm-05k
    4: (-0.3, 0.0),     # dm-02k: 30 % Textbreite nach links (war −60 %)
}
BLOCK_FIT_NUDGE_GESUND = {}
# Anteil an Blockbreite/-hoehe, dx>0 rechts, dy<0 oben
BLOCK_FIT_NUDGE_FRAC_GESUND = {
    1: (-0.5, 0.0),    # dm-05g: 50 % Textbreite nach links (schräg links über dem Fan)
    7: (0.4, 0.0),     # dm-01g: 40 % Textbreite nach rechts
}
# dm-05g (Bogen 1): fx = Anteil Blockbreite, fy_lh = Zeilenhöhen (dy<0 oben)
BLOCK_FIT_NUDGE_LH_GESUND = {}

# Rahmen um die 7-Zeilen-Bloecke (Ellipse, Innenseite = bündige Textkante)
BLOCK_FRAME_STROKE = "#b7b1a6"
BLOCK_FRAME_FILL = "#ffffff"
BLOCK_FRAME_FILL_OPACITY = 0.15
BLOCK_FRAME_RX = 12.0
BLOCK_FRAME_PAD = 10.0
BLOCK_FRAME_SW = 0.0
BLOCK_ELLIPSE_H_SCALE = 3.0  # Ellipsenhoehe relativ zur Texthoehe
BLOCK_ELLIPSE_W_SCALE = 2.0  # Ellipsenbreite relativ zur Textbreite
BLOCK_ELLIPSE_PAD = 5.0      # Abstand Textkante → Ellipsen-Innenseite
BLOCK_TEXT_OUTWARD = 10.0    # Listen-Text nach aussen, Ellipse bleibt (2× 5 px)


# Bogenindex → YAML-IDs (gesund, krank). Nur Layout, kein Inhalt.
ARC_FIELD = {
    0: ("dm-04g", "dm-04k"),
    1: ("dm-05g", "dm-05k"),
    2: ("dm-09g", "dm-09k"),
    3: ("dm-06g", "dm-06k"),
    4: ("dm-02g", "dm-02k"),
    5: ("dm-08g", "dm-08k"),
    6: ("dm-03g", "dm-03k"),
    7: ("dm-01g", "dm-01k"),
    8: ("dm-07g", "dm-07k"),
}
# Zeilenumbruch der Richtung im Halbkreis (passt in den Bogen, nicht in die YAML).
DIRECTION_PREFIX = {
    0: ["Recht \u2192", "Wirtschaft:"],
    1: ["Wirtschaft \u2192", "Recht:"],
    2: ["Recht +", "Wirtschaft", "\u2192 Geist:"],
    3: ["Wirtschaft \u2192", "Geist:"],
    4: ["Geist \u2192", "Wirtschaft:"],
    5: ["Geist +", "Wirtschaft", "\u2192 Recht:"],
    6: ["Recht \u2192 Geist:"],
    7: ["Geist \u2192 Recht:"],
    8: ["Geist + Recht", "\u2192 Wirtschaft:"],
}
# Innentext-Ausrichtung im Halbkreis (sonst middle)
LABEL_ANCHOR = {
    0: "end",    # Recht → Wirtschaft: Folgezeilen ragen nach links
    6: "start",  # Recht → Geist: Folgezeilen ragen nach rechts
}
# Erste Zeile mittig im Halbkreis; nur die folgenden Zeilen schauen heraus
LABEL_FIRST_CENTERED = {0, 6}
# 7-Zeiler: links oder rechts vom Bogen
BLOCK_SIDE = {
    7: "right", 4: "right", 6: "right",
    0: "left", 1: "left", 3: "left",
}
LABEL_TITLE_MAX_W = 160.0
TITLE_WRAP = {
    "dm-01g": ["Sachkenntnis prägt", "das Recht"],
    "dm-01k": ["Die Ideologie wird", "zum Gesetz"],
    "dm-02k": ["Der Geist erfindet", "Bedürfnisse"],
    "dm-03k": ["Die Politik bestimmt,", "was wir wissen sollen"],
    "dm-04k": ["Die Politik führt Krieg", "für die Wirtschaft"],
    "dm-05g": ["Die Wirtschaft", "trägt den Staat"],
    "dm-06g": ["Die Wirtschaft", "ermöglicht das Leben"],
    "dm-06k": ["Das Geld kauft", "unser Denken"],
}

RADIAL_REVERSE = False

# Titel, Schlagworte, Schlagsätze: yaml_arc_content() liest die YAML.

LABEL_NUDGE = {}
LABEL_NUDGE_KRANK = {}
BLOCK_NUDGE_KRANK = {
    0: (0, -150),
    6: (0, -150),
}

VERTEX_LABELS = [
    ["Politik und", "Recht"],
    "Wirtschaft",
    "Kultur/Geist",
]
VERTEX_LH = 1.05  # Zeilenabstand mehrzeiliger Vertex-Labels

# Leitprinzipien im Inneren (Wirtschaft, Kultur/Geist, Recht)
INNER_KRANK = ("Gegeneinander", "Lügen", "Vorrechte")
INNER_GESUND = ("Br\u00fcderlichkeit", "Freiheit", "Gleichheit")
# Ketten nur an der kranken Seite, Schriftgröße der Ecke „Wirtschaft“.
# Index: 0 Gegeneinander (Grundlinie), 1 Lügen (rechte Kante), 2 Vorrechte (linke Kante).
# Farbe aus dem Krankheitsdreieck: dunkles Rot links unten, Blau der rechten
# Spitze, Braun der oberen Spitze.
# (index, seite, anker, farbe, wort davor, wort danach)
KRANK_CHAINS = (
    (0, "below", "start", "#9D3032",
     ("Routine", "inner.krank.chain.routine"),
     ("Krieg", "inner.krank.chain.krieg")),
    (2, "above", "end", "#A6835A",
     ("Konvention", "inner.krank.chain.konvention"),
     ("Willkür", "inner.krank.chain.willkuer")),
    (1, "above", "end", "#545780",
     ("Phrase", "inner.krank.chain.phrase"),
     ("Misstrauen", "inner.krank.chain.misstrauen")),
)
# Abstand Kette zum Leitwort, Anteil der großen Schrifthöhe
CHAIN_GAP_FRAC = 0.12
CHAIN_BELOW_BIG = 0.30    # Unterlängen des Leitworts
CHAIN_ABOVE_BIG = 0.92    # Versalien des Leitworts (Special Elite reicht hoch)
CHAIN_BELOW_SMALL = 0.78  # Versalien der Kette, sitzen unter der Grundlinie
CHAIN_ABOVE_SMALL = 0.25  # Unterlängen der Kette, sitzen über den Versalien
CHAIN_CLOSER = 0.8        # Texthöhen der Kette, näher ans große Wort
INNER_BASE_FRAC = 0.20       # Abstand von der Grundlinie (Anteil der Hoehe)
INNER_EDGE_PAD = 70.0        # Abstand Textkante \u2192 Dreiecksschenkel
INNER_LEG_T = 0.52           # Position auf dem linken Schenkel (0 = Spitze)
INNER_LEG_INSET = 48.0       # Versatz vom linken Schenkel nach innen
# Vorrechte / Wettbewerb (Krankheit): 2× Schrift, aussen an der Kante
VORRECHTE_SCALE = 2.0
VORRECHTE_LEG_T = 0.06       # Anker nahe Spitze (Anteil Kante Spitze→Wirtschaft)
VORRECHTE_INSET_FRAC = 0.0   # Baseline auf der Aussenkante; Buchstaben nach aussen
INNER_EDGE_MARGIN_FRAC = 0.05  # Luft Wort↔Kante, Anteil der Schrifthoehe
HEADING_TO_LEIT_SCALE = 1.15  # Halbkreis-Titel vs. Vorrechte / Wettbewerb
WETTBEWERB_LEG_T = 0.06      # Anker nahe Wirtschaft (Anteil Kante Wirtschaft→Geist)
LEERE_WORTE_LEG_T = 0.06     # Anker nahe Kultur/Geist (Anteil Kante Geist→Recht)
# Krankheit, Boegen 0+1: CSS-Zoom, dann senkrecht nach aussen
ARC_ZOOM = 1.5               # wieder 15% kleiner als zuletzt (1.725)
ARC_CLEAR_PAD = 40.0         # Abstand Strahlen zu Vorrechte / Wettbewerb
# 3 px ueber Mini-Titel (richtung:) und ueber Schlagsatz, visuell auf A2/A0 @ 300 dpi
LABEL_SECTION_MARGIN_PX = 3.0
A2_PX_PER_UNIT = (420.0 / 25.4 * 300.0) / PAGE_W

# Fusszeile (nur A2): Philo-Avatar unten mittig, Name links, Kuratorenzeile rechts.
# Der A0-Avatar misst ca. 700 px bei 9933 px Breite; auf A2 halb so gross (350 px).
AVATAR_SRC = os.path.join(_DIR, "..", "..", "assets", "avatar.png")
AVATAR_HREF = "avatar.png"
FOOTER_AVATAR_D = 350.0 / A2_PX_PER_UNIT      # 350 px @ 300 dpi
FOOTER_BOTTOM_MARGIN = 190.0 / A2_PX_PER_UNIT  # Unterkante Bild bis Seitenrand
FOOTER_GAP = 70.0 / A2_PX_PER_UNIT             # Abstand Bild <-> Text
FOOTER_NAME = "Philo von Freisinn"
FOOTER_CURATED = "kuratiert von"
FOOTER_CURATOR = "Michael Schmidt"
FOOTER_URL = "https://michaelschmidt.berlin"
FOOTER_FONT_BIG = 66.0 / A2_PX_PER_UNIT
FOOTER_FONT_SMALL = 52.0 / A2_PX_PER_UNIT
FOOTER_LH = 78.0 / A2_PX_PER_UNIT

# QR-Code (wie A0) zwischen den Dreiecken, 45 Grad gekippt
QR_SRC = sg_path("qr-github.svg")
QR_HREF = "qr-github.svg"
QR_A2_SIZE = 280.0 / A2_PX_PER_UNIT
QR_A2_LEFT = "Vertiefen"
QR_A2_RIGHT = "Android/iOS"
QR_A2_FONT = 60.0 / A2_PX_PER_UNIT
# Mittelpunkt des QR = Mittelpunkt zwischen den Schwerpunkten beider Dreiecke
QR_A2_ROT = 45


def label_section_margin():
    """Abstand in SVG-Einheiten der gerenderten (skalierten) Labels."""
    return LABEL_SECTION_MARGIN_PX / (ARC_ZOOM * A2_PX_PER_UNIT)

# ---------------------------------------------------------------- Geometrie-Helfer
def sub(p, q):  return (p[0] - q[0], p[1] - q[1])
def add(p, q):  return (p[0] + q[0], p[1] + q[1])
def mul(p, s):  return (p[0] * s, p[1] * s)
def norm(p):
    l = math.hypot(*p)
    return (p[0] / l, p[1] / l)
def cross(p, q): return p[0] * q[1] - p[1] * q[0]


def triangle_vertices(apex, side):
    h = side * math.sqrt(3) / 2
    a = apex
    b = (apex[0] - side / 2, apex[1] + h)
    c = (apex[0] + side / 2, apex[1] + h)
    centroid = ((a[0] + b[0] + c[0]) / 3, (a[1] + b[1] + c[1]) / 3)
    return a, b, c, centroid


def build_arcs(a, b, c, centroid):
    """9 Halbkreise: (center, chord, bulge, outward_n, offset)."""
    arcs = []
    for P0, P1 in ((a, b), (b, c), (a, c)):
        u = norm(sub(P1, P0))
        M = add(P0, mul(u, SIDE / 2))
        n = (u[1], -u[0])
        if (sub(M, centroid)[0] * n[0] + sub(M, centroid)[1] * n[1]) < 0:
            n = (-n[0], -n[1])
        arcs.append((add(P0, mul(u, SIDE * CORNER_T)), n, mul(u, -1), n, OFFSET))
        arcs.append((add(P0, mul(u, SIDE * (1.0 - CORNER_T))), n, u, n, OFFSET))
        arcs.append((M, u, n, n, MEDIAN_OFFSET))
    return arcs


def arc_path(center, chord, bulge, offset, n):
    c = add(center, mul(n, offset))
    start = add(c, mul(chord, R))
    end = sub(c, mul(chord, R))
    sweep = 1 if cross(chord, bulge) > 0 else 0
    return (f"M {start[0]:.2f} {start[1]:.2f} "
            f"A {R:.2f} {R:.2f} 0 0 {sweep} {end[0]:.2f} {end[1]:.2f}")


def arc_points(center, chord, bulge, offset, n, steps=48):
    c = add(center, mul(n, offset))
    pts = []
    for i in range(steps + 1):
        t = math.pi * i / steps
        d = add(mul(chord, math.cos(t)), mul(bulge, math.sin(t)))
        pts.append(add(c, mul(d, R)))
    return pts


def text_w(t, size, bold=False):
    return (0.58 if bold else 0.52) * size * len(t)


def wrap_line(text, size, max_w, bold=False):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if text_w(trial, size, bold=bold) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [""]


def _clean_aspect_text(raw):
    """YAML-Fliesstext: Kommentarzeilen (# / ═══) und Artefakte entfernen."""
    lines = []
    for ln in raw.splitlines():
        s = ln.strip()
        if not s:
            continue
        if s.startswith("#"):
            break
        if set(s) <= set("═=-_─— "):
            break
        lines.append(s)
    body = " ".join(lines)
    body = re.sub(r"\s*#\s*$", "", body).strip()
    return body


def _yaml_scalar(s):
    s = s.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        return s[1:-1]
    return s


def load_yaml_fields(path=None):
    """Titel, Richtung, Aspekte (Schlagwort / Schlagsatz / Text) aus der YAML."""
    with open(path or YAML_PATH, encoding="utf-8") as f:
        src = f.read()
    fields = {}
    for m in re.finditer(r"- id: (dm-\d+[gk])\n(.*?)(?=\n  - id: |\Z)", src, re.S):
        fid, block = m.group(1), m.group(2)
        titel_m = re.search(r"titel: \"([^\"]+)\"", block)
        richtung_m = re.search(r"richtung: \"([^\"]+)\"", block)
        aspects = []
        for am in re.finditer(
            r"- schlagwort: ([^\n]+)\n"
            r"        schlagsatz: (.+?)\n"
            r"(?:        kurztext: >\s*\n(.*?))?"
            r"        text: (?:>|\|)\s*\n"
            r"(.*?)(?="
            r"\n        erklaerung:"
            r"|\n        references:"
            r"|\n        chunk_id:"
            r"|\n      - schlagwort:"
            r"|\n  - id: "
            r"|\n  #"
            r"|\n\Z)"
            r"(?:\n        erklaerung: >\s*\n(.*?))?"
            r"(?="
            r"\n        references:"
            r"|\n        chunk_id:"
            r"|\n      - schlagwort:"
            r"|\n  - id: "
            r"|\n  #"
            r"|\n\Z)",
            block, re.S,
        ):
            aspects.append({
                "schlagwort": _yaml_scalar(am.group(1)),
                "schlagsatz": _yaml_scalar(am.group(2)),
                "kurztext": _clean_aspect_text(am.group(3) or ""),
                "text": _clean_aspect_text(am.group(4)),
                "erklaerung": _clean_aspect_text(am.group(5) or ""),
            })
        fields[fid] = {
            "titel": titel_m.group(1) if titel_m else "",
            "richtung": richtung_m.group(1) if richtung_m else "",
            "aspects": aspects,
        }
    return fields


def yaml_arc_content():
    """Halbkreis-Labels, Strahlen und 7-Zeiler aus der YAML."""
    fields = translate_fields(load_yaml_fields())
    missing = [fid for pair in ARC_FIELD.values() for fid in pair
               if fid not in fields]
    if missing:
        raise SystemExit(f"YAML fehlt: {', '.join(missing)}")
    labels_g, labels_k = [], {}
    radial_g, radial_k = {}, {}
    blocks_g, blocks_k = [], []
    for idx in range(9):
        gid, kid = ARC_FIELD[idx]
        prefix = t_lines("\n".join(DIRECTION_PREFIX[idx]),
                         context=f"direction.{idx}")
        g, k = fields[gid], fields[kid]
        tw_g = TITLE_WRAP.get(gid)
        g_title = (t_lines("\n".join(tw_g), context=f"title_wrap.{gid}")
                   if tw_g else wrap_line(
                       g["titel"], FONT_SIZE, LABEL_TITLE_MAX_W, bold=True))
        tw_k = TITLE_WRAP.get(kid)
        k_title = (t_lines("\n".join(tw_k), context=f"title_wrap.{kid}")
                   if tw_k else wrap_line(
                       k["titel"], FONT_SIZE, LABEL_TITLE_MAX_W, bold=True))
        labels_g.append(prefix + g_title)
        labels_k[idx] = prefix + k_title
        if idx in BLOCK_SIDE:
            if len(g["aspects"]) != 7 or len(k["aspects"]) != 7:
                raise SystemExit(
                    f"{gid}/{kid}: {len(g['aspects'])}/{len(k['aspects'])} "
                    "Aspekte, erwartet 7")
            gaspects = [(a["schlagwort"], a["schlagsatz"]) for a in g["aspects"]]
            kaspects = [(a["schlagwort"], a["schlagsatz"]) for a in k["aspects"]]
            radial_g[idx] = [a[0] for a in gaspects]
            radial_k[idx] = [a[0] for a in kaspects]
            side = BLOCK_SIDE[idx]
            blocks_g.append((idx, side, gaspects))
            blocks_k.append((idx, side, kaspects))
    return labels_g, radial_g, blocks_g, labels_k, radial_k, blocks_k


def font_face_svg():
    """@font-face für Special Elite — rsvg-convert liest die gebündelte TTF."""
    href = pathlib.Path(FONT_DERIVED_FILE).as_uri() if os.path.isfile(
        FONT_DERIVED_FILE) else FONT_DERIVED_BASENAME
    return (
        '  <defs>\n'
        '    <style type="text/css"><![CDATA[\n'
        f"      @font-face {{\n"
        f"        font-family: '{FONT_DERIVED}';\n"
        f"        src: url('{href}') format('truetype');\n"
        f"      }}\n"
        '    ]]></style>\n'
        '  </defs>'
    )


def standalone_svg(svg):
    """Bilder und Special Elite inline. Text bleibt Text, Georgia bleibt der Name.

    Nur href bekommt die Data-URI; xlink:href entfällt (keine Doppel-Einbettung).
    """
    cache = {}

    def data_uri(path):
        uri = cache.get(path)
        if uri is None:
            ext = os.path.splitext(path)[1].lower()
            mime = {
                ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                ".png": "image/png", ".svg": "image/svg+xml",
                ".ttf": "font/ttf",
            }.get(ext)
            if mime is None:
                raise SystemExit(f"Unbekannter Dateityp für Data-URI: {path}")
            with open(path, "rb") as f:
                raw = f.read()
            uri = "data:" + mime + ";base64," + base64.b64encode(raw).decode("ascii")
            cache[path] = uri
        return uri

    def resolve(url):
        if url.startswith(("data:", "http://", "https://", "#")):
            return None
        path = url
        if url.startswith("file://"):
            from urllib.parse import unquote, urlparse
            path = unquote(urlparse(url).path)
        if os.path.isfile(path):
            return path
        name = os.path.basename(path)
        for folder in (
            sg_path("web"),
            SG_ASSETS,
            os.path.join(_DIR, "assets", "fonts"),
            os.path.normpath(os.path.join(_DIR, "..", "..", "assets")),
        ):
            candidate = os.path.join(folder, name)
            if os.path.isfile(candidate):
                return candidate
        raise SystemExit(f"Lokale Datei nicht gefunden: {url}")

    n_images = 0

    def repl_tag(match):
        nonlocal n_images
        tag = match.group(0)
        tag = re.sub(r"""\s*xlink:href\s*=\s*(['"]).*?\1""", "", tag)

        def repl_href(hm):
            path = resolve(hm.group(2))
            if path is None:
                return hm.group(0)
            return f'href={hm.group(1)}{data_uri(path)}{hm.group(1)}'

        new_tag, n = re.subn(
            r"""href\s*=\s*(['"])(.*?)\1""",
            repl_href, tag, count=1)
        if n:
            n_images += 1
        return new_tag

    svg = re.sub(r"<image\b[^>]*>", repl_tag, svg)
    if n_images == 0:
        raise SystemExit("Keine Bilder zum Einbetten gefunden")
    special = resolve(FONT_DERIVED_FILE)
    svg, n = re.subn(
        r"(font-family:\s*'Special Elite';\s*src:\s*url\(')[^']+('\))",
        lambda m: m.group(1) + data_uri(special) + m.group(2),
        svg, count=1)
    if n != 1:
        raise SystemExit("Special-Elite-@font-face nicht gefunden")
    return svg, n_images


def copy_derived_font(out_dir):
    """TTF neben das Render-SVG legen (Fallback, falls file:// nicht greift)."""
    if not os.path.isfile(FONT_DERIVED_FILE):
        return None
    dst = os.path.join(out_dir, FONT_DERIVED_BASENAME)
    if not os.path.exists(dst):
        shutil.copy2(FONT_DERIVED_FILE, dst)
        return dst
    return None


def _parse_hex_rgb(hex_color):
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return (221, 217, 206)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def darken_rgb(rgb, frac=WATERMARK_DARKEN):
    """RGB um frac abdunkeln (1.0 = schwarz)."""
    k = max(0.0, 1.0 - frac)
    return tuple(max(0, min(255, int(round(c * k)))) for c in rgb)


def rgb_to_hex(rgb):
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def sample_bg_darker(img_path, page_w, page_h, x, y,
                     darken=WATERMARK_DARKEN, fallback=SECTION_WATERMARK):
    """Farbe der auf page_w×page_h gestreckten BG-Datei an (x,y), abgedunkelt."""
    if not img_path or not os.path.isfile(img_path):
        return rgb_to_hex(darken_rgb(_parse_hex_rgb(fallback), darken))
    try:
        geom = subprocess.check_output(
            ["magick", "identify", "-format", "%w %h", img_path],
            text=True,
        ).strip()
        iw, ih = map(int, geom.split())
        px = max(0, min(iw - 1, int(round(x / page_w * (iw - 1)))))
        py = max(0, min(ih - 1, int(round(y / page_h * (ih - 1)))))
        raw = subprocess.check_output(
            ["magick", img_path,
             "-crop", f"1x1+{px}+{py}", "+repage",
             "-format",
             "%[fx:int(255*u.r)],%[fx:int(255*u.g)],%[fx:int(255*u.b)]",
             "info:"],
            text=True,
        ).strip()
        rgb = tuple(int(v) for v in raw.split(","))
        if len(rgb) != 3:
            raise ValueError(raw)
        return rgb_to_hex(darken_rgb(rgb, darken))
    except (OSError, subprocess.CalledProcessError, ValueError):
        return rgb_to_hex(darken_rgb(_parse_hex_rgb(fallback), darken))


def recolor_watermark(svg_text, word, fill):
    """fill-Attribut der Hintergrundschrift <word> setzen."""
    return re.sub(
        rf'(<text\b[^>]*\bfill=")[^"]+("[^>]*>{re.escape(word)}</text>)',
        rf'\g<1>{fill}\2',
        svg_text,
        count=1,
    )


def direction_line_count(lines):
    """Richtung (YAML richtung:) = Zeilen bis einschliesslich der mit ':'."""
    for i, t in enumerate(lines):
        if t.rstrip().endswith(":"):
            return i + 1
    return 0


def label_line_metrics(lines):
    """richtung: regular, visuell = 7-Zeiler (BLOCK_FONT); Titel bold + FONT_SIZE.

    Die Halbkreis-Labels liegen im ARC_ZOOM, die 7-Zeiler nicht —
    deshalb lokale Groesse BLOCK_FONT / ARC_ZOOM.
    """
    if isinstance(lines, str):
        lines = [lines]
    n_dir = direction_line_count(lines)
    dir_size = BLOCK_FONT / ARC_ZOOM
    dir_lh = LINE_H * (dir_size / FONT_SIZE) if FONT_SIZE else LINE_H
    out = []
    for i, t in enumerate(lines):
        if i < n_dir:
            out.append((t, dir_size, False, dir_lh))
        else:
            out.append((t, FONT_SIZE, True, LINE_H))
    return out


def label_pos(center, chord, bulge, offset, n, lines, centroid, idx=None):
    if isinstance(lines, str):
        lines = [lines]
    metrics = label_line_metrics(lines)
    c = add(center, mul(n, offset))
    stack_h = sum(m[3] for m in metrics[1:]) if metrics else 0.0

    if ROTATE_LABELS:
        ang = math.degrees(math.atan2(chord[1], chord[0]))
        if ang > 90 or ang <= -90:
            ang += 180
        a = math.radians(ang)
        local_x = (math.cos(a), math.sin(a))
        local_y = (-local_x[1], local_x[0])
        depth = (R - stack_h) / 2
        step = 1 if (local_y[0] * bulge[0] + local_y[1] * bulge[1]) > 0 else -1
        if step < 0:
            depth += stack_h
        return add(c, mul(bulge, depth)), ang

    ang = 0.0
    # Erste Zeile im Bogenmittelpunkt; Folgezeilen darunter (herausschauend).
    if idx in LABEL_FIRST_CENTERED:
        return (c[0], c[1]), ang
    # Im Bogenmittelpunkt halten. hits_arc schob lange Titel zum Dreieck
    # und aus der Mulde (oben: nach unten, seitlich: nach links/rechts).
    first = (c[0], c[1] - stack_h / 2.0)
    return first, ang


def radial_items(center, chord, bulge, offset, n, words):
    c = add(center, mul(n, offset))
    items = []
    k = len(words)
    seq = list(reversed(words)) if RADIAL_REVERSE else list(words)
    for i, w in enumerate(seq):
        t = math.pi * i / (k - 1)
        d = norm(add(mul(chord, math.cos(t)), mul(bulge, math.sin(t))))
        anchor_pt = add(c, mul(d, R + RAD_GAP))
        ang = math.degrees(math.atan2(d[1], d[0]))
        if -90 < ang <= 90:
            items.append((anchor_pt, ang, "start", w, d))
        else:
            items.append((anchor_pt, ang + 180, "end", w, d))
    return items


def satz_font():
    if BLOCK_WRAP_MAX_LINES > 1:
        return BLOCK_FONT + BLOCK_SATZ_BUMP
    return BLOCK_FONT


def satz_wrap_max_w():
    """Volle Sample-Zeile ist zu lang; umbrechen nach dem ersten Satz."""
    sample = SATZ_WRAP_SAMPLE
    cut = sample.split(". ", 1)[0] + "." if ". " in sample else sample
    return text_w(cut, satz_font(), bold=True)


def block_satz_lh():
    return satz_font() * 1.12


def wrap_keyword_satz(word, satz, max_w, font=None):
    """Zeile 1: Schlagwort. Schlagsatz umbrechen ab SATZ_WRAP_SAMPLE."""
    if BLOCK_WRAP_MAX_LINES <= 1:
        return [(f"{word}:", ""), ("", satz)]
    wrap_at = satz_wrap_max_w()
    if max_w and max_w < wrap_at:
        wrap_at = max_w
    satz_lines = wrap_line(satz, satz_font(), wrap_at, bold=True)
    return [(f"{word}:", "")] + [("", sl) for sl in satz_lines]


def line_w(word, satz):
    if BLOCK_WRAP_MAX_LINES <= 1:
        return (text_w(word + ": ", BLOCK_FONT)
                + text_w(satz, BLOCK_FONT, bold=True))
    wrap_at = satz_wrap_max_w()
    satz_lines = wrap_line(satz, satz_font(), wrap_at, bold=True)
    widths = [text_w(f"{word}:", BLOCK_FONT)]
    widths.extend(text_w(sl, satz_font(), bold=True) for sl in satz_lines)
    return max(widths)


def block_inner_lh():
    return BLOCK_FONT * 1.12


def block_entry_content_h(word, satz):
    h = 0.0
    for _prefix, body in wrap_keyword_satz(word, satz, 0):
        h += block_satz_lh() if body else block_inner_lh()
    return h


def block_entry_stride(word, satz):
    return (block_entry_content_h(word, satz)
            + BLOCK_ITEM_GAP_FRAC * block_inner_lh()
            + BLOCK_SATZ_AFTER)


def block_frame_rects(block_items):
    """Rahmen-Rechtecke je 7-Zeiler-Bogen."""
    by_arc = {}
    for item in block_items:
        idx, bx, by, w, t = item[0], item[1], item[2], item[3], item[4]
        by_arc.setdefault(idx, []).append((bx, by, w, t))
    rects = []
    pad = BLOCK_FRAME_PAD
    for idx, rows in by_arc.items():
        rows.sort(key=lambda r: r[1])
        x = rows[0][0]
        y0, y1 = rows[0][1], rows[-1][1]
        max_w = max(line_w(w, t) for _bx, _by, w, t in rows)
        last_w, last_t = rows[-1][2], rows[-1][3]
        extra = (block_entry_content_h(last_w, last_t)
                 if BLOCK_WRAP_MAX_LINES > 1 else BLOCK_FONT)
        h = (y1 - y0) + extra
        rects.append((
            idx,
            x - pad,
            y0 - BLOCK_FONT * 0.5 - pad,
            max_w + 2 * pad,
            h + 2 * pad,
        ))
    return rects


def block_text_box(rows):
    """Linke Kante, visuelle Ober-/Unterkante und Spaltenbreite eines 7-Zeilers."""
    rows = sorted(rows, key=lambda r: r[1])
    x = rows[0][0]
    y0, y1 = rows[0][1], rows[-1][1]
    max_w = max(line_w(w, t) for _bx, _by, w, t in rows)
    last_w, last_t = rows[-1][2], rows[-1][3]
    extra = (block_entry_content_h(last_w, last_t)
             if BLOCK_WRAP_MAX_LINES > 1 else BLOCK_FONT)
    top = y0 - BLOCK_FONT * 0.5
    bot = y1 + extra + BLOCK_SATZ_AFTER
    return x, top, bot, max_w


def block_ellipse_geom(block_items):
    """Ellipse je 7-Zeiler: 2× Textbreite, ~3× Texthoehe, Pad innen am Text."""
    by_arc = {}
    for item in block_items:
        idx, bx, by, w, t = item[0], item[1], item[2], item[3], item[4]
        by_arc.setdefault(idx, []).append((bx, by, w, t))
    left_arcs = {i for i, s in BLOCK_SIDE.items() if s == "left"}
    geoms = {}
    pad = BLOCK_ELLIPSE_PAD
    for idx, rows in by_arc.items():
        x, top, bot, max_w = block_text_box(rows)
        text_h = max(bot - top, BLOCK_FONT)
        cy = (top + bot) / 2.0
        ry = BLOCK_ELLIPSE_H_SCALE * text_h / 2.0 + pad
        rx = BLOCK_ELLIPSE_W_SCALE * max_w / 2.0 + pad
        inner_right = idx in left_arcs
        # Pad gilt an den Text-Ecken (Ellipse dort am schmalsten)
        t = min(0.999, (text_h / 2.0) / ry) if ry else 0.0
        k = math.sqrt(max(0.0, 1.0 - t * t))
        if inner_right:
            cx = (x + max_w + pad) - k * rx
        else:
            cx = (x - pad) + k * rx
        geoms[idx] = (cx, cy, rx, ry, inner_right)
    return geoms


def ellipse_inner_x(cx, cy, rx, ry, y, inner_right):
    """X der Ellipsen-Innenseite auf Hoehe y."""
    t = (y - cy) / ry if ry else 0.0
    t = max(-0.999, min(0.999, t))
    half = rx * math.sqrt(max(0.0, 1.0 - t * t))
    return cx + half if inner_right else cx - half


def nudge_blocks_frac(blocks, frac_map):
    """Relative Verschiebung pro Bogen (Anteil an Breite/Hoehe des 7-Zeilers)."""
    if not frac_map:
        return blocks
    dims = {}
    by_arc = {}
    for item in blocks:
        idx, bx, by, w, t = item
        by_arc.setdefault(idx, []).append((bx, by, w, t))
    for idx in frac_map:
        rows = by_arc.get(idx, [])
        if not rows:
            continue
        max_w = max(line_w(w, t) for _bx, _by, w, t in rows)
        ys = [by for _bx, by, _w, _t in rows]
        dims[idx] = (max_w, (max(ys) - min(ys)) + BLOCK_FONT)
    out = []
    for item in blocks:
        idx, bx, by, w, t = item
        if idx in frac_map and idx in dims:
            max_w, h = dims[idx]
            fx, fy = frac_map[idx]
            bx += fx * max_w
            by += fy * h
        out.append((idx, bx, by, w, t))
    return out


def nudge_blocks_lh(blocks, lh_map, lh):
    """Feinschliff: fx × Blockbreite, fy_lh × Zeilenhöhe (dy<0 = nach oben)."""
    if not lh_map:
        return blocks
    dims = {}
    by_arc = {}
    for item in blocks:
        idx, bx, by, w, t = item
        by_arc.setdefault(idx, []).append((bx, by, w, t))
    for idx in lh_map:
        rows = by_arc.get(idx, [])
        if not rows:
            continue
        dims[idx] = max(line_w(w, t) for _bx, _by, w, t in rows)
    out = []
    for item in blocks:
        idx, bx, by, w, t = item
        if idx in lh_map and idx in dims:
            fx, fy_lh = lh_map[idx]
            bx += fx * dims[idx]
            by += fy_lh * lh
        out.append((idx, bx, by, w, t))
    return out


def vertex_lines(txt):
    if isinstance(txt, (list, tuple)):
        return list(txt)
    return [txt]


def _translated_vertex_labels():
    result = []
    for i, label in enumerate(VERTEX_LABELS):
        joined = "\n".join(label) if isinstance(label, list) else label
        result.append(t_lines(joined, context=f"vertex.{i}"))
    return result


def vertex_items(a, b, c, centroid):
    items = []
    for V, txt in zip((a, b, c), _translated_vertex_labels()):
        d = norm(sub(V, centroid))
        items.append((add(V, mul(d, V_GAP)), txt))
    return items


def _chain_shift(ang, dist):
    """Verschiebt entlang der lokalen +y des Textes (unter die Grundlinie)."""
    rad = math.radians(ang)
    return (-dist * math.sin(rad), dist * math.cos(rad))


def krank_chain_items(inner, middles, chain_font):
    """Routine → Gegeneinander → Krieg und die beiden anderen Ketten.

    Schriftgröße ist die der Ecke Wirtschaft. „below“ sitzt unter dem
    Leitwort, „above“ darüber, mit demselben Anker (links- oder rechtsbündig).
    """
    items = []
    for idx, side, anchor, color, before, after in KRANK_CHAINS:
        pos, ang, _txt, big, _anch, base = inner[idx]
        label = " → ".join((
            t(before[0], context=before[1]),
            middles[idx],
            t(after[0], context=after[1]),
        ))
        closer = CHAIN_CLOSER * chain_font
        if side == "below":
            dist = ((CHAIN_BELOW_BIG + CHAIN_GAP_FRAC) * big
                    + CHAIN_BELOW_SMALL * chain_font - closer)
        else:
            dist = -((CHAIN_ABOVE_BIG + CHAIN_GAP_FRAC) * big
                     + CHAIN_ABOVE_SMALL * chain_font) + closer
        items.append((
            add(pos, _chain_shift(ang, dist)),
            ang, label, chain_font, anchor, base, color,
        ))
    return items


def inner_labels(a, b, c, words, recht_style=None, wirtschaft_style=None,
                 geist_style=None):
    """Leitprinzipien im Dreieck: (Wirtschaft, Kultur/Geist, Recht).

    a = Recht (Spitze), b = Wirtschaft (unten links),
    c = Kultur/Geist (unten rechts).
    Waagerechte Worte sitzen an der Grundlinie bei Wirtschaft bzw. Geist,
    sofern kein wirtschaft_style / geist_style die Aussenkante setzt.
    Das Rechts-Wort steht auf dem linken Schenkel, nach oben lesbar.

    Returns list of (pos, ang, txt, font_size, anchor, baseline).
    """
    w_txt, g_txt, r_txt = words
    h = b[1] - a[1]
    t_down = 1.0 - INNER_BASE_FRAC
    y = a[1] + h * t_down
    half_w = (c[0] - a[0]) * t_down
    cx = a[0]
    centroid = ((a[0] + b[0] + c[0]) / 3.0, (a[1] + b[1] + c[1]) / 3.0)

    def horiz(txt, sign):
        half_tw = text_w(txt, INNER_FONT, bold=True) / 2.0
        edge_x = cx + sign * half_w
        x = edge_x - sign * (INNER_EDGE_PAD + half_tw)
        return ((x, y), 0.0, txt, INNER_FONT, "middle", "central")

    def edge_item(P0, P1, txt, style, ang_vec, default_anchor, default_base):
        scale = style.get("scale", 1.0)
        font = INNER_FONT * scale
        t = style.get("leg_t", INNER_LEG_T)
        inset_frac = style.get("inset_frac", None)
        inset = INNER_LEG_INSET if inset_frac is None else font * inset_frac
        u = sub(P1, P0)
        edge_pt = add(P0, mul(u, t))
        n = norm((u[1], -u[0]))
        to_c = sub(centroid, edge_pt)
        if to_c[0] * n[0] + to_c[1] * n[1] < 0:
            n = (-n[0], -n[1])
        margin = 0.0
        if style.get("outward"):
            n = (-n[0], -n[1])
            margin = font * style.get(
                "edge_margin_frac", INNER_EDGE_MARGIN_FRAC)
        pos = add(edge_pt, mul(n, inset + margin))
        # rsvg ignoriert text-before-edge oft: Buchstaben unter die Grundkante
        # schieben, wenn die Schrift waagerecht aussen an der Basis sitzt.
        if style.get("drop_below"):
            pos = (pos[0], pos[1] + font * 0.78)
        ang = math.degrees(math.atan2(ang_vec[1], ang_vec[0]))
        return (pos, ang, txt, font,
                style.get("anchor", default_anchor),
                style.get("baseline", default_base))

    if wirtschaft_style:
        w_item = edge_item(
            b, c, w_txt, wirtschaft_style, sub(c, b),
            "start", "text-before-edge")
    else:
        w_item = horiz(w_txt, -1.0)

    if geist_style:
        # Rechter Schenkel: Ende an Kultur/Geist, nach oben zum Recht lesbar
        # (Wortende an c, Text erstreckt sich zur Spitze).
        g_item = edge_item(
            c, a, g_txt, geist_style, sub(c, a),
            "end", "alphabetic")
    else:
        g_item = horiz(g_txt, 1.0)

    rs = recht_style or {}
    r_item = edge_item(
        a, b, r_txt, rs if recht_style else {
            "scale": 1.0, "leg_t": INNER_LEG_T, "outward": False,
        },
        sub(a, b), "middle", "central")

    return [
        w_item,
        g_item,
        r_item,
    ]


def panel_extent(arcs, radial_by_arc, block_items, verts, a, b, c):
    xs, ys = [a[0], b[0], c[0]], [a[1], b[1], c[1]]
    for item in block_items:
        if len(item) == 5:
            _idx, bx, by, w_, t_ = item
        else:
            bx, by, w_, t_ = item
        xs += [bx, bx + line_w(w_, t_)]
        ys += [by - BLOCK_FONT, by + (BLOCK_LH if BLOCK_WRAP_MAX_LINES > 1 else BLOCK_FONT)]
    for items in radial_by_arc.values():
        for (px, py), _a, _an, word, d in items:
            wlen = text_w(word, RAD_FONT, bold=True)
            end = add((px, py), mul(d, wlen))
            xs += [px, end[0]]
            ys += [py - RAD_FONT, py + RAD_FONT, end[1] - RAD_FONT, end[1] + RAD_FONT]
    for (px, py), txt in verts:
        lines = vertex_lines(txt)
        longest = max(lines, key=len)
        hw = 0.30 * V_FONT_SIZE * len(longest)
        n = len(lines)
        half_h = V_FONT_SIZE * 0.7 + max(0, n - 1) * V_FONT_SIZE * VERTEX_LH / 2.0
        xs += [px - hw, px + hw]
        ys += [py - half_h, py + half_h]
    for arc in arcs:
        center, chord, bulge, n, off = arc
        for p in arc_points(center, chord, bulge, off, n):
            xs.append(p[0]); ys.append(p[1])
    return min(xs), max(xs), min(ys), max(ys)


def translate_point(p, dx, dy):
    return (p[0] + dx, p[1] + dy)


def translate_arc(arc, dx, dy):
    center, chord, bulge, n, off = arc
    return (translate_point(center, dx, dy), chord, bulge, n, off)


# ---------------------------------------------------------------- Panel bauen
def build_panel_content(arcs, centroid, labels, radial, blocks,
                        label_nudge=None, block_nudge=None):
    """Labels, Strahlen, Bloecke fuer eine Haelfte.

    labels: Liste (alle 9) oder Dict {idx: lines}.
    """
    label_nudge = label_nudge or {}
    block_nudge = block_nudge or {}

    radial_by_arc = {}
    radial_all = []
    for idx, words in radial.items():
        center, chord, bulge, n, off = arcs[idx]
        items = radial_items(center, chord, bulge, off, n, words)
        radial_by_arc[idx] = items
        radial_all.extend((idx,) + item for item in items)

    def arc_extent(idx):
        center, chord, bulge, n, off = arcs[idx]
        ex, ey = [], []
        for pt in arc_points(center, chord, bulge, off, n):
            ex.append(pt[0]); ey.append(pt[1])
        for (px, py), _a, _an, word, d in radial_by_arc.get(idx, []):
            e = add((px, py), mul(d, text_w(word, RAD_FONT, bold=True)))
            ex += [px, e[0]]; ey += [py - RAD_FONT, py + RAD_FONT,
                                     e[1] - RAD_FONT, e[1] + RAD_FONT]
        return min(ex), max(ex), min(ey), max(ey)

    block_placements = {}
    for idx, side, items in blocks:
        center, chord, bulge, n, off = arcs[idx]
        c = add(center, mul(n, off))
        x0, x1, y0, y1 = arc_extent(idx)
        widths = [line_w(w, t) for w, t in items]
        if side == "right":
            bx = x1 + BLOCK_PAD_RIGHT
            by = c[1] - (len(items) - 1) * BLOCK_LH / 2
        elif side == "left":
            bx = x0 - BLOCK_PAD_LEFT - max(widths)
            by = c[1] - (len(items) - 1) * BLOCK_LH / 2
        else:
            bx = x0
            by = y1 + BLOCK_PAD
        ndx, ndy = block_nudge.get(idx, (0.0, 0.0))
        block_placements[idx] = (bx + ndx, by + ndy, items)

    block_items = []
    for idx, (bx, by, items) in block_placements.items():
        for i, (w, t) in enumerate(items):
            block_items.append((idx, bx, by + i * BLOCK_LH, w, t))

    if isinstance(labels, dict):
        label_iter = sorted(labels.items())
    else:
        label_iter = list(enumerate(labels))

    label_items = []
    for idx, lines in label_iter:
        if isinstance(lines, str):
            lines = [lines]
        center, chord, bulge, n, off = arcs[idx]
        (px, py), ang = label_pos(
            center, chord, bulge, off, n, lines, centroid, idx)
        dx, dy = label_nudge.get(idx, (0.0, 0.0))
        label_items.append((idx, px + dx, py + dy, ang, lines))

    return label_items, radial_all, radial_by_arc, block_items


def render_panel(out, gid, a, b, c, arcs, verts,
                 label_items=None, radial_all=None, block_items=None,
                 inner_items=None, arc_zoom=None, fill_image=None):
    """arc_zoom: {idx: (origin, zoom, (shift_x, shift_y))} CSS-Zoom + Verschiebung."""
    arc_zoom = arc_zoom or {}
    label_items = label_items or []
    radial_all = radial_all or []

    def zoom_attr(idx):
        spec = arc_zoom.get(idx)
        if not spec:
            return None
        (ox, oy), z, (sx, sy) = spec
        return (f'transform="translate({sx:.2f},{sy:.2f}) '
                f'translate({ox:.2f},{oy:.2f}) scale({z}) '
                f'translate({-ox:.2f},{-oy:.2f})"')

    out.append(f'  <g id="{gid}">')
    pts = f"{a[0]:.2f},{a[1]:.2f} {b[0]:.2f},{b[1]:.2f} {c[0]:.2f},{c[1]:.2f}"
    if fill_image:
        xmin = min(a[0], b[0], c[0])
        xmax = max(a[0], b[0], c[0])
        ymin = min(a[1], b[1], c[1])
        ymax = max(a[1], b[1], c[1])
        clip_id = f"clip-{gid}"
        href = os.path.basename(fill_image)
        out.append(f'    <clipPath id="{clip_id}">')
        out.append(f'      <polygon points="{pts}"/>')
        out.append(f'    </clipPath>')
        out.append(
            f'    <image href="{href}" '
            f'x="{xmin:.2f}" y="{ymin:.2f}" '
            f'width="{xmax - xmin:.2f}" height="{ymax - ymin:.2f}" '
            f'preserveAspectRatio="none" clip-path="url(#{clip_id})"/>'
        )
        out.append(
            f'    <polygon points="{pts}" fill="none" stroke="{TRI_STROKE}" '
            f'stroke-width="3"/>'
        )
    else:
        out.append(
            f'    <polygon points="{pts}" fill="{TRI_FILL}" stroke="{TRI_STROKE}" '
            f'stroke-width="3"/>'
        )

    if inner_items:
        out.append(f'    <g font-family="{FONT_DERIVED}" '
                   f'fill="{TXT_COLOR}" dominant-baseline="central" '
                   f'letter-spacing="1">')
        for item in inner_items:
            (px, py), ang, txt = item[0], item[1], item[2]
            size = item[3] if len(item) > 3 else INNER_FONT
            anch = item[4] if len(item) > 4 else "middle"
            base = item[5] if len(item) > 5 else "central"
            fill = item[6] if len(item) > 6 else TXT_COLOR
            out.append(f'      <text x="0" y="0" text-anchor="{anch}" '
                       f'font-family="{FONT_DERIVED}" fill="{fill}" '
                       f'dominant-baseline="{base}" font-size="{size}" '
                       f'transform="translate({px:.2f},{py:.2f}) '
                       f'rotate({ang:.2f})">{txt}</text>')
        out.append('    </g>')

    out.append(f'    <g fill="none" stroke="{ARC_COLOR}" stroke-width="5" '
               f'stroke-linecap="round">')
    for i, arc in enumerate(arcs):
        za = zoom_attr(i)
        center, chord, bulge, n, off = arc
        path = f'      <path d="{arc_path(center, chord, bulge, off, n)}"/>'
        if za:
            out.append(f'      <g {za}>')
            out.append(path)
            out.append('      </g>')
        else:
            out.append(path)
    out.append('    </g>')

    if label_items:
        out.append(f'    <g font-family="{FONT}" fill="{TXT_COLOR}" '
                   f'text-anchor="middle" dominant-baseline="central">')
        for item in label_items:
            if len(item) == 5:
                idx, px, py, ang, lines = item
            else:
                idx, px, py, ang, lines = None, *item
            za = zoom_attr(idx) if idx is not None else None
            metrics = label_line_metrics(lines)
            n_dir = direction_line_count(lines)
            gap = label_section_margin()
            first_centered = idx in LABEL_FIRST_CENTERED
            if first_centered and metrics:
                first_t, first_sz, first_bold, _ = metrics[0]
                first_w = text_w(first_t, first_sz, bold=first_bold)
                hang = LABEL_ANCHOR.get(idx, "middle")
                if hang == "end":
                    hang_x = first_w / 2.0
                elif hang == "start":
                    hang_x = -first_w / 2.0
                else:
                    hang_x = 0.0
                parts = []
                y_acc = 0.0
                for i, (t, sz, bold, lh) in enumerate(metrics):
                    if i == 0:
                        x, anch, y = 0.0, "middle", 0.0
                    else:
                        y_acc += metrics[i - 1][3]
                        if i == n_dir and n_dir > 0:
                            y_acc += gap
                        x, anch, y = hang_x, hang, y_acc
                    is_title = i >= n_dir
                    family = FONT_DERIVED if is_title else FONT
                    wt = "normal" if is_title else ("bold" if bold else "normal")
                    parts.append(
                        f'<text x="{x:.2f}" y="{y:.2f}" text-anchor="{anch}" '
                        f'font-size="{sz:.2f}" font-family="{family}" '
                        f'font-weight="{wt}">{xml.escape(t)}</text>')
                text = (
                    f'<g transform="translate({px:.2f},{py:.2f}) '
                    f'rotate({ang:.2f})">{"".join(parts)}</g>')
            else:
                spans = []
                for i, (t, sz, bold, lh) in enumerate(metrics):
                    dy = 0.0 if i == 0 else metrics[i - 1][3]
                    if i == n_dir and n_dir > 0:
                        dy += gap  # ueber dem Schlagsatz
                    is_title = i >= n_dir
                    family = FONT_DERIVED if is_title else FONT
                    wt = "normal" if is_title else ("bold" if bold else "normal")
                    spans.append(
                        f'<tspan x="0" dy="{dy:.2f}" font-size="{sz:.2f}" '
                        f'font-family="{family}" font-weight="{wt}">{t}</tspan>')
                extra = gap if n_dir else 0.0
                py = py - extra / 2.0  # Abstand Mini-Titel/Schlagsatz, Block bleibt zentriert
                anch = LABEL_ANCHOR.get(idx, "middle")
                text = (f'<text x="0" y="0" text-anchor="{anch}" '
                        f'transform="translate({px:.2f},{py:.2f}) '
                        f'rotate({ang:.2f})">{"".join(spans)}</text>')
            if za:
                out.append(f'      <g {za}>{text}</g>')
            else:
                out.append(f'      {text}')
        out.append('    </g>')

    if radial_all:
        out.append(f'    <g font-family="{FONT}" font-size="{RAD_FONT}" '
                   f'font-weight="bold" fill="{TXT_COLOR}" '
                   f'dominant-baseline="central">')
        for item in radial_all:
            if len(item) == 6:
                idx, (px, py), ang, anch, word, _d = item
            else:
                idx = None
                (px, py), ang, anch, word, _d = item
            za = zoom_attr(idx) if idx is not None else None
            text = (f'<text x="0" y="0" text-anchor="{anch}" '
                    f'transform="translate({px:.2f},{py:.2f}) '
                    f'rotate({ang:.2f})">{word}</text>')
            if za:
                out.append(f'      <g {za}>{text}</g>')
            else:
                out.append(f'      {text}')
        out.append('    </g>')

    if block_items:
        ellipses = block_ellipse_geom(block_items)
        out.append(
            f'    <g fill="{BLOCK_FRAME_FILL}" '
            f'fill-opacity="{BLOCK_FRAME_FILL_OPACITY}" '
            f'stroke="none">')
        for idx, (ecx, ecy, erx, ery, _inner) in ellipses.items():
            out.append(
                f'      <ellipse cx="{ecx:.2f}" cy="{ecy:.2f}" '
                f'rx="{erx:.2f}" ry="{ery:.2f}"/>')
        out.append('    </g>')
        out.append(f'    <g font-family="{FONT}" font-size="{BLOCK_FONT}" '
                   f'fill="{TXT_COLOR}" dominant-baseline="central">')
        col_w = {}
        for item in block_items:
            idx = item[0] if len(item) >= 5 else None
            w_, t_ = (item[3], item[4]) if len(item) >= 5 else (item[2], item[3])
            if idx is None:
                continue
            col_w[idx] = max(col_w.get(idx, 0.0), line_w(w_, t_))
        inner_lh = block_inner_lh()
        satz_lh = block_satz_lh()
        satz_sz = satz_font()
        esc = xml.escape
        left_arcs = {i for i, s in BLOCK_SIDE.items() if s == "left"}
        for item in block_items:
            if len(item) >= 5:
                idx, bx, by, w_, t_ = item[0], item[1], item[2], item[3], item[4]
            else:
                idx, bx, by, w_, t_ = None, item[0], item[1], item[2], item[3]
            max_w = col_w.get(idx, line_w(w_, t_))
            lines = wrap_keyword_satz(w_, t_, max_w)
            right_align = idx in left_arcs
            geom = ellipses.get(idx)
            anch = "end" if right_align else "start"
            y = by
            satz_lines_seen = 0
            n_satz = sum(1 for _p, b in lines if b)
            for prefix, body in lines:
                if geom:
                    ecx, ecy, erx, ery, inner_right = geom
                    tx = ellipse_inner_x(ecx, ecy, erx, ery, y, inner_right)
                    outward = BLOCK_ELLIPSE_PAD + BLOCK_TEXT_OUTWARD
                    tx += -outward if inner_right else outward
                else:
                    tx = bx + max_w if right_align else bx
                if body:
                    out.append(
                        f'      <text x="{tx:.2f}" y="{y:.2f}" '
                        f'text-anchor="{anch}" font-size="{satz_sz:.2f}" '
                        f'font-weight="bold">{esc(body)}</text>')
                    y += satz_lh
                    satz_lines_seen += 1
                    if satz_lines_seen == n_satz:
                        y += BLOCK_SATZ_AFTER
                else:
                    out.append(
                        f'      <text x="{tx:.2f}" y="{y:.2f}" '
                        f'text-anchor="{anch}">{esc(prefix)}</text>')
                    y += inner_lh
        out.append('    </g>')

    out.append(f'    <g font-family="{FONT}" font-size="{V_FONT_SIZE}" '
               f'fill="{TXT_COLOR}" text-anchor="middle" '
               f'dominant-baseline="central" letter-spacing="2">')
    for (px, py), txt in verts:
        lines = vertex_lines(txt)
        if len(lines) == 1:
            out.append(f'      <text x="{px:.2f}" y="{py:.2f}">{lines[0]}</text>')
            continue
        lh = V_FONT_SIZE * VERTEX_LH
        start_y = py - (len(lines) - 1) * lh / 2.0
        out.append(f'      <text x="{px:.2f}" y="{start_y:.2f}">')
        for i, line in enumerate(lines):
            y = start_y + i * lh
            out.append(
                f'        <tspan x="{px:.2f}" y="{y:.2f}">{line}</tspan>')
        out.append('      </text>')
    out.append('    </g>')
    out.append('  </g>')


def _tri_cy(a, b, c):
    return (a[1] + b[1] + c[1]) / 3.0


def qr_svg(cx, cy):
    """QR-Code auf hellem, abgerundetem Feld, um QR_A2_ROT Grad gedreht."""
    if not os.path.isfile(QR_SRC):
        return []
    q = QR_A2_SIZE
    pad = q * 0.06
    return [
        f'  <g transform="rotate({QR_A2_ROT} {cx:.2f} {cy:.2f})">',
        f'    <rect x="{cx - q / 2 - pad:.2f}" y="{cy - q / 2 - pad:.2f}" '
        f'width="{q + 2 * pad:.2f}" height="{q + 2 * pad:.2f}" rx="{pad:.2f}" fill="{BG}"/>',
        f'    <image href="{QR_HREF}" x="{cx - q / 2:.2f}" '
        f'y="{cy - q / 2:.2f}" width="{q:.2f}" height="{q:.2f}" '
        f'preserveAspectRatio="xMidYMid meet"/>',
        "  </g>",
        f'  <text x="{cx - q * 0.7071 - pad - FOOTER_GAP:.2f}" y="{cy:.2f}" '
        f'font-family="{FONT_DERIVED}" font-size="{QR_A2_FONT:.2f}" fill="{TXT_COLOR}" '
        f'text-anchor="end" dominant-baseline="central">{xml.escape(t(QR_A2_LEFT, context="qr.left"))}</text>',
        f'  <text x="{cx + q * 0.7071 + pad + FOOTER_GAP:.2f}" y="{cy:.2f}" '
        f'font-family="{FONT_DERIVED}" font-size="{QR_A2_FONT:.2f}" fill="{TXT_COLOR}" '
        f'dominant-baseline="central">{xml.escape(t(QR_A2_RIGHT, context="qr.right"))}</text>',
    ]


def footer_svg(cx=None):
    """Avatar unten mittig; links der Name, rechts 'kuratiert von' + Name + URL.

    Grundlinie von Name (links) und URL (rechts) = Unterkante des Bildes. cx = Bildmitte (Standard: Seitenmitte).
    """
    if not os.path.isfile(AVATAR_SRC):
        return []
    d = FOOTER_AVATAR_D
    r = d / 2.0
    cx = PAGE_W / 2.0 if cx is None else cx
    bottom = PAGE_H - FOOTER_BOTTOM_MARGIN
    cy = bottom - r
    esc = xml.escape
    x_right = cx + r + FOOTER_GAP
    x_left = cx - r - FOOTER_GAP
    return [
        '  <defs><clipPath id="footer-avatar-clip">'
        f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}"/></clipPath></defs>',
        f'  <image href="{AVATAR_HREF}" '
        f'x="{cx - r:.2f}" y="{cy - r:.2f}" width="{d:.2f}" height="{d:.2f}" '
        'clip-path="url(#footer-avatar-clip)" preserveAspectRatio="xMidYMid slice"/>',
        f'  <text x="{x_left:.2f}" y="{bottom:.2f}" font-family="{FONT_DERIVED}" '
        f'font-size="{FOOTER_FONT_BIG:.2f}" fill="{TXT_COLOR}" text-anchor="end">'
        f'{esc(t(FOOTER_NAME, context="footer.name"))}</text>',
        f'  <text x="{x_right:.2f}" y="{bottom - 2 * FOOTER_LH:.2f}" '
        f'font-family="{FONT_DERIVED}" font-size="{FOOTER_FONT_SMALL:.2f}" '
        f'fill="{TXT_COLOR}">{esc(t(FOOTER_CURATED, context="footer.curated"))}</text>',
        f'  <text x="{x_right:.2f}" y="{bottom - FOOTER_LH:.2f}" '
        f'font-family="{FONT_DERIVED}" font-size="{FOOTER_FONT_BIG:.2f}" '
        f'fill="{TXT_COLOR}">{esc(t(FOOTER_CURATOR, context="footer.curator"))}</text>',
        f'  <text x="{x_right:.2f}" y="{bottom:.2f}" font-family="{FONT_DERIVED}" '
        f'font-size="{FOOTER_FONT_SMALL:.2f}" fill="{TXT_COLOR}">'
        f'{esc(FOOTER_URL)}</text>',
    ]


def build_a2(write_files=False, a2_page=False, draw_seven_liners=True,
             image_res="web"):
    """Baut den A2-Inhalt. Gibt Dict mit svg, inner, Bloecken, Massen zurueck.

    write_files: SVG/Dreiecke-SVG schreiben (CLI). A0 ruft mit False auf.
    a2_page: A2-Ausgabe — Titel schmaler, Krankheit/Gesundheit eine
    Ueberschrifthoehe nach unten. A0 laesst beides unangetastet.
    image_res: Rasterordner unter assets/soziale-gesundheit (default web).
    """
    global R, FONT_SIZE, LINE_H, BLOCK_FONT, BLOCK_LH
    global RAD_FONT, RAD_GAP, V_FONT_SIZE, INNER_FONT
    global BLOCK_WRAP_MAX_LINES
    rasters = raster_paths(image_res)
    bg_image = rasters["bg"]
    tri_krank = rasters["krank"]
    tri_gesund = rasters["gesund"]
    _saved = (R, FONT_SIZE, LINE_H, BLOCK_FONT, BLOCK_LH,
              RAD_FONT, RAD_GAP, V_FONT_SIZE, INNER_FONT)
    _saved_wrap = BLOCK_WRAP_MAX_LINES
    try:
        # ---------------------------------------------------------------- Layout: zwei Haelften auf A2
        # Lokales Dreieck mit Spitze bei (0, 0) — wird spaeter verschoben.
        LOCAL_APEX = (0.0, 0.0)
        la, lb, lc, lcentroid = triangle_vertices(LOCAL_APEX, SIDE)
        local_arcs = build_arcs(la, lb, lc, lcentroid)
        local_verts = vertex_items(la, lb, lc, lcentroid)

        labels, radial, blocks, labels_k, radial_k, blocks_k = yaml_arc_content()

        # Gesundheits-Inhalt in lokalen Koordinaten
        ges_labels, ges_radial, ges_radial_by_arc, ges_blocks = build_panel_content(
            local_arcs, lcentroid, labels, radial, blocks, LABEL_NUDGE, BLOCK_NUDGE)

        # Krankheits-Inhalt (dm-01k … dm-09k)
        kra_labels, kra_radial, kra_radial_by_arc, kra_blocks = build_panel_content(
            local_arcs, lcentroid, labels_k, radial_k, blocks_k,
            LABEL_NUDGE_KRANK, BLOCK_NUDGE_KRANK)

        # Leitprinzipien im Inneren (lokale Koordinaten, vor Font-Skalierung)
        _inner_krank = tuple(
            t(w, context=f"inner.krank.{i}")
            for i, w in enumerate(INNER_KRANK))
        kra_inner = inner_labels(la, lb, lc, _inner_krank, recht_style={
            "scale": VORRECHTE_SCALE,
            "leg_t": VORRECHTE_LEG_T,
            "inset_frac": VORRECHTE_INSET_FRAC,
            "anchor": "end",
            "outward": True,
            "baseline": "alphabetic",
        }, wirtschaft_style={
            "scale": VORRECHTE_SCALE,
            "leg_t": WETTBEWERB_LEG_T,
            "inset_frac": 0.0,
            "anchor": "start",
            "outward": True,
            "baseline": "alphabetic",
            "drop_below": True,
        }, geist_style={
            "scale": VORRECHTE_SCALE,
            "leg_t": LEERE_WORTE_LEG_T,
            "inset_frac": 0.0,
            "anchor": "end",
            "outward": True,
            "baseline": "alphabetic",
        })
        kra_inner = kra_inner + krank_chain_items(
            kra_inner, _inner_krank, V_FONT_SIZE)
        _inner_gesund = tuple(
            t(w, context=f"inner.gesund.{i}")
            for i, w in enumerate(INNER_GESUND))
        ges_inner = inner_labels(la, lb, lc, _inner_gesund, recht_style={
            "scale": VORRECHTE_SCALE,
            "leg_t": VORRECHTE_LEG_T,
            "inset_frac": VORRECHTE_INSET_FRAC,
            "anchor": "end",
            "outward": True,
            "baseline": "alphabetic",
        }, wirtschaft_style={
            "scale": VORRECHTE_SCALE,
            "leg_t": WETTBEWERB_LEG_T,
            "inset_frac": 0.0,
            "anchor": "start",
            "outward": True,
            "baseline": "alphabetic",
            "drop_below": True,
        }, geist_style={
            "scale": VORRECHTE_SCALE,
            "leg_t": LEERE_WORTE_LEG_T,
            "inset_frac": 0.0,
            "anchor": "end",
            "outward": True,
            "baseline": "alphabetic",
        })

        # Ausdehnung der Haelften (inkl. Reserve fuer CSS-Zoom + Aussenversatz)
        # Etwas knapper: linke Bloecke ruecken naeher → mehr Platz fuer groesseres Dreieck
        ZOOM_LAYOUT_PAD = (ARC_ZOOM - 1.0) * (OFFSET + R + 200.0) + 140.0
        gx0, gx1, gy0, gy1 = panel_extent(
            local_arcs, ges_radial_by_arc, ges_blocks, local_verts, la, lb, lc)
        kx0, kx1, ky0, ky1 = panel_extent(
            local_arcs, kra_radial_by_arc, kra_blocks, local_verts, la, lb, lc)
        gx0 -= ZOOM_LAYOUT_PAD; gx1 += ZOOM_LAYOUT_PAD
        gy0 -= ZOOM_LAYOUT_PAD; gy1 += ZOOM_LAYOUT_PAD
        kx0 -= ZOOM_LAYOUT_PAD; kx1 += ZOOM_LAYOUT_PAD
        ky0 -= ZOOM_LAYOUT_PAD; ky1 += ZOOM_LAYOUT_PAD

        # Beides in die jeweilige A2-Haelfte einpassen (Breite + Hoehe)
        # Hauptueberschrift oben: Schriftgroesse so, dass die laengste Zeile
        # ≈ 90% der Seitenbreite einnimmt.
        _main_title = t_lines(
            "\n".join(MAIN_TITLE_LINES), context="main_title")
        title_frac = A2_TITLE_WIDTH_FRAC if a2_page else MAIN_TITLE_WIDTH_FRAC
        MAIN_TITLE_FONT = _fitted_title_font(_main_title, title_frac)
        MAIN_TITLE_LINE_H = MAIN_TITLE_FONT * 1.12
        MAIN_TITLE_BAND = (PAGE_MARGIN + MAIN_TITLE_FONT * 0.55
                           + (len(_main_title) - 1) * MAIN_TITLE_LINE_H
                           + MAIN_TITLE_FONT * 0.70)

        half_h = (PAGE_H - PAGE_MARGIN - MAIN_TITLE_BAND - HALF_GAP - PAGE_MARGIN) / 2
        usable_w = PAGE_W - 2 * PAGE_MARGIN

        # Breite beider Panele (Gesundheit ist breiter wegen Textbloecken)
        content_w = max(gx1 - gx0, kx1 - kx0)
        content_h_ges = gy1 - gy0
        content_h_kra = ky1 - ky0
        # Gemeinsamer Massstab: beide Haelften gleich skalieren
        scale = min(usable_w / content_w,
                    half_h / content_h_ges,
                    half_h / content_h_kra)

        def place_panel(x0, x1, y0, y1, half_top):
            """dx, dy so, dass lokales Panel zentriert in der Haelfte landet."""
            cx = PAGE_MARGIN + usable_w / 2
            cy = half_top + half_h / 2
            mid_x = (x0 + x1) / 2
            mid_y = (y0 + y1) / 2
            dx = cx - mid_x * scale
            dy = cy - mid_y * scale
            return dx, dy

        # Obere Haelfte = Krankheit (unter der Hauptueberschrift), untere = Gesundheit
        kra_top = MAIN_TITLE_BAND
        ges_top = MAIN_TITLE_BAND + half_h + HALF_GAP

        kra_dx, kra_dy = place_panel(kx0, kx1, ky0, ky1, kra_top)
        ges_dx, ges_dy = place_panel(gx0, gx1, gy0, gy1, ges_top)


        def xform_pt(p, dx, dy):
            return (p[0] * scale + dx, p[1] * scale + dy)


        def xform_arcs(arcs, dx, dy):
            out = []
            for center, chord, bulge, n, off in arcs:
                out.append((xform_pt(center, dx, dy), chord, bulge, n, off * scale))
            return out


        def xform_verts(verts, dx, dy):
            return [(xform_pt(p, dx, dy), t) for p, t in verts]


        # Radius und Abstaende skalieren mit — R wird in arc_path global genutzt.
        # Deshalb temporaer R/Offsets skalieren, indem wir R anpassen und
        # die Offsets schon in xform_arcs skaliert haben.
        R_ORIG = R
        R = R * scale
        FONT_SIZE_S = FONT_SIZE * scale
        LINE_H_S = LINE_H * scale
        BLOCK_FONT_S = BLOCK_FONT * scale
        BLOCK_LH_S = BLOCK_LH * scale
        RAD_FONT_S = RAD_FONT * scale
        RAD_GAP_S = RAD_GAP * scale
        V_FONT_SIZE_S = V_FONT_SIZE * scale
        INNER_FONT_S = INNER_FONT * scale

        # Font-Globals fuer Rendering anpassen
        FONT_SIZE = FONT_SIZE_S
        LINE_H = LINE_H_S
        BLOCK_FONT = BLOCK_FONT_S
        BLOCK_LH = BLOCK_LH_S
        if a2_page:
            BLOCK_FONT = BLOCK_FONT + BLOCK_A2_FONT_BUMP
            BLOCK_WRAP_MAX_LINES = 2
            BLOCK_LH = block_inner_lh() * 2.15
            ges_dx -= GESUND_SHIFT_LETTERS * text_w("n", BLOCK_FONT)
        RAD_FONT = RAD_FONT_S
        RAD_GAP = RAD_GAP_S
        V_FONT_SIZE = V_FONT_SIZE_S
        INNER_FONT = INNER_FONT_S
        V_GAP_S = V_GAP * scale

        # Vertices mit skaliertem V_GAP neu setzen
        _vlabels = _translated_vertex_labels()
        def scaled_verts(a, b, c, centroid, dx, dy):
            items = []
            for V, txt in zip((a, b, c), _vlabels):
                d = norm(sub(V, centroid))
                local = add(V, mul(d, V_GAP))  # V_GAP schon unskaliert in local space
                items.append((xform_pt(local, dx, dy), txt))
            return items


        # Krankheit
        kra_a = xform_pt(la, kra_dx, kra_dy)
        kra_b = xform_pt(lb, kra_dx, kra_dy)
        kra_c = xform_pt(lc, kra_dx, kra_dy)
        kra_arcs = xform_arcs(local_arcs, kra_dx, kra_dy)
        kra_verts = scaled_verts(la, lb, lc, lcentroid, kra_dx, kra_dy)
        def xform_inner(items, dx, dy):
            out_items = []
            for item in items:
                p, ang, txt, size, anch, base = item[:6]
                out_items.append((
                    xform_pt(p, dx, dy), ang, txt, size * scale, anch, base,
                    *item[6:],
                ))
            return out_items

        kra_inner_t = xform_inner(kra_inner, kra_dx, kra_dy)

        kra_labels_t = [
            (idx, px * scale + kra_dx, py * scale + kra_dy, ang, lines)
            for idx, px, py, ang, lines in kra_labels
        ]
        kra_radial_t = [
            (idx, xform_pt((px, py), kra_dx, kra_dy), ang, anch, word, d)
            for idx, (px, py), ang, anch, word, d in kra_radial
        ]
        kra_blocks_t = [
            (idx, bx * scale + kra_dx, by * scale + kra_dy, w, t)
            for idx, bx, by, w, t in kra_blocks
        ]

        # Gesundheit (mit Inhalt)
        ges_a = xform_pt(la, ges_dx, ges_dy)
        ges_b = xform_pt(lb, ges_dx, ges_dy)
        ges_c = xform_pt(lc, ges_dx, ges_dy)
        ges_arcs = xform_arcs(local_arcs, ges_dx, ges_dy)
        ges_verts = scaled_verts(la, lb, lc, lcentroid, ges_dx, ges_dy)
        ges_inner_t = xform_inner(ges_inner, ges_dx, ges_dy)

        ges_labels_t = [
            (idx, px * scale + ges_dx, py * scale + ges_dy, ang, lines)
            for idx, px, py, ang, lines in ges_labels
        ]
        ges_radial_t = [
            (idx, xform_pt((px, py), ges_dx, ges_dy), ang, anch, word, d)
            for idx, (px, py), ang, anch, word, d in ges_radial
        ]
        ges_blocks_t = [
            (idx, bx * scale + ges_dx, by * scale + ges_dy, w, t)
            for idx, bx, by, w, t in ges_blocks
        ]


        def css_zoom_point(p, origin, z, shift):
            ox, oy = origin
            return (ox + z * (p[0] - ox) + shift[0],
                    oy + z * (p[1] - oy) + shift[1])


        def one_arc_zoom(arcs, labels, radials, inner, arc_idx, clear_names=None):
            """CSS-Zoom um den Kreis-Mittelpunkt, dann senkrecht nach aussen.

            clear_names: Liste von Innen-Beschriftungen, gegen die Abstand gehalten wird.
            Ohne clear_names: Mindest-Aussenversatz proportional zum Zoom.
            """
            center, chord, bulge, n, off = arcs[arc_idx]
            origin = add(center, mul(n, off))
            z = ARC_ZOOM
            pts = []
            for p in arc_points(center, chord, bulge, off, n):
                pts.append(p)
            for item in labels:
                if item[0] == arc_idx:
                    pts.append((item[1], item[2]))
            for item in radials:
                if item[0] != arc_idx:
                    continue
                (px, py), _ang, _an, word, d = item[1], item[2], item[3], item[4], item[5]
                pts.append((px, py))
                pts.append(add((px, py), mul(d, text_w(word, RAD_FONT, bold=True))))
            clear_names = clear_names or []
            extra = (z - 1.0) * R + ARC_CLEAR_PAD * 0.35
            for clear_name in clear_names:
                matches = [it for it in inner if it[2] == clear_name]
                if not matches:
                    continue
                (vx, vy), _vang, _txt, vsize, _a, _b = matches[0]
                obs_h = 1.05 * vsize
                min_along = None
                for p in pts:
                    q = css_zoom_point(p, origin, z, (0.0, 0.0))
                    along = (q[0] - vx) * n[0] + (q[1] - vy) * n[1]
                    min_along = along if min_along is None else min(min_along, along)
                need = (obs_h + ARC_CLEAR_PAD) - min_along
                if need > extra:
                    extra = need
            if extra < 0:
                extra = 0.0
            shift = mul(n, extra)
            return origin, z, shift


        # Welche Innen-Beschriftung den Aussenabstand setzt (Krankheit / Gesundheit)
        # Namen muessen uebersetzt sein, damit der Lookup in inner_items klappt.
        _ik = _inner_krank    # (Gegeneinander, Lügen, Vorrechte) — evtl. uebersetzt
        _ig = _inner_gesund   # (Brüderlichkeit, Freiheit, Gleichheit) — evtl. uebersetzt
        ARC_CLEAR_KRANK = {
            0: [_ik[2]],
            1: [_ik[2], _ik[0]],
            2: [],
            3: [_ik[0]],
            4: [_ik[0], _ik[1]],
            5: [],
            6: [_ik[1]],
            7: [_ik[1]],
            8: [],
        }
        ARC_CLEAR_GESUND = {
            0: [_ig[2]],
            1: [_ig[2], _ig[0]],
            2: [],
            3: [_ig[0]],
            4: [_ig[0], _ig[1]],
            5: [],
            6: [_ig[1]],
            7: [_ig[1]],
            8: [],
        }
        # Bevorzugte Seite der 7-Zeilen; fit_blocks faellt auf freie Seite zurueck
        BLOCK_PLACE_KRANK = {
            0: "above",
            1: "below",
            3: "left",
            4: "below",  # dm-02k unter dem Strahlenhalbkreis
            6: "above",  # dm-03k über dem Strahlenhalbkreis
            7: "below",  # dm-01k unter Strahlenhalbkreis (Feinposition via refit)
        }
        BLOCK_PLACE_GESUND = {
            **BLOCK_PLACE_KRANK,
            1: "above",  # dm-05g oberhalb des Strahlenhalbkreises
            3: "below",  # dm-06g unter dem Strahlenhalbkreis
            4: "below",  # dm-02g unter dem Strahlenhalbkreis (wie dm-06g)
            6: "right",  # dm-03g bleibt rechts
            7: "below",  # dm-01g unter dem Strahlenhalbkreis
        }
        if a2_page:
            BLOCK_PLACE_KRANK = dict(BLOCK_SIDE)
            BLOCK_PLACE_GESUND = dict(BLOCK_SIDE)


        def panel_arc_zooms(arcs, labels, radials, inner, clear_map):
            """Alle 9 Halbkreise gleich zoomen und nach aussen schieben."""
            out = {}
            for idx in range(9):
                out[idx] = one_arc_zoom(
                    arcs, labels, radials, inner, idx, clear_map.get(idx, []))
            return out


        # Untere Eck-Halbkreise (Wirtschaft → Geist / Geist → Wirtschaft)
        BASE_ARC_PAIR = (3, 4)


        def equalize_arc_pair_shift(arc_zoom, arcs, pair):
            """Gleiche Aussenverschiebung auf derselben Kante (gleiche Hoehe)."""
            a, b = pair
            n = arcs[a][3]
            extras = []
            for idx in pair:
                _o, _z, sh = arc_zoom[idx]
                extras.append(sh[0] * n[0] + sh[1] * n[1])
            extra = max(extras)
            shift = mul(n, extra)
            for idx in pair:
                origin, z, _sh = arc_zoom[idx]
                arc_zoom[idx] = (origin, z, shift)
            return arc_zoom


        def equalize_block_pair_y(blocks, pair, skip=frozenset()):
            """7-Zeiler eines Paares auf dieselbe erste Zeile setzen."""
            a, b = pair
            if a in skip or b in skip:
                return blocks
            first = {}
            for item in blocks:
                idx, _bx, by, _w, _t = item
                if idx in pair and idx not in first:
                    first[idx] = by
            if a not in first or b not in first:
                return blocks
            y = (first[a] + first[b]) / 2.0
            out = []
            for item in blocks:
                idx, bx, by, w, t = item
                if idx == a:
                    by = by + (y - first[a])
                elif idx == b:
                    by = by + (y - first[b])
                out.append((idx, bx, by, w, t))
            return out


        def match_block_y(blocks, src_idx, dst_idx):
            """dst_idx auf dieselbe erste Zeile wie src_idx setzen."""
            first = {}
            for item in blocks:
                idx, _bx, by, _w, _t = item
                if idx in (src_idx, dst_idx) and idx not in first:
                    first[idx] = by
            if src_idx not in first or dst_idx not in first:
                return blocks
            dy = first[src_idx] - first[dst_idx]
            return [
                (idx, bx, by + dy if idx == dst_idx else by, w, t)
                for idx, bx, by, w, t in blocks
            ]


        def fit_blocks_to_zoomed_arcs(blocks, arcs, radials, arc_zoom, block_place):
            """7 Einzeiler neben/ueber/unter den gezoomten Halbkreisen neu setzen."""
            def rad_w(word, z):
                return 0.65 * RAD_FONT * z * len(word)

            def fan_box(idx):
                origin, z, shift = arc_zoom[idx]
                center, chord, bulge, n, off = arcs[idx]
                xs, ys = [], []
                for p in arc_points(center, chord, bulge, off, n):
                    q = css_zoom_point(p, origin, z, shift)
                    xs.append(q[0]); ys.append(q[1])
                for item in radials:
                    if item[0] != idx:
                        continue
                    (px, py), _a, _an, word, d = item[1], item[2], item[3], item[4], item[5]
                    p0 = css_zoom_point((px, py), origin, z, shift)
                    wlen = rad_w(word, z)
                    p1 = add(p0, mul(d, wlen))
                    p2 = add(p0, mul(d, -wlen))
                    xs += [p0[0], p1[0], p2[0]]
                    ys += [p0[1], p1[1], p2[1]]
                return min(xs), max(xs), min(ys), max(ys)

            side_gap = (BLOCK_SIDE_GAP_LETTERS * text_w("n", BLOCK_FONT)
                        if a2_page else None)

            def try_place(place, x0, x1, y0, y1, max_w, block_h):
                """Position ohne Seiten-Ueberlauf und ohne Fan-Ueberlappung, oder None."""
                mid_x = (x0 + x1) / 2
                mid_y = (y0 + y1) / 2

                def clamp_x(bx):
                    bx = max(PAGE_MARGIN, bx)
                    if bx + max_w > PAGE_W - PAGE_MARGIN:
                        bx = PAGE_W - PAGE_MARGIN - max_w
                    return bx

                if place == "right":
                    pad = side_gap if side_gap is not None else BLOCK_PAD_RIGHT
                    bx = x1 + pad
                    by0 = mid_y - block_h / 2
                    if bx + max_w > PAGE_W - PAGE_MARGIN:
                        # Enger an den Fan, wenn der rechte Rand zu knapp ist
                        bx = PAGE_W - PAGE_MARGIN - max_w
                        if side_gap is None and bx < x1 + 8:
                            return None
                elif place == "left":
                    pad = side_gap if side_gap is not None else BLOCK_PAD_LEFT
                    bx = x0 - pad - max_w
                    by0 = mid_y - block_h / 2
                    if bx < PAGE_MARGIN:
                        bx = PAGE_MARGIN
                        if side_gap is None and bx + max_w > x0 - 8:
                            # Text wuerde in den Fan laufen — nur kleine Ueberlappung ok
                            pass
                elif place == "above":
                    bx = clamp_x(mid_x - max_w / 2)
                    by0 = y0 - BLOCK_PAD - block_h
                    if by0 < PAGE_MARGIN + BLOCK_FONT:
                        return None
                elif place == "below":
                    bx = clamp_x(mid_x - max_w / 2)
                    by0 = y1 + BLOCK_PAD
                    if by0 + block_h > PAGE_H - PAGE_MARGIN:
                        return None
                else:
                    return None
                if side_gap is not None and place in ("left", "right"):
                    return bx, by0
                # Fan-Bounding-Box: kleine Randberuehrung (geklammerte Linkstexte) zulassen
                pad_tol = BLOCK_PAD_LEFT if place == "left" else BLOCK_PAD_RIGHT
                ox = min(bx + max_w, x1) - max(bx, x0)
                oy = min(by0 + block_h, y1) - max(by0, y0)
                if ox > pad_tol and oy > pad_tol:
                    return None
                return bx, by0

            by_arc = {}
            for item in blocks:
                idx, bx, by, w, t = item
                by_arc.setdefault(idx, []).append((w, t))
            out = []
            for idx, entries in by_arc.items():
                if idx not in arc_zoom:
                    continue
                x0, x1, y0, y1 = fan_box(idx)
                max_w = max(line_w(w, t) for w, t in entries)
                strides = [block_entry_stride(w, t) for w, t in entries]
                gap = BLOCK_ITEM_GAP_FRAC * block_inner_lh()
                block_h = max(sum(strides) - gap, strides[0] if strides else 0.0)
                preferred = block_place.get(idx, "left")
                if a2_page and preferred in ("left", "right"):
                    order = (preferred,)
                elif preferred == "left":
                    order = ("left", "above", "below")
                elif preferred == "right":
                    order = ("right", "below", "above")
                elif preferred == "above":
                    order = ("above", "left", "right", "below")
                else:
                    order = ("below", "right", "left", "above")
                placed = None
                for place in order:
                    placed = try_place(place, x0, x1, y0, y1, max_w, block_h)
                    if placed:
                        break
                if not placed:
                    # Notfall: an bevorzugte Seite klemmen
                    mid_y = (y0 + y1) / 2
                    if preferred == "right":
                        bx = max(x1 + BLOCK_PAD_RIGHT * 0.35,
                                 PAGE_W - PAGE_MARGIN - max_w)
                        by0 = mid_y - block_h / 2
                    elif preferred == "left":
                        bx = PAGE_MARGIN
                        by0 = mid_y - block_h / 2
                    else:
                        bx = PAGE_MARGIN if preferred == "above" else PAGE_W - PAGE_MARGIN - max_w
                        by0 = max(PAGE_MARGIN + BLOCK_FONT,
                                  min(y0 - BLOCK_PAD - block_h,
                                      PAGE_H - PAGE_MARGIN - block_h))
                    placed = (bx, by0)
                bx, by0 = placed
                y = by0
                for (w, t), st in zip(entries, strides):
                    out.append((idx, bx, y, w, t))
                    y += st
            return out


        def refit_below_centered(blocks, arc_idx, arcs, radials, arc_zoom,
                                 extra_lh=0):
            """7-Zeiler mittig unter fan_box, optional zusaetzliche lh nach unten."""
            def rad_w(word, z):
                return 0.65 * RAD_FONT * z * len(word)

            def fan_box(idx):
                origin, z, shift = arc_zoom[idx]
                center, chord, bulge, n, off = arcs[idx]
                xs, ys = [], []
                for p in arc_points(center, chord, bulge, off, n):
                    q = css_zoom_point(p, origin, z, shift)
                    xs.append(q[0]); ys.append(q[1])
                for item in radials:
                    if item[0] != idx:
                        continue
                    (px, py), _a, _an, word, d = item[1], item[2], item[3], item[4], item[5]
                    p0 = css_zoom_point((px, py), origin, z, shift)
                    wlen = rad_w(word, z)
                    p1 = add(p0, mul(d, wlen))
                    p2 = add(p0, mul(d, -wlen))
                    xs += [p0[0], p1[0], p2[0]]
                    ys += [p0[1], p1[1], p2[1]]
                return min(xs), max(xs), min(ys), max(ys)

            entries = [(w, t) for idx, _bx, _by, w, t in blocks if idx == arc_idx]
            if not entries or arc_idx not in arc_zoom:
                return blocks
            x0, x1, _y0, y1 = fan_box(arc_idx)
            mid_x = (x0 + x1) / 2.0
            max_w = max(line_w(w, t) for w, t in entries)
            bx = mid_x - max_w / 2.0
            by0 = y1 + BLOCK_PAD + extra_lh * BLOCK_LH
            rest = [item for item in blocks if item[0] != arc_idx]
            rest.extend(
                (arc_idx, bx, by0 + i * BLOCK_LH, w, t)
                for i, (w, t) in enumerate(entries))
            return rest


        def refit_above_centered(blocks, arc_idx, arcs, radials, arc_zoom,
                                 extra_lh=0):
            """7-Zeiler mittig über fan_box, optional zusaetzliche lh nach oben."""
            def rad_w(word, z):
                return 0.65 * RAD_FONT * z * len(word)

            def fan_box(idx):
                origin, z, shift = arc_zoom[idx]
                center, chord, bulge, n, off = arcs[idx]
                xs, ys = [], []
                for p in arc_points(center, chord, bulge, off, n):
                    q = css_zoom_point(p, origin, z, shift)
                    xs.append(q[0]); ys.append(q[1])
                for item in radials:
                    if item[0] != idx:
                        continue
                    (px, py), _a, _an, word, d = item[1], item[2], item[3], item[4], item[5]
                    p0 = css_zoom_point((px, py), origin, z, shift)
                    wlen = rad_w(word, z)
                    p1 = add(p0, mul(d, wlen))
                    p2 = add(p0, mul(d, -wlen))
                    xs += [p0[0], p1[0], p2[0]]
                    ys += [p0[1], p1[1], p2[1]]
                return min(xs), max(xs), min(ys), max(ys)

            entries = [(w, t) for idx, _bx, _by, w, t in blocks if idx == arc_idx]
            if not entries or arc_idx not in arc_zoom:
                return blocks
            x0, x1, y0, _y1 = fan_box(arc_idx)
            mid_x = (x0 + x1) / 2.0
            max_w = max(line_w(w, t) for w, t in entries)
            n = len(entries)
            block_h = (n - 1) * BLOCK_LH
            bx = mid_x - max_w / 2.0
            by0 = y0 - BLOCK_PAD - block_h - extra_lh * BLOCK_LH
            rest = [item for item in blocks if item[0] != arc_idx]
            rest.extend(
                (arc_idx, bx, by0 + i * BLOCK_LH, w, t)
                for i, (w, t) in enumerate(entries))
            return rest


        def refit_below_right_of(blocks, arc_idx, arcs, radials, arc_zoom,
                                 anchor_x, anchor_half_w, extra_lh=0):
            """7-Zeiler unter fan_box, rechts neben einem Anker (z. B. Kultur/Geist)."""
            def rad_w(word, z):
                return 0.65 * RAD_FONT * z * len(word)

            def fan_box(idx):
                origin, z, shift = arc_zoom[idx]
                center, chord, bulge, n, off = arcs[idx]
                xs, ys = [], []
                for p in arc_points(center, chord, bulge, off, n):
                    q = css_zoom_point(p, origin, z, shift)
                    xs.append(q[0]); ys.append(q[1])
                for item in radials:
                    if item[0] != idx:
                        continue
                    (px, py), _a, _an, word, d = item[1], item[2], item[3], item[4], item[5]
                    p0 = css_zoom_point((px, py), origin, z, shift)
                    wlen = rad_w(word, z)
                    p1 = add(p0, mul(d, wlen))
                    p2 = add(p0, mul(d, -wlen))
                    xs += [p0[0], p1[0], p2[0]]
                    ys += [p0[1], p1[1], p2[1]]
                return min(xs), max(xs), min(ys), max(ys)

            entries = [(w, t) for idx, _bx, _by, w, t in blocks if idx == arc_idx]
            if not entries or arc_idx not in arc_zoom:
                return blocks
            _x0, _x1, _y0, y1 = fan_box(arc_idx)
            bx = anchor_x + anchor_half_w + BLOCK_PAD_RIGHT
            by0 = y1 + BLOCK_PAD + extra_lh * BLOCK_LH
            rest = [item for item in blocks if item[0] != arc_idx]
            rest.extend(
                (arc_idx, bx, by0 + i * BLOCK_LH, w, t)
                for i, (w, t) in enumerate(entries))
            return rest


        def mirror_above_horizontal(blocks, ref_idx, mir_idx, arcs, radials, arc_zoom):
            """mir_idx horizontal spiegeln zu ref_idx (gleiche y-Höhe)."""
            def rad_w(word, z):
                return 0.65 * RAD_FONT * z * len(word)

            def fan_mid(idx):
                origin, z, shift = arc_zoom[idx]
                center, chord, bulge, n, off = arcs[idx]
                xs = []
                for p in arc_points(center, chord, bulge, off, n):
                    xs.append(css_zoom_point(p, origin, z, shift)[0])
                for item in radials:
                    if item[0] != idx:
                        continue
                    (px, py), _a, _an, word, d = item[1], item[2], item[3], item[4], item[5]
                    p0 = css_zoom_point((px, py), origin, z, shift)
                    wlen = rad_w(word, z)
                    xs += [p0[0], add(p0, mul(d, wlen))[0], add(p0, mul(d, -wlen))[0]]
                return (min(xs) + max(xs)) / 2.0

            ref_rows = [(bx, by, w, t) for idx, bx, by, w, t in blocks if idx == ref_idx]
            mir_entries = [(w, t) for idx, _bx, _by, w, t in blocks if idx == mir_idx]
            if not ref_rows or not mir_entries:
                return blocks
            max_w_r = max(line_w(w, t) for _bx, _by, w, t in ref_rows)
            bx_r, by_r, _w0, _t0 = ref_rows[0]
            offset_x = (bx_r + max_w_r / 2.0) - fan_mid(ref_idx)
            max_w_m = max(line_w(w, t) for w, t in mir_entries)
            bx_m = fan_mid(mir_idx) - offset_x - max_w_m / 2.0
            rest = [item for item in blocks if item[0] != mir_idx]
            rest.extend(
                (mir_idx, bx_m, by_r + i * BLOCK_LH, w, t)
                for i, (w, t) in enumerate(mir_entries))
            return rest


        def nudge_blocks(blocks, nudge_map):
            """Optionale (dx, dy)-Korrektur pro Bogen nach dem Fit."""
            if not nudge_map:
                return blocks
            out = []
            for item in blocks:
                idx, bx, by, w, t = item
                dx, dy = nudge_map.get(idx, (0.0, 0.0))
                out.append((idx, bx + dx, by + dy, w, t))
            return out


        kra_arc_zoom = panel_arc_zooms(
            kra_arcs, kra_labels_t, kra_radial_t, kra_inner_t, ARC_CLEAR_KRANK)
        equalize_arc_pair_shift(kra_arc_zoom, kra_arcs, BASE_ARC_PAIR)
        kra_blocks_t = fit_blocks_to_zoomed_arcs(
            kra_blocks_t, kra_arcs, kra_radial_t, kra_arc_zoom, BLOCK_PLACE_KRANK)
        if not a2_page:
            kra_blocks_t = refit_below_centered(
                kra_blocks_t, 4, kra_arcs, kra_radial_t, kra_arc_zoom)
            kra_blocks_t = refit_above_centered(
                kra_blocks_t, 0, kra_arcs, kra_radial_t, kra_arc_zoom)
            kra_blocks_t = refit_above_centered(
                kra_blocks_t, 6, kra_arcs, kra_radial_t, kra_arc_zoom)
            kultur_pos, _kultur_txt = kra_verts[2]
            kultur_half_w = text_w("Kultur/Geist", V_FONT_SIZE) / 2.0
            kra_blocks_t = refit_below_right_of(
                kra_blocks_t, 7, kra_arcs, kra_radial_t, kra_arc_zoom,
                kultur_pos[0], kultur_half_w)
            kra_blocks_t = equalize_block_pair_y(
                kra_blocks_t, BASE_ARC_PAIR, skip={4})
            kra_blocks_t = nudge_blocks(kra_blocks_t, BLOCK_FIT_NUDGE_KRANK)
            kra_blocks_t = nudge_blocks_frac(
                kra_blocks_t, BLOCK_FIT_NUDGE_FRAC_KRANK)
            kra_blocks_t = mirror_above_horizontal(
                kra_blocks_t, 0, 6, kra_arcs, kra_radial_t, kra_arc_zoom)

        ges_arc_zoom = panel_arc_zooms(
            ges_arcs, ges_labels_t, ges_radial_t, ges_inner_t, ARC_CLEAR_GESUND)
        equalize_arc_pair_shift(ges_arc_zoom, ges_arcs, BASE_ARC_PAIR)
        ges_blocks_t = fit_blocks_to_zoomed_arcs(
            ges_blocks_t, ges_arcs, ges_radial_t, ges_arc_zoom, BLOCK_PLACE_GESUND)
        if not a2_page:
            ges_blocks_t = refit_below_centered(
                ges_blocks_t, 3, ges_arcs, ges_radial_t, ges_arc_zoom,
                extra_lh=3)
            ges_blocks_t = refit_below_centered(
                ges_blocks_t, 4, ges_arcs, ges_radial_t, ges_arc_zoom,
                extra_lh=3)
            ges_blocks_t = match_block_y(ges_blocks_t, 3, 4)  # dm-02g = Höhe dm-06g
            ges_blocks_t = nudge_blocks(ges_blocks_t, BLOCK_FIT_NUDGE_GESUND)
            ges_blocks_t = nudge_blocks_frac(
                ges_blocks_t, BLOCK_FIT_NUDGE_FRAC_GESUND)
            ges_blocks_t = nudge_blocks_lh(
                ges_blocks_t, BLOCK_FIT_NUDGE_LH_GESUND, BLOCK_LH)

        # ---------------------------------------------------------------- SVG schreiben
        out = []
        out.append(f'<svg xmlns="http://www.w3.org/2000/svg" '
                   f'xmlns:xlink="http://www.w3.org/1999/xlink" '
                   f'viewBox="0 0 {PAGE_W:.2f} {PAGE_H:.2f}" '
                   f'width="{PAGE_W:.0f}" height="{PAGE_H:.0f}">')
        out.append(font_face_svg())
        out.append(f'  <rect x="0" y="0" width="{PAGE_W:.2f}" height="{PAGE_H:.2f}" '
                   f'fill="{BG}"/>')
        if os.path.isfile(bg_image):
            href = os.path.basename(bg_image)
            out.append(
                f'  <image href="{href}" '
                f'x="0" y="0" width="{PAGE_W:.2f}" height="{PAGE_H:.2f}" '
                f'preserveAspectRatio="none"/>'
            )

        # Hauptueberschrift ueber dem oberen Dreieck (zwei Zeilen, ~90% Breite)
        main_title_y = PAGE_MARGIN + MAIN_TITLE_FONT * 0.55
        title_draw_font = MAIN_TITLE_FONT + MAIN_TITLE_DRAW_BUMP
        if DE_TITLE_MATCH_EN and current_language() == "de" and not a2_page:
            en_lines = peek_lines(
                "en", "\n".join(MAIN_TITLE_LINES), context="main_title")
            title_draw_font = (
                _fitted_title_font(en_lines, MAIN_TITLE_WIDTH_FRAC)
                + MAIN_TITLE_DRAW_BUMP)
        title_draw_lh = title_draw_font * 1.12
        title_draw_y = main_title_y + MAIN_TITLE_DRAW_DY
        if current_language() == "de" and not a2_page:
            title_draw_y += DE_TITLE_DY_LH * title_draw_lh
        _title_spans = "".join(
            f'<tspan x="{PAGE_W / 2:.2f}" dy="{0 if i == 0 else title_draw_lh:.2f}">{line}</tspan>'
            for i, line in enumerate(_main_title))

        # Sektionsworte als Hintergrund (2× Titelgroesse; Farbe = BG − 5 %)
        wm_font = MAIN_TITLE_FONT * WATERMARK_SCALE
        krank_wm_y = (main_title_y + MAIN_TITLE_LINE_H * 2 + MAIN_TITLE_FONT * 0.38
                      - 0.8 * wm_font)  # 80 % Texthöhe nach oben
        ges_wm_y = ges_a[1] - (kra_a[1] - krank_wm_y)
        if a2_page:
            krank_wm_y += wm_font
            ges_wm_y += wm_font
        krank_opacity = WATERMARK_OPACITY
        if current_language() == "de" and not a2_page:
            krank_wm_y += KRANK_WM_DY_FRAC * wm_font
            krank_opacity = KRANK_WM_OPACITY
        bg_for_sample = bg_image if os.path.isfile(bg_image) else None
        krank_wm_fill = sample_bg_darker(
            bg_for_sample, PAGE_W, PAGE_H, PAGE_W / 2, krank_wm_y)
        ges_wm_fill = sample_bg_darker(
            bg_for_sample, PAGE_W, PAGE_H, PAGE_W / 2, ges_wm_y)


        def watermark(txt, y, fill, opacity=WATERMARK_OPACITY):
            out.append(f'  <text x="{PAGE_W / 2:.2f}" y="{y:.2f}" '
                       f'font-family="{FONT}" font-size="{wm_font:.2f}" '
                       f'font-weight="bold" fill="{fill}" '
                       f'fill-opacity="{opacity}" '
                       f'text-anchor="middle" dominant-baseline="central" '
                       f'letter-spacing="2">{txt}</text>')


        watermark(t("Krankheit", context="watermark.krank"),
                  krank_wm_y, krank_wm_fill, krank_opacity)
        watermark(t("Gesundheit", context="watermark.gesund"),
                  ges_wm_y, ges_wm_fill)

        out.append(f'  <text x="{PAGE_W / 2:.2f}" y="{title_draw_y:.2f}" '
                   f'font-family="{FONT_DERIVED}" font-size="{title_draw_font:.2f}" '
                   f'fill="{TXT_COLOR}" text-anchor="middle" '
                   f'dominant-baseline="central" letter-spacing="2">'
                   f'{_title_spans}</text>')

        # Krankheit oben
        render_panel(
            out, "krankheit", kra_a, kra_b, kra_c, kra_arcs, kra_verts,
            label_items=kra_labels_t, radial_all=kra_radial_t,
            block_items=kra_blocks_t if draw_seven_liners else None,
            inner_items=kra_inner_t, arc_zoom=kra_arc_zoom,
            fill_image=tri_krank if os.path.isfile(tri_krank) else None,
        )

        # Gesundheit unten
        render_panel(
            out, "gesundheit", ges_a, ges_b, ges_c, ges_arcs, ges_verts,
            label_items=ges_labels_t, radial_all=ges_radial_t,
            block_items=ges_blocks_t if draw_seven_liners else None,
            inner_items=ges_inner_t, arc_zoom=ges_arc_zoom,
            fill_image=tri_gesund if os.path.isfile(tri_gesund) else None,
        )

        out.append('</svg>')

        # Fusszeile nur auf der A2-Seite; "inner" (A0-Bibliothek) bleibt ohne.
        # Mitte der Gruppe = Mitte des Gesundheits-Dreiecks (Apex-x), nicht die Seitenmitte
        print(f"Dreieck Krankheit Apex-x {kra_a[0]:.1f}  Gesundheit Apex-x {ges_a[0]:.1f}  Seite {PAGE_W/2:.1f}")
        footer = (footer_svg(ges_a[0]) + qr_svg(
            (kra_a[0] + ges_a[0]) / 2.0,
            (_tri_cy(kra_a, kra_b, kra_c) + _tri_cy(ges_a, ges_b, ges_c)) / 2.0)) if a2_page else []
        svg = "\n".join(out[:-1] + footer + [out[-1]])

        # Seite ohne <svg>-Rahmen, ohne Seiten-Rect/Hintergrund (A0 legt beides selbst)
        inner_start = 1
        while inner_start < len(out) and (
            out[inner_start].lstrip().startswith("<rect ")
            or out[inner_start].lstrip().startswith("<defs")
            or "hintergrund" in out[inner_start]
        ):
            inner_start += 1
        inner = "\n".join(out[inner_start:-1])

        def _blocks(items, panel):
            by_idx = {}
            for idx, bx, by, w, t in items:
                by_idx.setdefault(idx, []).append((bx, by, w, t))
            blocks = []
            for idx, rows in by_idx.items():
                rows.sort(key=lambda r: r[1])
                blocks.append({
                    "idx": idx,
                    "panel": panel,
                    "x": rows[0][0],
                    "y0": rows[0][1],
                    "y1": rows[-1][1],
                    "words": [r[2] for r in rows],
                    "font": BLOCK_FONT,
                    "lh": BLOCK_LH,
                })
            return blocks

        kra_blocks = _blocks(kra_blocks_t, "kra")
        ges_blocks = _blocks(ges_blocks_t, "ges")
        return {
            "svg": svg,
            "inner": inner,
            "page_w": PAGE_W,
            "page_h": PAGE_H,
            "bg": BG,
            "bg_image": bg_image if os.path.isfile(bg_image) else None,
            "font": FONT,
            "txt_color": TXT_COLOR,
            "block_font": BLOCK_FONT,
            "block_lh": BLOCK_LH,
            "rad_font": RAD_FONT,
            "tri_h": SIDE * math.sqrt(3) / 2 * scale,
            "krank_wm_y": krank_wm_y,
            "ges_wm_y": ges_wm_y,
            "kra_blocks": kra_blocks,
            "ges_blocks": ges_blocks,
            "seven_blocks": kra_blocks + ges_blocks,
            "kra_radial": kra_radial_t,
            "ges_radial": ges_radial_t,
            "kra_leit_font": INNER_FONT * VORRECHTE_SCALE,
            "heading_font": INNER_FONT * VORRECHTE_SCALE * HEADING_TO_LEIT_SCALE,
        }
    finally:
        (R, FONT_SIZE, LINE_H, BLOCK_FONT, BLOCK_LH,
         RAD_FONT, RAD_GAP, V_FONT_SIZE, INNER_FONT) = _saved
        BLOCK_WRAP_MAX_LINES = _saved_wrap


def write_a2_jpg(svg, dpi=150, lang="de"):
    """A2 als eigenständige SVG und als PDF nach assets/soziale-gesundheit/{lang}/."""
    out_dir = sg_path(lang)
    os.makedirs(out_dir, exist_ok=True)
    FILE_BASENAME = {
        "de": "gesundheit-und-krankheit-des-sozialen-organismus",
        "en": "health-and-sickness-of-social-life",
        "es": "salud-y-enfermedad-de-la-convivencia-social",
    }
    base = FILE_BASENAME.get(lang, FILE_BASENAME["de"])
    out_jpg = os.path.join(out_dir, f"{base}-a2.jpg")
    jpg_w = round(420.0 / 25.4 * dpi)
    jpg_h = round(594.0 / 25.4 * dpi)
    out_pdf = os.path.join(out_dir, f"{base}-a2.pdf")

    with tempfile.TemporaryDirectory(prefix="a2-render-") as tmp:
        out_svg = os.path.join(tmp, ".a2-render.svg")
        with open(out_svg, "w", encoding="utf-8") as f:
            f.write(svg if svg.endswith("\n") else svg + "\n")
        copy_derived_font(tmp)
        for name in (HINTERGRUND_NAME, TRI_KRANK_NAME, TRI_GESUND_NAME):
            src = sg_path("web", name)
            if os.path.isfile(src):
                shutil.copy2(src, os.path.join(tmp, name))
        if os.path.isfile(QR_SRC):
            shutil.copy2(QR_SRC, os.path.join(tmp, QR_HREF))
        if os.path.isfile(AVATAR_SRC):
            shutil.copy2(AVATAR_SRC, os.path.join(tmp, AVATAR_HREF))
        png_tmp = os.path.join(tmp, ".a2-render.png")
        subprocess.run(
            ["rsvg-convert", "-w", str(jpg_w), "-h", str(jpg_h),
             out_svg, "-o", png_tmp],
            check=True,
        )
        subprocess.run(
            ["magick", png_tmp,
             "-density", str(dpi), "-units", "PixelsPerInch",
             "-quality", "92",
             out_jpg],
            check=True,
        )
        subprocess.run(
            ["magick", png_tmp,
             "-density", str(dpi), "-units", "PixelsPerInch",
             "-compress", "JPEG", "-quality", "92",
             out_pdf],
            check=True,
        )

    standalone, n_images = standalone_svg(svg)
    out_standalone = os.path.join(out_dir, f"{base}-a2.svg")
    with open(out_standalone, "w", encoding="utf-8") as f:
        f.write(standalone)
    print(f"wrote {out_pdf}  DIN A2  420×594 mm @ {dpi} dpi")
    print(f"wrote {out_jpg}  {jpg_w}×{jpg_h}")
    print(f"wrote {out_standalone}  {n_images} Bilder eingebettet")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(description="Soziale Gesundheit A2")
    _parser.add_argument("--lang", default="de",
                         help="Sprache (de, en, …)")
    _parser.add_argument("--dpi", type=int, default=150,
                         help="PDF-Raster (default 150, kein Druck)")
    _args = _parser.parse_args()
    from poster_i18n import set_language
    set_language(_args.lang)
    result = build_a2(a2_page=True, image_res="web")
    write_a2_jpg(result["svg"], dpi=_args.dpi, lang=_args.lang)
