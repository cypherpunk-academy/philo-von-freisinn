#!/usr/bin/env python3
"""
Soziale Gesundheit auf DIN A0 — A2-Inhalt, Freiraum unter beiden Tafeln ausgeglichen.

Je 7er-Gruppe ein Rechteck mit den YAML-Erklaertexten (ohne Titel/Schlagwort),
zwei Spalten: 1. innen, 2. aussen (halb versetzt), 3. wieder innen (Krankheit);
Gesundheit: aussen / innen / aussen.

A2 kommt aus build_a2() in halbkreise.py (kein SVG-Parse).
Krankheit rueckt etwas nach unten; Gesundheit so, dass der Freiraum darunter
dem Freiraum unter der Krankheit entspricht.
"""
import argparse
import base64
import importlib.util
import json
import math
import os
import re
import shutil
import struct
import subprocess
import xml.sax.saxutils as xml
import zlib

from poster_i18n import t, t_lines, translate_fields, load_layout_overrides

_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_ASSISTANT = os.path.dirname(os.path.dirname(_DIR))
YAML_PATH = os.path.join(
    _ASSISTANT, "sources", "typologies", "soziale-gesundheit.yaml")
HINTERGRUND = "hintergrund.jpg"
SG_ASSETS = os.path.join(_DIR, "assets", "soziale-gesundheit")

A0_W, A0_H = 8410.0, 11890.0
SHIFT_Y = 0.0
PAGE_MARGIN = 64.0
# Krankheit mit Halbkreisen etwas nach unten
KRA_NUDGE_Y = 320.0
# Web/Screen: A0 = 841×1189 mm → 4967×7022 px bei 150 dpi (kein Druck)
DPI = 150
JPG_W = round(841.0 / 25.4 * DPI)  # 4967
JPG_H = round(1189.0 / 25.4 * DPI)  # 7022

CARD_FILL = "#f4f1ea"
CARD_FILL_K = "#f0ebe3"
CARD_FILL_G = "#eceae3"
CARD_STROKE = "#b7b1a6"
LINE_COLOR = "#6a655c"

CARD_PAD = 14.0
CARD_RX = 14.0
COL_GAP = 16.0
ROW_GAP = 12.0
GROUP_GAP = 28.0
# Extra zwischen 1. und 3. Gruppe derselben Spalte (innen oben / aussen unten)
STACK_EXTRA = 180.0  # ~18 mm, Daumenbreit

# Sozialer Hauptsatz (Steiner) — Mitte zwischen Krankheit und Gesundheit
HAUPTSATZ = (
    "„Das Heil einer Gesamtheit von zusammenarbeitenden Menschen "
    "ist um so größer, je weniger der einzelne die Erträgnisse seiner "
    "Leistungen für sich beansprucht, das heißt, je mehr er von diesen "
    "Erträgnissen an seine Mitarbeiter abgibt, und je mehr seine eigenen "
    "Bedürfnisse nicht aus seinen Leistungen, sondern aus den Leistungen "
    "der anderen befriedigt werden.“"
)
HAUPTSATZ_COLOR = "#7A4A6E"   # gedämpftes Violett (Klint-nah)
HAUPTSATZ_FONT = 93.6         # war 104; −10 %
HAUPTSATZ_WIDTH_FRAC = 0.5265 # war 0.585; −10 %
HAUPTSATZ_LH = 1.69           # relativ zur Fontgröße
HAUPTSATZ_AUTHOR = "Rudolf Steiner"
HAUPTSATZ_AUTHOR_SCALE = 0.72  # Namenszeile etwas kleiner als das Zitat
HAUPTSATZ_X_RIGHT_FRAC = 0.01  # bisschen rechts der Mitte der zwei Anker-Überschriften
HAUPTSATZ_X_LEFT_LETTERS = 2   # zwei Buchstabenbreiten nach links

# Philo-Zeile im unteren Freifeld: Intro | Avatar | QR, darunter Cover-Leiste
AVATAR_SRC = os.path.join(_DIR, "..", "..", "assets", "avatar.png")
AVATAR_HREF = "avatar.png"
AVATAR_CAPTION = "Philo von Freisinn"
AVATAR_TRI_FRAC = 0.42  # kleiner, damit Intro + QR in eine Zeile passen
AVATAR_X_FRAC = 0.62
QR_SRC = os.path.join(SG_ASSETS, "qr-github.svg")
QR_HREF = "qr-github.svg"
QR_URL = (
    "https://cypherpunk-academy.github.io/philo-von-freisinn/soziale-gesundheit/"
)
QR_SIZE = 260.0
QR_CAPTION_COLOR = "#c43c32"  # warmes Rot über dem QR
PAGES_DIR = os.path.join(_ASSISTANT, "docs", "soziale-gesundheit")
MCP_URL = "https://api.ragxxx.com/mcp"
MANIFEST_PATH = os.path.join(_ASSISTANT, "assistant-manifest.yaml")
COVERS_DIR = os.path.normpath(
    os.path.join(_ASSISTANT, "..", "..", "assets", "covers"))
COVER_ASPECT = 2.0 / 3.0  # Breite / Höhe (800×1200)
COVER_H = 495.0  # 450 × 1,1
COVER_GAP_FRAC = 0.495  # 0,55 × 0,9 (10 % näher)
COVER_DX_H = 1.0  # eine Coverhöhe nach rechts
COVER_DY_H = 0.5  # eine halbe Coverhöhe nach unten
COVER_ROW_GAP = 70.0  # Abstand Philo-Zeile → Cover
COVER_ALIGN_SATZ = "Wer etwas kann und wer etwas braucht"
INTRO_FONT_SCALE = 0.38  # relativ zu HAUPTSATZ_FONT
_DE_MONTHS = {
    1: "Jan.", 2: "Feb.", 3: "März", 4: "Apr.", 5: "Mai", 6: "Juni",
    7: "Juli", 8: "Aug.", 9: "Sep.", 10: "Okt.", 11: "Nov.", 12: "Dez.",
}

# Vorübergehend ausgeblendet (Layout folgt)
HIDDEN_GROUPS = frozenset()

# yaml-id, Seite des 7er-Blocks, Tafel, Richtungs-Label
GROUPS = [
    ("dm-04k", "left",  "kra", "Recht \u2192 Wirtschaft"),
    ("dm-05k", "left",  "kra", "Wirtschaft \u2192 Recht"),
    ("dm-06k", "left",  "kra", "Wirtschaft \u2192 Geist"),
    ("dm-03k", "right", "kra", "Recht \u2192 Geist"),
    ("dm-01k", "right", "kra", "Geist \u2192 Recht"),
    ("dm-02k", "right", "kra", "Geist \u2192 Wirtschaft"),
    ("dm-04g", "left",  "ges", "Recht \u2192 Wirtschaft"),
    ("dm-05g", "left",  "ges", "Wirtschaft \u2192 Recht"),
    ("dm-06g", "left",  "ges", "Wirtschaft \u2192 Geist"),
    ("dm-03g", "right", "ges", "Recht \u2192 Geist"),
    ("dm-01g", "right", "ges", "Geist \u2192 Recht"),
    ("dm-02g", "right", "ges", "Geist \u2192 Wirtschaft"),
]

DIRECTION_SLUG = {
    1: "geist-recht",
    2: "geist-wirtschaft",
    3: "recht-geist",
    4: "recht-wirtschaft",
    5: "wirtschaft-recht",
    6: "wirtschaft-geist",
}
FILE_BASENAME = {
    "de": "gesundheit-und-krankheit-des-sozialen-organismus",
    "en": "health-and-sickness-of-social-life",
    "es": "salud-y-enfermedad-de-la-convivencia-social",
}
_SLUG_UMLAUT = str.maketrans({
    "ä": "ae", "ö": "oe", "ü": "ue",
    "Ä": "ae", "Ö": "oe", "Ü": "ue",
    "ß": "ss",
})


def slugify(text):
    s = (text or "").translate(_SLUG_UMLAUT).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-") or "aspekt"


def parse_yaml_id(yaml_id):
    m = re.fullmatch(r"dm-(\d+)([gk])", yaml_id)
    if not m:
        raise SystemExit(f"yaml_id unlesbar: {yaml_id}")
    feld = int(m.group(1))
    health = "gesund" if m.group(2) == "g" else "krank"
    slug = DIRECTION_SLUG.get(feld)
    if not slug:
        raise SystemExit(f"kein Richtungs-Slug fuer Feld {feld}")
    return health, feld, slug


def lighten_hex(color, mix=0.72):
    h = color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    r = round(r + (255 - r) * mix)
    g = round(g + (255 - g) * mix)
    b = round(b + (255 - b) * mix)
    return "#{:02x}{:02x}{:02x}".format(r, g, b)


def web_font_face_svg():
    href = "fonts/SpecialElite-Regular.ttf"
    return (
        "  <defs>\n"
        "    <style type=\"text/css\"><![CDATA[\n"
        f"      @font-face {{\n"
        f"        font-family: '{A2.FONT_DERIVED}';\n"
        f"        src: url('{href}') format('truetype');\n"
        f"      }}\n"
        "    ]]></style>\n"
        "  </defs>"
    )


def qr_caption_svg(x, y, size, pad):
    label = t("interaktiv", context="qr.caption")
    font = max(28.0, size * 0.16)
    cx = x + size / 2.0
    ty = y - pad - font * 0.35
    return (
        f'    <text x="{cx:.2f}" y="{ty:.2f}" '
        f'font-family="{A2.FONT_DERIVED}" font-size="{font:.2f}" '
        f'fill="{QR_CAPTION_COLOR}" text-anchor="middle" '
        f'dominant-baseline="central">{xml.escape(label)}</text>'
    )


def draw_qr(x, y, size, href=None):
    href = href or QR_HREF
    pad = size * 0.06
    return "\n".join([
        '  <g id="poster-qr">',
        qr_caption_svg(x, y, size, pad),
        f'    <rect x="{x - pad:.2f}" y="{y - pad:.2f}" '
        f'width="{size + 2 * pad:.2f}" height="{size + 2 * pad:.2f}" '
        f'rx="{pad:.2f}" fill="#ffffff"/>',
        f'    <image href="{href}" '
        f'x="{x:.2f}" y="{y:.2f}" '
        f'width="{size:.2f}" height="{size:.2f}" '
        f'preserveAspectRatio="xMidYMid meet"/>',
        "  </g>",
    ])


def write_qr_svg(path, url):
    """QR als SVG. Ohne segno bleibt die vorhandene Datei."""
    try:
        import segno
    except ImportError:
        if not os.path.isfile(path):
            raise SystemExit("QR fehlt und segno ist nicht installiert")
        print("QR  segno fehlt, vorhandene Datei bleibt")
        return
    qr = segno.make(url, error="m")
    qr.save(path, kind="svg", scale=8, dark="#2b2b2b", light=None,
            xmldecl=True)


def draw_aspect_group(fi, font, lh):
    yaml_id = fi["yaml_id"]
    idx = fi["aspect_index"]
    db = fi.get("draw_block", fi["block"])
    hit = (
        f'    <rect class="hit" x="{fi["x"]:.2f}" y="{fi["y"]:.2f}" '
        f'width="{fi["w"]:.2f}" height="{fi["h"]:.2f}" '
        f'fill="none"/>'
    )
    body = draw_aspect_bare(
        fi["x"], fi["y"], fi["w"], font, lh, db,
        title_body_gap=FAN_TITLE_BODY_GAP,
        keyword=db.get("keyword"))
    return (
        f'  <g id="aspect-{yaml_id}-{idx}" class="aspect" '
        f'data-fan="{yaml_id}" data-index="{idx}">\n'
        f"{hit}\n{body}\n  </g>"
    )



def _a2_module():
    path = os.path.join(_DIR, "scripts", "generate-a2.py")
    spec = importlib.util.spec_from_file_location("halbkreise", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


A2 = _a2_module()
FONT = A2.FONT
TXT_COLOR = A2.TXT_COLOR
BG = A2.BG
text_w = A2.text_w
load_yaml_fields = A2.load_yaml_fields


# Nur die ausgegebene SVG-Datei. FONT bleibt Georgia, damit das PDF gleich bleibt.
_STANDALONE_FAMILY = "Georgia, 'Gelasio', serif"
_FONTS_DIR = os.path.join(_DIR, "assets", "fonts")
_GELASIO_FACES = (
    ("normal", 400, "Gelasio-Regular.ttf"),
    ("normal", 700, "Gelasio-Bold.ttf"),
    ("italic", 400, "Gelasio-Italic.ttf"),
    ("italic", 700, "Gelasio-BoldItalic.ttf"),
)
_IMAGE_TAG_RE = re.compile(r"<image\b[^>]*>", re.IGNORECASE)
_HREF_ATTR_RE = re.compile(
    r"""(?P<attr>href)\s*=\s*(?P<q>["'])(?P<url>.*?)(?P=q)""")
_XLINK_HREF_RE = re.compile(
    r"""\s*xlink:href\s*=\s*(?P<q>["'])(?P<url>.*?)(?P=q)""")
_DATA_MIME = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
    ".ttf": "font/ttf",
}


def _asset_dirs():
    return (
        os.path.join(SG_ASSETS, "web"),
        SG_ASSETS,
        os.path.join(_DIR, "assets", "fonts"),
        os.path.normpath(os.path.join(_DIR, "..", "..", "assets")),
        COVERS_DIR,
    )


def _resolve_local_href(url):
    """Lokale Bild-URL auflösen. data:, http(s) und Fragmente bleiben außen."""
    if url.startswith(("data:", "http://", "https://", "#")):
        return None
    path = url
    if url.startswith("file://"):
        from urllib.parse import unquote, urlparse
        path = unquote(urlparse(url).path)
    if os.path.isfile(path):
        return path
    name = os.path.basename(path)
    for folder in _asset_dirs():
        candidate = os.path.join(folder, name)
        if os.path.isfile(candidate):
            return candidate
    raise SystemExit(f"Lokale Bilddatei nicht gefunden: {url}")


def _svg_external_refs(text):
    refs = []
    refs.extend(
        m.group(2) for m in re.finditer(
            r"""(?:xlink:)?href\s*=\s*(['"])(.*?)\1""", text))
    refs.extend(
        m.group(2) for m in re.finditer(
            r"""url\(\s*(['"]?)([^)'"]+)\1\s*\)""", text))
    external = []
    for ref in refs:
        ref = ref.strip()
        if not ref or ref.startswith("#") or ref.startswith("data:"):
            continue
        external.append(ref)
    return external


def _data_uri(path):
    ext = os.path.splitext(path)[1].lower()
    mime = _DATA_MIME.get(ext)
    if mime is None:
        raise SystemExit(f"Unbekannter Dateityp für Data-URI: {path}")
    if ext == ".svg":
        with open(path, encoding="utf-8") as f:
            external = _svg_external_refs(f.read())
        if external:
            raise SystemExit(
                f"{path} verweist nach außen und ist nicht allein einbettbar: "
                + ", ".join(external))
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def embed_local_images(svg):
    """Jedes <image>-href auf eine lokale Datei durch eine Data-URI ersetzen.

    Nur href; xlink:href wird entfernt (keine Doppel-Einbettung).
    """
    embedded = 0
    cache = {}

    def repl_tag(match):
        nonlocal embedded
        tag = _XLINK_HREF_RE.sub("", match.group(0))
        replaced = 0

        def repl_href(hm):
            nonlocal replaced
            path = _resolve_local_href(hm.group("url"))
            if path is None:
                return hm.group(0)
            replaced += 1
            uri = cache.get(path)
            if uri is None:
                uri = _data_uri(path)
                cache[path] = uri
            return f'{hm.group("attr")}={hm.group("q")}{uri}{hm.group("q")}'

        tag = _HREF_ATTR_RE.sub(repl_href, tag)
        if replaced:
            embedded += 1
        return tag

    svg = _IMAGE_TAG_RE.sub(repl_tag, svg)
    if embedded == 0:
        raise SystemExit("Keine Bilder zum Einbetten gefunden")
    return svg, embedded


def _uses_bold_italic(svg):
    """True, wenn ein Element zugleich fett und kursiv setzt (kein Erben)."""
    for m in re.finditer(r"<(?:text|tspan|g)\b[^>]*>", svg):
        tag = m.group(0)
        bold = re.search(
            r"""font-weight\s*=\s*["'](?:bold|700)["']""", tag)
        italic = re.search(
            r"""font-style\s*=\s*["']italic["']""", tag)
        if bold and italic:
            return True
    return False


def _font_face_rule(family, style, weight, path):
    uri = _data_uri(path)
    return (
        "      @font-face {\n"
        f"        font-family: '{family}';\n"
        f"        font-style: {style};\n"
        f"        font-weight: {weight};\n"
        f"        src: url('{uri}') format('truetype');\n"
        "      }"
    )


def embed_standalone_fonts(svg):
    """Special Elite und Gelasio als Base64-@font-face. Georgia bleibt Systemschrift."""
    special = A2.FONT_DERIVED_FILE
    if not os.path.isfile(special):
        raise SystemExit(f"Special Elite fehlt: {special}")
    special_uri = _data_uri(special)
    svg, n = re.subn(
        r"(font-family:\s*'Special Elite';\s*src:\s*url\(')[^']+('\))",
        lambda m: m.group(1) + special_uri + m.group(2),
        svg,
        count=1,
    )
    if n != 1:
        raise SystemExit("Special-Elite-@font-face nicht gefunden")
    rules = []
    for style, weight, name in _GELASIO_FACES:
        if style == "italic" and weight == 700 and not _uses_bold_italic(svg):
            continue
        path = os.path.join(_FONTS_DIR, name)
        if not os.path.isfile(path):
            raise SystemExit(f"Gelasio fehlt: {path}")
        rules.append(_font_face_rule("Gelasio", style, weight, path))
    marker = "    ]]></style>"
    if marker not in svg:
        raise SystemExit("CSS-Block für Schriften nicht gefunden")
    return svg.replace(marker, "\n".join(rules) + "\n" + marker, 1)


def standalone_svg(svg):
    """Eigenständige Fassung: Bilder und Schriften inline, Text bleibt Text.

    Die Schriftfamilie der Ausgabe wird auf Georgia, Gelasio gesetzt.
    Das Render-SVG für das PDF behält FONT unverändert.
    """
    svg, n_images = embed_local_images(svg)
    needle = f'font-family="{FONT}"'
    n_family = svg.count(needle)
    if n_family == 0:
        raise SystemExit("Georgia-Familie im SVG nicht gefunden")
    svg = svg.replace(needle, f'font-family="{_STANDALONE_FAMILY}"')
    return embed_standalone_fonts(svg), n_images


def git_version_meta():
    """Kurze Git-Kennung und Datum der HEAD-Version (Hilfsrepo)."""
    repo = os.path.normpath(os.path.join(_DIR, "..", ".."))
    sha = subprocess.check_output(
        ["git", "-C", repo, "rev-parse", "--short=10", "HEAD"],
        text=True,
    ).strip()
    ymd = subprocess.check_output(
        ["git", "-C", repo, "log", "-1", "--format=%cs"],
        text=True,
    ).strip()
    year, month, day = (int(p) for p in ymd.split("-"))
    month_name = t(_DE_MONTHS[month], context=f"month.{month}")
    date = f"{day:02d}. {month_name} {year}"
    return sha, date


PHILO_INTRO_BODY = (
    "Philo von Freisinn ist ein KI-Assistent, der innerhalb von KI-Chats wie "
    "Claude, Grok und Kimi läuft. Er ist spezialisiert auf die philosophischen "
    "Schriften von Rudolf Steiner, auf seiner Dreigliederungsidee und das erste "
    "praktische Lebendigwerden dieser Idee in der Open-Source-Kultur, Free "
    "Software und den Cypherpunks. Folgende {n_primary} Bücher Steiners stehen "
    "im Zentrum. Weitere {n_secondary} Bücher, Vorträge und weitere Inhalte zu "
    "den Kernthemen sind im KI-Korpus vorhanden. Kopiere hier {mcp_url} die "
    "Adresse und füge sie in deinen KI-Chat als Plugin oder Konnektor ein."
)


def _manifest_list(name):
    """Einfache YAML-Liste unter einem Schlüssel lesen (ohne PyYAML)."""
    with open(MANIFEST_PATH, encoding="utf-8") as f:
        src = f.read()
    m = re.search(rf"(?m)^{re.escape(name)}:\s*\n((?:^[ \t]+- .+\n(?:^[ \t]+.+\n)*)*)",
                  src)
    if not m:
        return []
    return re.findall(r"^[ \t]+- (.+)$", m.group(1), re.M)


def corpus_counts():
    """Primärbücher und übrige Korpus-Texte aus dem Assistant-Manifest."""
    primary = _manifest_list("primary-books")
    secondary = _manifest_list("secondary-books") + _manifest_list(
        "secondary-lectures")
    return len(primary), len(secondary), primary


def primary_cover_files(book_dirs):
    """Cover-JPGs der Primärbücher in Manifest-Reihenfolge."""
    covers = []
    books_root = os.path.join(_ASSISTANT, "..", "..", "books")
    books_root = os.path.normpath(books_root)
    for book_dir in book_dirs:
        mf = os.path.join(books_root, book_dir, "book-manifest.yaml")
        if not os.path.isfile(mf):
            raise SystemExit(f"book-manifest fehlt: {mf}")
        with open(mf, encoding="utf-8") as f:
            text = f.read()
        mid = re.search(r"(?m)^book-id:\s*([0-9a-fA-F-]{36})\s*$", text)
        if not mid:
            raise SystemExit(f"book-id fehlt in {mf}")
        uuid = mid.group(1)
        path = os.path.join(COVERS_DIR, f"{uuid}.jpg")
        if not os.path.isfile(path):
            raise SystemExit(f"Cover fehlt: {path}")
        covers.append({"uuid": uuid, "path": path, "href": f"{uuid}.jpg"})
    return covers


def philo_intro_text(n_primary, n_secondary):
    body = t(PHILO_INTRO_BODY, context="philo_intro")
    return body.format(
        n_primary=n_primary, n_secondary=n_secondary, mcp_url=MCP_URL)


def wrap_text(text, size, max_w, bold=False):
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


PARA_GAP = 1.15  # Abstand zwischen den 7 Aspekten (in lh)
TITLE_BODY_GAP = 0.15  # kleiner Zusatz nach der Titelzeile
FILL_OPACITY = 0.2

# Fächer-Layout (linke + rechte Halbkreise Krankheit/Gesundheit)
FAN_LEFT_Y_SHIFT = -260.0    # dm-04k nach oben (dm-04g nutzt Abstand zu dm-05k)
FAN_ORDER = (
    "dm-04k", "dm-05k", "dm-06k",
    "dm-03k", "dm-01k", "dm-02k",
    "dm-04g", "dm-05g", "dm-06g",
    "dm-03g", "dm-01g", "dm-02g",
)
# Gemeinsame Verschiebung: gleicher Pixelabstand für alle IDs
FAN_SHARED_NUDGES = (
    {
        "ids": ("dm-04k", "dm-05k", "dm-06k"),
        "y_blocks": 3.5,          # 2 + 1,5 Texthöhen nach unten
        "x_frac": 1.0 / 3.0 - 0.1,  # ⅓ rechts, dann ein klein wenig links
    },
    {
        "ids": ("dm-03k", "dm-01k", "dm-02k"),
        "y_blocks": 4.0,          # 3 + 1 Texthöhe nach unten
    },
    {
        "ids": ("dm-03g", "dm-01g", "dm-02g"),
        "y_blocks": 6.0,          # 4 + 2 Texthöhen nach unten
    },
    {
        "ids": ("dm-04g", "dm-05g", "dm-06g"),
        "y_blocks": 0.5,          # eine halbe Texthöhe nach unten
    },
)
FAN_GROUPS = {
    # --- Krankheit links ---
    "dm-04k": {
        "panel": "kra", "side": "left",
        "arc": 0, "open": "left", "y_mode": "page_top",
        "heading_room": True,
        "v_align": "top",
        "x_shift": 780.0,
        "heading_lines": ["Die Politik führt Krieg", "für die Wirtschaft"],
    },
    "dm-05k": {
        "panel": "kra", "side": "left",
        "arc": 1, "open": "right", "y_mode": "top_at_sibling_center",
        "relative_to": "dm-04k",
        "x_shift": 1280.0,
        "align_heading_to": {
            "yaml_id": "dm-04k",
            "aspect_index": 2,
            "y_shift_lh": 0.4,  # ein klein wenig nach unten
        },
    },
    "dm-06k": {
        "panel": "kra", "side": "left",
        "arc": 3, "open": "left", "y_mode": "below",
        "below": "dm-04k",
        "heading_room": True,
        "v_align": "top",
        "y_shift_heading_lh": 1.0,   # ganze Überschrift-Zeilenhöhe nach unten
        "x_shift": 780.0,
        "x_shift_text_frac": 0.2,    # 20 % Textbreite nach rechts
        "heading_lines": ["Das Geld kauft", "unser Denken"],
    },
    # --- Krankheit rechts (spiegelbildlich zu 04/05/06k) ---
    "dm-03k": {
        "panel": "kra", "side": "right",
        "arc": 6, "open": "right", "y_mode": "page_top",
        "heading_room": True,
        "v_align": "top",
        "x_shift": 780.0,
        "heading_lines": ["Die Politik bestimmt,", "was wir wissen sollen"],
    },
    "dm-01k": {
        "panel": "kra", "side": "right",
        "arc": 7, "open": "left", "y_mode": "top_at_sibling_center",
        "relative_to": "dm-03k",
        "x_shift": 1280.0,
        "heading_lines": ["Die Ideologie wird", "zum Gesetz"],
        "align_heading_to": {
            "yaml_id": "dm-03k",
            "aspect_index": 3,
        },
    },
    "dm-02k": {
        "panel": "kra", "side": "right",
        "arc": 4, "open": "right", "y_mode": "below",
        "below": "dm-03k",
        "heading_room": True,
        "v_align": "top",
        "y_shift_heading_lh": 1.0,
        "x_shift": 780.0,
        "x_shift_text_frac": -0.2,   # spiegelbildlich zu dm-06k (+0.2)
        "heading_lines": ["Der Geist erfindet", "Bedürfnisse"],
    },
    # --- Gesundheit links ---
    "dm-04g": {
        "panel": "ges", "side": "left",
        "arc": 0, "open": "right", "y_mode": "heading_gap",
        "ref_bottom": "dm-05k",
        "heading_gap_ref": ("dm-06k", "dm-04k"),
        "heading_room": True,
        "v_align": "top",
        "x_shift": 1280.0,
        "align_heading_to": {
            "yaml_id": "dm-06k",
            "aspect_index": 4,
        },
        # letzter Text bleibt oberhalb der Überschrift von dm-05g
        "align_last_above_heading": {
            "yaml_id": "dm-05g",
            "gap_lh": 1.0,
        },
        "y_nudge_after_blocks": 1.5,  # +3 unten, dann 1 Texthöhe nach oben
        "x_nudge_frac": 0.35,         # ½ rechts, dann ein kleines Stück links
    },
    "dm-05g": {
        "panel": "ges", "side": "left",
        "arc": 1, "open": "left", "y_mode": "top_at_sibling_center",
        "relative_to": "dm-04g",
        "y_shift_block": 1.5,  # bleibt stehen, wenn dm-04g um 0.5 nach oben geht
        "x_shift": 780.0,
        "x_shift_text_frac": 0.15,   # 15 % Textbreite nach rechts
        "heading_lines": ["Die Wirtschaft", "trägt den Staat"],
        "align_heading_to": {
            "yaml_id": "dm-04g",
            "aspect_index": 3,
        },
        # unterster Text auf einer Linie mit dem 4. Text von dm-06g
        "align_last_to": {
            "yaml_id": "dm-06g",
            "aspect_index": 3,
            "y_shift_blocks": -0.5,  # noch eine halbe Texthöhe nach oben
        },
        "y_nudge_after_blocks": -2.0,  # noch eine Texthöhe nach oben
        "x_nudge_frac": 2.0 / 3.0,    # 1 nach rechts, dann ⅓ nach links
    },
    "dm-06g": {
        "panel": "ges", "side": "left",
        "arc": 3, "open": "right", "y_mode": "below",
        "below": "dm-04g",
        "heading_room": True,
        "v_align": "top",
        "x_shift": 1280.0,
        "x_shift_text_frac": -0.2,   # 20 % Textbreite nach links
        "heading_lines": ["Die Wirtschaft", "ermöglicht das Leben"],
        "align_heading_to": {
            "yaml_id": "dm-05g",
            "aspect_index": 4,
        },
        "shift_down_to_page": True,
        "heading_lift_clear": True,
        "y_nudge_blocks": -1.5,  # 1,5 Texthöhen nach oben, ganzer Fächer
        "y_nudge_after_blocks": -1.0,  # eine Texthöhe nach oben
        "x_nudge_frac": 2.0 / 3.0,     # 1 nach rechts, dann ⅓ nach links
    },
    # --- Gesundheit rechts (spiegelbildlich zu 04/05/06g) ---
    "dm-03g": {
        "panel": "ges", "side": "right",
        "arc": 6, "open": "left", "y_mode": "below",
        "below": "dm-02k",
        "heading_room": True,
        "v_align": "top",
        "y_shift_block": 1,
        "x_shift": 1280.0,
    },
    "dm-01g": {
        "panel": "ges", "side": "right",
        "arc": 7, "open": "right", "y_mode": "top_at_sibling_center",
        "relative_to": "dm-03g",
        "y_shift_block": 0,  # eine Texthöhe nach oben (war 1)
        "y_shift_tri_frac": 1.0,  # eine Dreieckshöhe nach unten
        "x_shift": 780.0,
        "x_shift_text_frac": -0.15,  # spiegelbildlich zu dm-05g (+0.15)
        "heading_lines": ["Sachkenntnis prägt", "das Recht"],
        "align_heading_to": {
            "yaml_id": "dm-03g",
            "aspect_index": 4,
        },
    },
    "dm-02g": {
        "panel": "ges", "side": "right",
        "arc": 4, "open": "left", "y_mode": "below",
        "below": "dm-03g",
        "heading_room": True,
        "v_align": "top",
        "y_shift_heading_lh": 1.0,
        "x_shift": 1280.0,
        "x_shift_text_frac": 0.2,    # spiegelbildlich zu dm-06g (−0.2)
        "y_nudge_after_blocks": 1.0 / 3.0,  # ein Drittel Texthöhe nach unten
    },
}
FAN_ARC_HEIGHT = 2600.0
FAN_ARC_BULGE = 600.0
FAN_PAIR_GAP = 48.0  # horizontaler Abstand zwischen beiden Fächern
FAN_TEXT_WIDTH_SCALE = 1.05  # Textkästen etwas breiter → weniger Zeilen
# Vertikale Abstände im Fächer (in lh), vgl. Karten-Beispiel
FAN_TITLE_BODY_GAP = 0.0    # Überschrift → eigener Text (= normaler lh-Schritt)
FAN_ASPECT_GAP = 1.0       # mindestens eine Leerzeile zwischen den Texten
FAN_FIELD_HEADING_GAP = 1.0  # Feld-Titel → erster Aspekt-Titel
KEYWORD_ABOVE = 1.05       # Schlagwort über der Titel-Grundlinie (draw_aspect_bare)
# Schlagsatz unter dem grauen Schlagwort: 50 % größer, Umbruch bis zwei Zeilen
SATZ_SCALE = 1.5


def wrap_aspects(aspects, font, inner_w, *, split_keyword=False, body_key="kurztext"):
    """Je Aspekt: Titelzeile(n) + Erklaertext.

    split_keyword: Schlagsatz als Titel, Schlagwort separat (A0-Fächer).
    body_key: A0 setzt kurztext; fehlt er, fällt auf text zurück.
    """
    out = []
    for a in aspects:
        if split_keyword:
            title = wrap_text(
                a["schlagsatz"], font * SATZ_SCALE, inner_w, bold=True)
            keyword = a["schlagwort"]
        else:
            title = wrap_text(f"{a['schlagwort']}: {a['schlagsatz']}", font, inner_w)
            keyword = None
        body = (a.get(body_key) or "").strip() or a.get("text") or ""
        out.append({
            "title": title,
            "body": wrap_text(body, font, inner_w),
            "keyword": keyword,
            "text": body,
            "schlagsatz": a["schlagsatz"],
        })
    return out


def group_height(blocks, font, lh):
    """Hoehe passend zu draw_group (ohne Cursor-Bug)."""
    n_lines = 0
    for b in blocks:
        n_lines += len(b["title"]) + len(b["body"])
    n_aspects = len(blocks)
    # zwischen Titel und Body je Aspekt + zwischen Aspekten
    n_title_body = n_aspects  # je einmal TITLE_BODY_GAP
    n_gaps = max(0, n_aspects - 1)
    # first baseline bei CARD_PAD + font*0.45; last line + font*0.55 + CARD_PAD
    return (
        CARD_PAD * 2
        + font
        + max(0, n_lines - 1) * lh
        + n_title_body * lh * TITLE_BODY_GAP
        + n_gaps * lh * PARA_GAP
    )


def draw_group(x, y, w, h, font, lh, blocks, fill):
    ty = y + CARD_PAD + font * 0.45
    esc = xml.escape
    tx = x + CARD_PAD
    parts = [
        f'    <rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" '
        f'rx="{CARD_RX:.2f}" ry="{CARD_RX:.2f}" fill="{fill}" '
        f'fill-opacity="{FILL_OPACITY}" stroke="{CARD_STROKE}" '
        f'stroke-width="1.2" stroke-opacity="{FILL_OPACITY}"/>',
        f'    <text font-family="{FONT}" font-size="{font:.2f}" '
        f'fill="{TXT_COLOR}" dominant-baseline="central">',
    ]
    cursor = ty
    for bi, block in enumerate(blocks):
        if bi:
            cursor += lh * PARA_GAP
        for i, line in enumerate(block["title"]):
            parts.append(
                f'      <tspan x="{tx:.2f}" y="{cursor:.2f}" '
                f'font-weight="bold">{esc(line)}</tspan>')
            cursor += lh
        cursor += lh * TITLE_BODY_GAP
        for line in block["body"]:
            parts.append(
                f'      <tspan x="{tx:.2f}" y="{cursor:.2f}">'
                f'{esc(line)}</tspan>')
            cursor += lh
    parts.append("    </text>")
    return "\n".join(parts)


def schlagsatz_fonts(font, lh):
    """Schlagsatz 50 % größer als Schlagwort und Fließtext, gleiche Zeilenproportion."""
    return font * SATZ_SCALE, lh * SATZ_SCALE


def satz_baselines(y, font, title_font):
    """Schlagwort bleibt auf seiner Höhe; der größere Satz beginnt darunter.

    Rückgabe: (Schlagwort-Grundlinie, erste Satz-Grundlinie).
    """
    kw_y = y - 0.60 * font
    ty = kw_y + font * 0.50 + font * 0.22 + title_font * 0.50
    return kw_y, ty


def draw_aspect_bare(x, y, w, font, lh, block, title_body_gap=TITLE_BODY_GAP,
                     baseline_font=None, keyword=None, keyword_opacity=0.3):
    """Einzelnen Aspekt ohne Karten-Rechteck zeichnen.

    keyword: graues Schlagwort über dem Schlagsatz. Der Schlagsatz ist größer
    und darf zwei Zeilen haben; der Fließtext beginnt darunter.
    """
    esc = xml.escape
    if keyword:
        title_font, title_lh = schlagsatz_fonts(font, lh)
        kw_y, ty = satz_baselines(y, font, title_font)
    else:
        title_font, title_lh = font, lh
        base = baseline_font if baseline_font is not None else font
        kw_y, ty = None, y + base * 0.45
    parts = []
    if keyword:
        parts.append(
            f'    <text x="{x:.2f}" y="{kw_y:.2f}" '
            f'font-family="{FONT}" font-size="{font:.2f}" font-weight="bold" '
            f'fill="{TXT_COLOR}" fill-opacity="{keyword_opacity:.2f}" '
            f'dominant-baseline="central">{esc(keyword)}</text>')
    parts.append(
        f'    <text font-family="{FONT}" '
        f'fill="{TXT_COLOR}" dominant-baseline="central">')
    cursor = ty
    for line in block["title"]:
        parts.append(
            f'      <tspan x="{x:.2f}" y="{cursor:.2f}" '
            f'font-size="{title_font:.2f}" font-weight="bold">{esc(line)}</tspan>')
        cursor += title_lh
    cursor += title_lh * title_body_gap
    for line in block["body"]:
        parts.append(
            f'      <tspan x="{x:.2f}" y="{cursor:.2f}" '
            f'font-size="{font:.2f}">{esc(line)}</tspan>')
        cursor += lh
    parts.append("    </text>")
    return "\n".join(parts)


def draw_fan_heading(cx, y, lines, font_size, align="center"):
    """Feld-Titel über dem ersten Text (Special Elite).

    align=left: alle Zeilen am linken Rand des Textrahmens.
    align=right: alle Zeilen am rechten Rand des Fließtexts.
    align=center: alle Zeilen mittig über dem Textrahmen.
    cx ist dieser Rand bzw. diese Mitte.
    """
    esc = xml.escape
    lh = font_size * 1.12
    anchor = {"left": "start", "right": "end", "center": "middle"}.get(
        align, "middle")
    x = cx
    parts = [
        f'    <text font-family="{A2.FONT_DERIVED}" font-size="{font_size:.2f}" '
        f'fill="{TXT_COLOR}" text-anchor="{anchor}" '
        f'dominant-baseline="central">',
    ]
    cursor = y
    for i, line in enumerate(lines):
        parts.append(
            f'      <tspan x="{x:.2f}" y="{cursor:.2f}">{esc(line)}</tspan>')
        if i + 1 < len(lines):
            cursor += lh
    parts.append("    </text>")
    return "\n".join(parts)


def draw_hauptsatz(cx, cy, lines, font_size, color, author=None):
    """Sozialen Hauptsatz zentriert, kursiv, in der freien Bandmitte."""
    esc = xml.escape
    lh = font_size * HAUPTSATZ_LH
    total_h = max(0, len(lines) - 1) * lh
    y0 = cy - total_h / 2.0
    parts = [
        f'    <text font-family="{FONT}" font-size="{font_size:.2f}" '
        f'font-style="italic" fill="{color}" text-anchor="middle" '
        f'dominant-baseline="central">',
    ]
    cursor = y0
    for i, line in enumerate(lines):
        parts.append(
            f'      <tspan x="{cx:.2f}" y="{cursor:.2f}">{esc(line)}</tspan>')
        if i + 1 < len(lines):
            cursor += lh
    parts.append("    </text>")
    if author:
        author_size = font_size * HAUPTSATZ_AUTHOR_SCALE
        author_y = cursor + lh * 0.85
        parts.append(
            f'    <text x="{cx:.2f}" y="{author_y:.2f}" '
            f'font-family="{FONT}" font-size="{author_size:.2f}" '
            f'font-style="italic" fill="{color}" text-anchor="middle" '
            f'dominant-baseline="central">{esc(author)}</text>')
    return "\n".join(parts)


def draw_philo_band(cx, cy, diameter, caption, font_size, intro_lines,
                    intro_font, intro_x, qr_size, covers, cover_y, cover_h,
                    cover_gap, cover_dx_w=0.0):
    """Eine Zeile Intro | Avatar | QR, darunter die Primär-Cover."""
    r = diameter / 2.0
    clip_id = "philo-avatar-clip"
    shadow_id = "cover-shadow"
    esc = xml.escape
    isize = intro_font
    qsize = qr_size
    # QR rechts vom Avatar, vertikal zentriert
    gap_av_qr = max(36.0, diameter * 0.12)
    qr_x = cx + r + gap_av_qr
    qr_y = cy - qsize / 2.0
    pad = qsize * 0.06
    cap_y = cy + r + font_size * 0.85
    parts = [
        "  <defs>",
        f'    <clipPath id="{clip_id}">',
        f'      <circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}"/>',
        "    </clipPath>",
        f'    <filter id="{shadow_id}" x="-8%" y="-6%" width="120%" height="125%">',
        '      <feDropShadow dx="10" dy="14" stdDeviation="12" '
        'flood-color="#2b2b2b" flood-opacity="0.28"/>',
        "    </filter>",
        "  </defs>",
    ]
    if intro_lines:
        lh = isize * 1.35
        total_h = max(0, len(intro_lines) - 1) * lh
        y0 = cy - total_h / 2.0
        parts.append(
            f'  <text font-family="{FONT}" font-size="{isize:.2f}" '
            f'font-style="italic" fill="{TXT_COLOR}" text-anchor="end" '
            f'dominant-baseline="central">')
        cursor = y0
        for i, line in enumerate(intro_lines):
            parts.append(
                f'    <tspan x="{intro_x:.2f}" y="{cursor:.2f}">'
                f'{esc(line)}</tspan>')
            if i + 1 < len(intro_lines):
                cursor += lh
        parts.append("  </text>")
    parts.extend([
        f'  <image href="{AVATAR_HREF}" '
        f'x="{cx - r:.2f}" y="{cy - r:.2f}" '
        f'width="{diameter:.2f}" height="{diameter:.2f}" '
        f'clip-path="url(#{clip_id})" preserveAspectRatio="xMidYMid slice"/>',
        f'  <text x="{cx:.2f}" y="{cap_y:.2f}" '
        f'font-family="{A2.FONT_DERIVED}" font-size="{font_size:.2f}" '
        f'fill="{TXT_COLOR}" text-anchor="middle" '
        f'dominant-baseline="central">{esc(caption)}</text>',
        qr_caption_svg(qr_x, qr_y, qsize, pad),
        f'  <rect x="{qr_x - pad:.2f}" y="{qr_y - pad:.2f}" '
        f'width="{qsize + 2 * pad:.2f}" height="{qsize + 2 * pad:.2f}" '
        f'rx="{pad:.2f}" fill="#ffffff"/>',
        f'  <image href="{QR_HREF}" '
        f'x="{qr_x:.2f}" y="{qr_y:.2f}" '
        f'width="{qsize:.2f}" height="{qsize:.2f}" '
        f'preserveAspectRatio="xMidYMid meet"/>',
    ])
    if covers:
        n = len(covers)
        cover_w = cover_h * COVER_ASPECT
        total_w = n * cover_w + max(0, n - 1) * cover_gap
        x0 = (A0_W - total_w) / 2.0 + COVER_DX_H * cover_h + cover_dx_w * cover_w
        for i, cov in enumerate(covers):
            x = x0 + i * (cover_w + cover_gap)
            parts.append(
                f'  <image href="{cov["href"]}" '
                f'x="{x:.2f}" y="{cover_y:.2f}" '
                f'width="{cover_w:.2f}" height="{cover_h:.2f}" '
                f'filter="url(#{shadow_id})" '
                f'preserveAspectRatio="xMidYMid slice"/>')
    return "\n".join(parts)


def legacy_block_height(block, font, lh, inner_w):
    """Aspekthöhe in der alten Schlagsatzgröße.

    Die von Hand gesetzten Verschiebungen bleiben in dieser Einheit.
    Der größere Schlagsatz schiebt den Fließtext zusätzlich über die echte Höhe.
    """
    satz = (block.get("schlagsatz") or "").strip()
    n_title = (
        len(wrap_text(satz, font, inner_w)) if satz else len(block.get("title") or [])
    )
    n_body = len(block.get("body") or [])
    return (
        font
        + max(0, n_title - 1) * lh
        + lh
        + FAN_TITLE_BODY_GAP * lh
        + max(0, n_body - 1) * lh
    )


def fan_block_height(block, font, lh):
    """Höhe eines Fächer-Aspekts passend zu draw_aspect_bare.

    Mit Schlagwort ist der Schlagsatz größer; der Mehrplatz liegt unter ihm,
    damit der folgende Fließtext und das nächste Feld nach unten rücken.
    """
    n_title = len(block["title"])
    n_body = len(block["body"])
    if not block.get("keyword"):
        return (
            font
            + max(0, n_title - 1) * lh
            + lh  # normaler Schritt Titel → erster Body
            + FAN_TITLE_BODY_GAP * lh
            + max(0, n_body - 1) * lh
        )
    title_font, title_lh = schlagsatz_fonts(font, lh)
    _kw_y, ty = satz_baselines(0.0, font, title_font)
    h = ty + max(0, n_title - 1) * title_lh
    h += title_lh * (1.0 + FAN_TITLE_BODY_GAP)
    if n_body:
        h += max(0, n_body - 1) * lh + font * 0.55
    else:
        h += title_font * 0.55 - title_lh * (1.0 + FAN_TITLE_BODY_GAP)
    return h


def estimate_aspect_fit(fan_items, font_draw, lh_draw):
    """Wie stark die 84 Aspekt-Texte gekürzt werden müssten, um ohne Überlauf zu passen."""
    by_id = {}
    for p in fan_items:
        yid = p.get("yaml_id")
        if not yid:
            continue
        by_id.setdefault(yid, []).append(p)
    n = 0
    n_over = 0
    chars_now = 0
    chars_fit = 0
    lines_now = 0
    lines_fit = 0
    over_fracs = []
    for items in by_id.values():
        items = sorted(items, key=lambda p: p["y"])
        for i, p in enumerate(items):
            db = p.get("draw_block") or p["block"]
            drawn_h = fan_block_height(db, font_draw, lh_draw)
            if i + 1 < len(items):
                avail = items[i + 1]["y"] - p["y"]
            else:
                avail = p["h"]
            n += 1
            body = db.get("text") or ""
            n_title = len(db["title"])
            n_body = len(db["body"])
            n_lines = n_title + n_body
            if db.get("keyword"):
                title_font, title_lh = schlagsatz_fonts(font_draw, lh_draw)
                _kw, ty = satz_baselines(0.0, font_draw, title_font)
            else:
                title_font, title_lh = font_draw, lh_draw
                ty = font_draw * 0.45
            body_y = ty + n_title * title_lh + FAN_TITLE_BODY_GAP * title_lh
            body_fit_lines = (
                0 if n_body == 0 else
                max(0, int((avail - body_y - font_draw * 0.55) / lh_draw) + 1))
            fit_lines = n_title + body_fit_lines
            frac = 1.0 if n_body == 0 else min(1.0, body_fit_lines / n_body)
            chars_now += len(body)
            chars_fit += int(len(body) * frac)
            lines_now += n_lines
            lines_fit += min(n_lines, fit_lines)
            if drawn_h > avail + 1:
                n_over += 1
                over_fracs.append(1.0 - frac)
    cut_pct = (1.0 - chars_fit / chars_now) * 100 if chars_now else 0.0
    return {
        "n": n,
        "n_over": n_over,
        "cut_pct": cut_pct,
        "chars_now": chars_now,
        "chars_fit": chars_fit,
        "lines_now": lines_now,
        "lines_fit": lines_fit,
        "median_cut": (
            100 * sorted(over_fracs)[len(over_fracs) // 2] if over_fracs else 0.0),
    }


def _png_rgba(data):
    """Nicht verschachteltes 8-bit-RGBA aus einem PNG."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise SystemExit("rsvg-convert lieferte kein PNG")
    pos = 8
    w = h = None
    idat = b""
    while pos < len(data):
        n = struct.unpack(">I", data[pos:pos + 4])[0]
        kind = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + n]
        if kind == b"IHDR":
            w, h = struct.unpack(">II", chunk[:8])
            if chunk[8] != 8 or chunk[9] != 6:
                raise SystemExit("Unerwartetes PNG-Format bei der Textmessung")
        elif kind == b"IDAT":
            idat += chunk
        elif kind == b"IEND":
            break
        pos += 12 + n
    raw = zlib.decompress(idat)
    bpp = 4
    stride = w * bpp
    rows = []
    i = 0
    prev = bytearray(stride)

    def paeth(a, b, c):
        p = a + b - c
        pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
        if pa <= pb and pa <= pc:
            return a
        return b if pb <= pc else c

    for _y in range(h):
        filt = raw[i]
        i += 1
        row = bytearray(raw[i:i + stride])
        i += stride
        if filt == 1:
            for x in range(stride):
                left = row[x - bpp] if x >= bpp else 0
                row[x] = (row[x] + left) & 255
        elif filt == 2:
            for x in range(stride):
                row[x] = (row[x] + prev[x]) & 255
        elif filt == 3:
            for x in range(stride):
                left = row[x - bpp] if x >= bpp else 0
                row[x] = (row[x] + ((left + prev[x]) // 2)) & 255
        elif filt == 4:
            for x in range(stride):
                a = row[x - bpp] if x >= bpp else 0
                b = prev[x]
                c = prev[x - bpp] if x >= bpp else 0
                row[x] = (row[x] + paeth(a, b, c)) & 255
        elif filt != 0:
            raise SystemExit(f"PNG-Filter {filt} nicht unterstützt")
        prev = row
        rows.append(row)
    return w, rows


def _ink_rights(lines, size):
    """Rechter Tintenrand jeder Zeile, gemessen mit derselben Schrift wie das Plakat."""
    row_h = int(size * 2) + 8
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="4000" height="{row_h * len(lines)}">',
    ]
    for i, line in enumerate(lines):
        y = i * row_h + size + 2
        parts.append(
            f'<text x="0" y="{y:.2f}" font-family="{FONT}" font-size="{size:.2f}" '
            f'fill="black">{xml.escape(line)}</text>')
    parts.append("</svg>")
    png = subprocess.check_output(
        ["rsvg-convert"], input="".join(parts).encode("utf-8"))
    width, rows = _png_rgba(png)
    rights = []
    for i in range(len(lines)):
        band = rows[i * row_h:(i + 1) * row_h]
        right = 0
        for row in band:
            for x in range(width - 1, -1, -1):
                if row[x * 4 + 3] > 16:
                    if x + 1 > right:
                        right = x + 1
                    break
        rights.append(float(right))
    return rights


def fan_heading_x(placed, align, font, ink=False):
    """Anker der Überschrift am ersten Aspekt.

    left: linker Rand des Kurztexts.
    center: Mitte des Textrahmens.
    right: rechter Rand der längsten Fließtextzeile.
    ink misst diesen Rand an der gesetzten Schrift, sonst an der Schätzbreite.
    """
    first = placed[0]
    if align == "left":
        return first["x"]
    if align == "center":
        return first["x"] + first["w"] / 2.0
    block = first.get("draw_block") or first["block"]
    lines = [ln for ln in (block.get("body") or []) if ln.strip()]
    if not lines:
        return first["x"] + first["w"]
    if ink:
        return first["x"] + max(_ink_rights(lines, font))
    return first["x"] + max(text_w(ln, font) for ln in lines)


def fan_y_from_heading(target_heading_y, blocks, font, lh, leit_font,
                       arc_height, v_align="center"):
    """y_top so setzen, dass die Feld-Überschrift bei target_heading_y beginnt."""
    head_lh = leit_font * 1.12
    head_block_h = leit_font + head_lh
    n = len(blocks)
    heights = [fan_block_height(b, font, lh) for b in blocks]
    stack_h = sum(heights) + max(0, n - 1) * FAN_ASPECT_GAP * lh
    y_cursor = (target_heading_y + lh * FAN_FIELD_HEADING_GAP
                + head_block_h - leit_font * 0.45)
    if v_align == "top":
        return y_cursor
    return y_cursor - max(0.0, (arc_height - stack_h) / 2.0)


def fan_y_top(cfg, fan_centers, fan_bottom, ray_center, head_block_h, lh):
    """Vertikaler Start des Fächer-Stapels."""
    mode = cfg.get("y_mode", "center")
    if mode == "page_top":
        y_top = PAGE_MARGIN
    elif mode == "center":
        y_top = ray_center - FAN_ARC_HEIGHT / 2
    elif mode == "top_at_sibling_center":
        ref = cfg.get("relative_to", "dm-04k")
        if ref not in fan_centers:
            raise SystemExit(f"{ref} muss vor dem relativen Fächer platziert sein")
        y_top = fan_centers[ref]
    elif mode == "below":
        ref = cfg.get("below", "dm-04k")
        if ref not in fan_bottom:
            raise SystemExit(f"{ref} muss vor dem unteren Fächer platziert sein")
        y_top = fan_bottom[ref] + lh * FAN_ASPECT_GAP
    else:
        raise SystemExit(f"Unbekannter y_mode: {mode}")
    if cfg.get("heading_room"):
        y_top += head_block_h + lh * FAN_FIELD_HEADING_GAP
    return y_top + cfg.get("y_shift", 0.0)


def _ray_center_y(radial, arc_idx, panel_dy):
    ys = [py + panel_dy for idx, (px, py), *_ in radial if idx == arc_idx]
    if not ys:
        raise SystemExit(f"Keine Strahlen fuer Bogen {arc_idx}")
    return (min(ys) + max(ys)) / 2.0


def place_fan(blocks, *, open_side, y_top, gutter_edge, col_w,
              arc_height, arc_bulge, x_shift, font, lh, meta,
              v_align="center", side="left"):
    """Sieben Aspekte entlang eines Halbkreis-Fächers platzieren.

    side=left:  gutter_edge = rechter Rand des linken Gutters
    side=right: gutter_edge = linker Rand des rechten Gutters (spiegelbildlich)
    open_side: Öffnungsrichtung des Bogens (visuell)
    x_shift > 0: zum Diagramm hin
    """
    n = len(blocks)
    heights = [fan_block_height(b, font, lh) for b in blocks]
    stack_h = sum(heights) + max(0, n - 1) * FAN_ASPECT_GAP * lh
    if v_align == "top":
        y_cursor = y_top
    else:
        y_cursor = y_top + max(0.0, (arc_height - stack_h) / 2.0)
    items = []
    for i in range(n):
        t = math.pi * i / (n - 1) if n > 1 else math.pi / 2
        if side == "left":
            if open_side == "left":
                bx = (gutter_edge - col_w
                      - arc_bulge * (1.0 - math.sin(t)) + x_shift)
            else:
                right_edge = (gutter_edge - col_w - arc_bulge
                              - FAN_PAIR_GAP + x_shift)
                bx = right_edge - col_w - arc_bulge * math.sin(t)
        else:
            # Spiegelung der linken Formeln um die Seitenmitte
            if open_side == "right":
                bx = (gutter_edge
                      + arc_bulge * (1.0 - math.sin(t)) - x_shift)
            else:
                bx = (gutter_edge + col_w + arc_bulge + FAN_PAIR_GAP
                      - x_shift + arc_bulge * math.sin(t))
        bh = heights[i]
        items.append({
            "x": bx, "y": y_cursor, "w": col_w, "h": bh,
            "block": blocks[i],
            **meta,
        })
        y_cursor += bh + FAN_ASPECT_GAP * lh
    center_y = y_top + arc_height / 2.0
    return items, center_y


def clamp_fan_margin(placed, *, x_min=PAGE_MARGIN, x_max=None):
    """Fächer-Aspekte in die Seite clampen (linker/rechter Rand).

    Vertikal nicht nach oben ziehen: das würde in den vorigen Aspekt laufen.
    """
    if not placed:
        return
    min_x = min(p["x"] for p in placed)
    if min_x < x_min:
        dx = x_min - min_x
        for p in placed:
            p["x"] += dx
    if x_max is not None:
        max_r = max(p["x"] + p["w"] for p in placed)
        if max_r > x_max:
            dx = max_r - x_max
            for p in placed:
                p["x"] -= dx


def cascade_fan_down(placed, font, lh):
    """Abstand innerhalb einer 7er-Gruppe; andere Fächer bleiben unberührt."""
    if len(placed) < 2:
        return
    gap = lh * FAN_ASPECT_GAP + font * KEYWORD_ABOVE
    for i in range(1, len(placed)):
        prev = placed[i - 1]
        min_y = prev["y"] + prev["h"] + gap
        dy = min_y - placed[i]["y"]
        if dy > 0.5:
            for p in placed[i:]:
                p["y"] += dy


def _box_overlap(a, b, gap_y):
    ox = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
    if ox < 28.0:
        return 0.0
    narrower = min(a["x1"] - a["x0"], b["x1"] - b["x0"])
    if narrower > 0 and ox < 0.18 * narrower:
        return 0.0
    return min(a["y1"], b["y1"] + gap_y) - max(a["y0"], b["y0"] - gap_y)


def aspect_box(p, font, lh):
    """Sichtbare Fläche eines Aspekts, inklusive grauem Schlagwort."""
    block = p.get("draw_block") or p["block"]
    if block.get("keyword"):
        title_font, _lh = schlagsatz_fonts(font, lh)
        kw_y, _ty = satz_baselines(p["y"], font, title_font)
        y0 = kw_y - font * 0.55
    else:
        title_font = font
        y0 = p["y"]
    widths = [text_w(line, title_font, bold=True) for line in block.get("title") or []]
    widths += [text_w(line, font) for line in block.get("body") or []]
    if block.get("keyword"):
        widths.append(text_w(block["keyword"], font, bold=True))
    tw = max(widths) if widths else p["w"]
    return {
        "id": p.get("yaml_id"),
        "x0": p["x"],
        "x1": p["x"] + tw,
        "y0": y0,
        "y1": p["y"] + p["h"],
    }


def heading_box(fh):
    hf = fh["font"]
    lines = fh["lines"]
    widths = [text_w(line, hf, bold=True) for line in lines] or [0.0]
    w_max = max(widths)
    align = fh.get("align", "center")
    cx = fh["x"]
    if align == "left":
        x0, x1 = cx, cx + w_max
    elif align == "right":
        x0, x1 = cx - w_max, cx
    else:
        x0, x1 = cx - w_max / 2.0, cx + w_max / 2.0
    line_h = hf * 1.12
    y0 = fh["y"] - hf * 0.55
    y1 = fh["y"] + max(0, len(lines) - 1) * line_h + hf * 0.55
    return {"id": fh["id"], "x0": x0, "x1": x1, "y0": y0, "y1": y1}


def separate_stacked_fields(fan_items, fan_headings, font, lh, shift_y):
    """Untere Felder nach unten schieben, bis sich Texte nicht mehr schneiden.

    Oben/unten gilt für das ganze Feld (oberster Kasten), nicht für jeden
    Kasten einzeln. Sonst schieben sich zwei überlappende Fächer gegenseitig
    nach unten und bleiben auf derselben Höhe.
    """
    gap_y = lh * 0.35
    # Fächer, die danach fest auf eine Überschriftenhöhe gesetzt werden,
    # dürfen hier niemanden nach unten schieben.
    pinned = {
        fid for fid, cfg in FAN_GROUPS.items()
        if cfg.get("align_heading_y_to")
    }
    for _ in range(60):
        boxes = [aspect_box(p, font, lh) for p in fan_items]
        boxes.extend(heading_box(fh) for fh in fan_headings)
        by_id = {}
        for box in boxes:
            if box["id"]:
                by_id.setdefault(box["id"], []).append(box)
        top = {fid: min(b["y0"] for b in bs) for fid, bs in by_id.items()}
        needed = {}
        cause = {}
        ids = list(by_id)
        for i, id_a in enumerate(ids):
            for id_b in ids[i + 1:]:
                if id_a in pinned or id_b in pinned:
                    continue
                if top[id_a] <= top[id_b]:
                    upper_id, lower_id = id_a, id_b
                else:
                    upper_id, lower_id = id_b, id_a
                worst = 0.0
                for upper in by_id[upper_id]:
                    for lower in by_id[lower_id]:
                        if _box_overlap(upper, lower, gap_y) <= 0.5:
                            continue
                        dy = upper["y1"] + gap_y - lower["y0"]
                        if dy > worst:
                            worst = dy
                if worst <= 0.5:
                    continue
                prev = needed.get(lower_id, 0.0)
                if worst > prev:
                    needed[lower_id] = worst
                    cause[lower_id] = upper_id
        if not needed:
            return
        # Das oberste betroffene Feld zuerst, damit eine Kette nach unten durchreicht.
        yaml_id = min(needed, key=lambda i: top[i])
        dy = needed[yaml_id]
        shift_y(yaml_id, dy)
        print(f"  {yaml_id}: {dy:.0f} nach unten, frei von {cause[yaml_id]}")
    else:
        print("  Überlappung bleibt nach 60 Schritten: "
              + ", ".join(f"{k} ({v:.0f})" for k, v in sorted(needed.items())))


def lift_fan_onto_page(placed, y_max, others, font, lh, extra_top=0.0):
    """Ganzen Fächer nach oben, nur in freien Raum, wenn er unter den Seitenrand läuft."""
    if not placed:
        return 0.0
    overflow = max(p["y"] + p["h"] for p in placed) - y_max
    if overflow <= 1:
        return 0.0
    gap = FAN_ASPECT_GAP * lh
    max_up = overflow
    first = True
    for p in placed:
        top = p["y"] - (extra_top if first else font * 1.05)
        item_gap = 0.0 if first else gap
        first = False
        for o in others:
            overlap = (
                min(p["x"] + p["w"], o["x"] + o["w"])
                - max(p["x"], o["x"]))
            if overlap < 0.45 * min(p["w"], o["w"]):
                continue
            room = top - (o["y"] + o["h"]) - item_gap
            max_up = min(max_up, max(0.0, room))
    min_y = min(p["y"] for p in placed)
    max_up = min(max_up, max(0.0, min_y - extra_top - PAGE_MARGIN))
    if max_up > 1:
        for p in placed:
            p["y"] -= max_up
    return max_up


def place_staggered(groups, x0, y0, y_limit, col_w, font, lh,
                    side="left", start="inner"):
    """Zwei Spalten, vertikal halb versetzt.

    start=inner: 1. innen, 2. aussen, 3. innen (Krankheit).
    start=outer: 1. aussen, 2. innen, 3. aussen (Gesundheit).
    side=left: innen = rechte Spalte; side=right: innen = linke Spalte.
    """
    inner_w = col_w - 2 * CARD_PAD
    # physisch: 0 = linke Spalte des Paares, 1 = rechte
    col_x = [x0, x0 + col_w + COL_GAP]
    if side == "left":
        inner_col, outer_col = 1, 0
    else:
        inner_col, outer_col = 0, 1
    if start == "outer":
        col_order = [outer_col, inner_col, outer_col]
    else:
        col_order = [inner_col, outer_col, inner_col]

    col_y = [None, None]
    placed, overflow = [], []
    first_h = None
    for i, g in enumerate(groups):
        blocks = wrap_aspects(g["aspects"], font, inner_w)
        h = group_height(blocks, font, lh)
        col = col_order[i % len(col_order)]
        if col_y[col] is None:
            # 2./4. … Gruppe: halb versetzt
            staggered = (i % 2 == 1)
            col_y[col] = y0 + ((first_h or h) / 2.0 if staggered else 0.0)
        y = col_y[col]
        item = {
            **g,
            "blocks": blocks,
            "x": col_x[col],
            "y": y,
            "w": col_w,
            "h": h,
            "col": col,
        }
        if y + h > y_limit + 1:
            overflow.append(g)
            continue
        placed.append(item)
        # Nach der 1. Gruppe: groesserer Abstand zur 3. (gleiche Spalte, andere Richtung)
        gap = GROUP_GAP + (STACK_EXTRA if i == 0 else 0.0)
        col_y[col] = y + h + gap
        if i == 0 and first_h is None:
            first_h = h
            second_col = col_order[1]
            if col_y[second_col] is None:
                col_y[second_col] = y0 + first_h / 2.0
    return placed, overflow


def _shift_panel(inner, gid, dy, watermark=None, dx=0.0):
    """Panel-Gruppe (und optional Wasserzeichen) verschieben."""
    if abs(dx) < 0.01 and abs(dy) < 0.01:
        return inner
    inner = re.sub(
        rf'<g id="{gid}">',
        f'<g id="{gid}" transform="translate({dx:.2f},{dy:.2f})">',
        inner,
        count=1,
    )
    if watermark and abs(dy) >= 0.01:
        def _bump_y(m):
            return f'{m.group(1)}{float(m.group(2)) + dy:.2f}{m.group(3)}'

        inner = re.sub(
            rf'(<text\b[^>]*\by=")(\d+(?:\.\d+)?)("[^>]*>{re.escape(watermark)}</text>)',
            _bump_y,
            inner,
            count=1,
        )
    return inner


def _nudge_panel_inner_labels(inner, gid, dx_by_word):
    """Leitprinzipien im Panel horizontal verschieben (translate-x).

    dx_by_word: Wort → Δx (positiv = rechts). Zahl = gleicher Versatz für alle.
    """
    if isinstance(dx_by_word, (int, float)):
        if abs(dx_by_word) < 0.01:
            return inner
        dx_by_word = {None: float(dx_by_word)}
    else:
        dx_by_word = {k: float(v) for k, v in (dx_by_word or {}).items()
                      if abs(float(v)) >= 0.01}
        if not dx_by_word:
            return inner
    m = re.search(rf'<g id="{re.escape(gid)}"[^>]*>', inner)
    if not m:
        return inner
    start = m.start()
    rest = inner[m.end():]
    end_rel = re.search(r'\n  <g id="|\n</svg>|\Z', rest)
    end = m.end() + (end_rel.start() if end_rel else len(rest))
    chunk = inner[start:end]
    words = [w for w in dx_by_word if w is not None]
    if None in dx_by_word and not words:
        words = list(A2.INNER_GESUND)
        dx_by_word = {w: dx_by_word[None] for w in words}
    word_alt = "|".join(re.escape(w) for w in words)

    def _bump_tx(mm):
        word = mm.group(4)
        dx = dx_by_word.get(word, dx_by_word.get(None, 0.0))
        return (f'{mm.group(1)}{float(mm.group(2)) + dx:.2f}'
                f'{mm.group(3)}{word}{mm.group(5)}')

    # Nur Leitprinzipien (alphabetic), nicht die Strahlen-Labels.
    chunk2, n = re.subn(
        rf'(dominant-baseline="alphabetic"[^>]*transform="translate\()'
        rf'(-?\d+(?:\.\d+)?)'
        rf'(,\s*-?\d+(?:\.\d+)?\)\s*rotate\(-?\d+(?:\.\d+)?\)">)'
        rf'({word_alt})(</text>)',
        _bump_tx,
        chunk,
    )
    if n:
        parts = ", ".join(
            f"{w} {dx:+.0f}" for w, dx in dx_by_word.items() if w is not None)
        print(f"  {gid}: Leitprinzipien {parts} ({n}×)")
    return inner[:start] + chunk2 + inner[end:]


def load_reference_citations():
    """chunk_id → {zitierform, return_url} (offline-Cache aus Corpus-DB)."""
    path = os.path.join(SG_ASSETS, "web", "reference-citations.json")
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, dict) else {}


def load_yaml_aspect_references(path=None):
    """Pro Feld: Liste der Reference-Listen in Aspekt-Reihenfolge."""
    with open(path or YAML_PATH, encoding="utf-8") as f:
        src = f.read()
    out = {}
    for m in re.finditer(r"- id: (dm-\d+[gk])\n(.*?)(?=\n  - id: |\Z)", src, re.S):
        fid, block = m.group(1), m.group(2)
        per_aspect = []
        for am in re.finditer(
            r"- schlagwort: ([^\n]+)\n(.*?)(?=\n      - schlagwort:|\n  - id:|\Z)",
            block, re.S,
        ):
            chunk = am.group(2)
            refs = []
            rm = re.search(
                r"\n        references:\n(.*?)(?=\n        chunk_id:|\n      - schlagwort:|\Z)",
                chunk, re.S,
            )
            if rm:
                for ref_m in re.finditer(
                    r"- id: ([^\n]+)\n"
                    r"            chunk_id: ([^\n]+)\n"
                    r"            chunk_type: ([^\n]+)\n"
                    r"            source_id: ([^\n]+)\n"
                    r"(?:            relation: ([^\n]+)\n)?"
                    r"(?:            relevance: ([^\n]+)\n)?",
                    rm.group(1),
                ):
                    refs.append({
                        "id": ref_m.group(1).strip(),
                        "chunk_id": ref_m.group(2).strip(),
                        "chunk_type": ref_m.group(3).strip(),
                        "source_id": ref_m.group(4).strip(),
                        "relation": (ref_m.group(5) or "").strip(),
                    })
            per_aspect.append(refs)
        out[fid] = per_aspect
    return out


def resolve_web_references(raw_refs, citations, source_titles):
    """MCP-Quellenliste: zitierform + return_url, dedupliziert."""
    seen = set()
    out = []
    for ref in raw_refs or []:
        cid = (ref.get("chunk_id") or "").strip()
        if not cid or cid in seen:
            continue
        hit = citations.get(cid) or {}
        zitier = (hit.get("zitierform") or "").strip()
        url = (hit.get("return_url") or "").strip()
        if not zitier:
            title = source_titles.get(ref.get("source_id") or "", "").strip()
            zitier = title or cid
        seen.add(cid)
        entry = {"zitierform": zitier}
        if url:
            entry["return_url"] = url
        out.append(entry)
    return out


def source_title_index():
    """book-id → Titel aus book-manifest.yaml."""
    books_root = os.path.normpath(
        os.path.join(_ASSISTANT, "..", "..", "books"))
    titles = {}
    if not os.path.isdir(books_root):
        return titles
    for root, _dirs, files in os.walk(books_root):
        if "book-manifest.yaml" not in files:
            continue
        mf = os.path.join(root, "book-manifest.yaml")
        try:
            text = open(mf, encoding="utf-8").read()
        except OSError:
            continue
        bid_m = re.search(r"^book-id:\s*(\S+)", text, re.M)
        title_m = re.search(r"^title:\s*(.+)$", text, re.M)
        if bid_m and title_m:
            titles[bid_m.group(1).strip()] = title_m.group(1).strip()
    return titles


def build_web_manifest(lang, web_h, fan_items, fan_headings, de_fields,
                       fields, hintergrund):
    used = {}
    fans = []
    by_fan = {}
    citations = load_reference_citations()
    yaml_refs = load_yaml_aspect_references()
    source_titles = source_title_index()
    for p in fan_items:
        by_fan.setdefault(p["yaml_id"], []).append(p)
    head_by_id = {h["id"]: h for h in fan_headings}
    for yaml_id in FAN_ORDER:
        group = by_fan.get(yaml_id)
        if not group:
            continue
        health, feld, direction = parse_yaml_id(yaml_id)
        de_aspects = de_fields[yaml_id]["aspects"]
        loc_aspects = fields[yaml_id]["aspects"]
        fh = head_by_id.get(yaml_id)
        xs0 = min(p["x"] for p in group)
        xs1 = max(p["x"] + p["w"] for p in group)
        ys0 = min(p["y"] for p in group)
        ys1 = max(p["y"] + p["h"] for p in group)
        cy = (ys0 + ys1) / 2.0
        if fh:
            ys0 = min(ys0, fh["y"] - fh["font"] * 0.3)
        side = group[0]["side"]
        ax, ay = group[0].get("anchor") or ((xs1 if side == "left" else xs0), cy)
        if side == "left":
            sx = min(A0_W - 2, ax + 90)
        else:
            sx = max(2, ax - 90)
        sampled = A2.sample_bg_darker(
            hintergrund, A0_W, A0_H, sx, ay, darken=0.0)
        overlay = lighten_hex(sampled, mix=0.74)
        aspects = []
        for p in sorted(group, key=lambda it: it["aspect_index"]):
            idx = p["aspect_index"]
            de_kw = de_aspects[idx]["schlagwort"]
            slug = slugify(de_kw)
            n = used.get(slug, 0)
            used[slug] = n + 1
            if n:
                slug = f"{slug}-{n + 1}"
            loc = loc_aspects[idx]
            hash_path = f"{health}/{direction}/{slug}"
            raw_refs = []
            field_refs = yaml_refs.get(yaml_id) or []
            if 0 <= idx < len(field_refs):
                raw_refs = field_refs[idx]
            aspects.append({
                "index": idx,
                "domId": f"aspect-{yaml_id}-{idx}",
                "slug": slug,
                "hash": hash_path,
                "schlagwort": loc["schlagwort"],
                "schlagsatz": loc["schlagsatz"],
                "text": loc["text"],
                "references": resolve_web_references(
                    raw_refs, citations, source_titles),
                "bbox": {
                    "x": round(p["x"], 2),
                    "y": round(p["y"], 2),
                    "w": round(p["w"], 2),
                    "h": round(p["h"], 2),
                },
            })
        fans.append({
            "id": yaml_id,
            "health": health,
            "feld": feld,
            "direction": direction,
            "label": fields[yaml_id]["titel"],
            "color": sampled,
            "overlay": overlay,
            "bbox": {
                "x": round(xs0, 2),
                "y": round(ys0, 2),
                "w": round(xs1 - xs0, 2),
                "h": round(ys1 - ys0, 2),
            },
            "aspects": aspects,
        })
    return {
        "lang": lang,
        "viewBox": [0, 0, round(A0_W, 2), round(web_h, 2)],
        "width": A0_W,
        "height": web_h,
        "fans": fans,
    }


POSTER_PAGE_TITLE = {
    "de": "Soziale Gesundheit",
    "en": "Health and Sickness of Social Life",
    "es": "Salud y enfermedad de la convivencia social",
}


def publish_standalone_poster(lang, standalone_svg_path):
    """Nicht interaktive A0-Tafel unter docs/soziale-gesundheit/<lang>/."""
    if not os.path.isfile(standalone_svg_path):
        return
    lang_dir = os.path.join(PAGES_DIR, lang)
    os.makedirs(lang_dir, exist_ok=True)
    poster_dst = os.path.join(lang_dir, "poster.svg")
    shutil.copy2(standalone_svg_path, poster_dst)
    title = POSTER_PAGE_TITLE.get(lang, POSTER_PAGE_TITLE["de"])
    index_path = os.path.join(lang_dir, "index.html")
    with open(index_path, "w", encoding="utf-8") as f:
        f.write(
            "<!DOCTYPE html>\n"
            f'<html lang="{lang}">\n'
            "<head>\n"
            '  <meta charset="utf-8">\n'
            '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"  <title>{xml.escape(title)}</title>\n"
            "  <style>\n"
            "    html, body { margin: 0; background: #f4f1ea; }\n"
            "    img { display: block; width: 100%; height: auto; }\n"
            "  </style>\n"
            "</head>\n"
            "<body>\n"
            f'  <img src="poster.svg" alt="{xml.escape(title)}">\n'
            "</body>\n"
            "</html>\n"
        )
    print(f"wrote {poster_dst}")
    print(f"wrote {index_path}")


def publish_pages_bundle(web_dir, lang):
    """GitHub Pages: docs/soziale-gesundheit/."""
    os.makedirs(PAGES_DIR, exist_ok=True)
    docs_root = os.path.dirname(PAGES_DIR)
    open(os.path.join(docs_root, ".nojekyll"), "a").close()
    font_src = os.path.join(_DIR, "assets", "fonts", "SpecialElite-Regular.ttf")
    font_dst_dir = os.path.join(PAGES_DIR, "fonts")
    os.makedirs(font_dst_dir, exist_ok=True)
    if os.path.isfile(font_src):
        shutil.copy2(font_src, os.path.join(font_dst_dir, "SpecialElite-Regular.ttf"))
        web_fonts = os.path.join(web_dir, "fonts")
        os.makedirs(web_fonts, exist_ok=True)
        shutil.copy2(font_src, os.path.join(web_fonts, "SpecialElite-Regular.ttf"))
    names = [
        "page.js", "page.css", QR_HREF,
        HINTERGRUND, A2.TRI_KRANK_NAME, A2.TRI_GESUND_NAME,
    ]
    if lang == "de":
        names.append("index.html")
    else:
        names.append(f"index-{lang}.html")
    for name in names:
        src = os.path.join(web_dir, name)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(PAGES_DIR, name))
    if lang == "de":
        landing = os.path.join(docs_root, "index.html")
        with open(landing, "w", encoding="utf-8") as f:
            f.write(
                '<!DOCTYPE html><meta charset="utf-8">'
                '<meta http-equiv="refresh" content="0; url=soziale-gesundheit/">'
                '<link rel="canonical" href="soziale-gesundheit/">'
                '<title>Soziale Gesundheit</title>\n'
            )


def write_web_page(lang, web_svg, manifest):
    web_dir = os.path.join(SG_ASSETS, "web")
    os.makedirs(web_dir, exist_ok=True)
    write_qr_svg(QR_SRC, QR_URL)
    shutil.copy2(QR_SRC, os.path.join(web_dir, QR_HREF))
    poster_path = os.path.join(web_dir, f"poster-{lang}.svg")
    man_path = os.path.join(web_dir, f"manifest-{lang}.json")
    with open(poster_path, "w", encoding="utf-8") as f:
        f.write(web_svg)
    with open(man_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")
    title = {
        "de": "Soziale Gesundheit",
        "en": "Health and Sickness of Social Life",
        "es": "Salud y enfermedad de la convivencia social",
    }.get(lang, "Soziale Gesundheit")
    overview = {
        "de": "Übersicht",
        "en": "Overview",
        "es": "Vista general",
    }.get(lang, "Übersicht")
    close_label = {"de": "Schließen", "en": "Close", "es": "Cerrar"}.get(
        lang, "Schließen")
    sources_label = {
        "de": "Quellen",
        "en": "Sources",
        "es": "Fuentes",
    }.get(lang, "Quellen")
    man_json = json.dumps(manifest, ensure_ascii=False).replace("<", "\\u003c")
    html = f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{xml.escape(title)}</title>
  <link rel="stylesheet" href="page.css">
</head>
<body>
  <button id="back" type="button" hidden>{xml.escape(overview)}</button>
  <div id="stage">
{web_svg.rstrip()}
  </div>
  <div id="overlay" hidden>
    <div class="panel">
      <button class="close" type="button" aria-label="{xml.escape(close_label)}">×</button>
      <h1></h1>
      <h2></h2>
      <div class="body"></div>
      <section class="refs" hidden>
        <h3>{xml.escape(sources_label)}</h3>
        <ol></ol>
      </section>
    </div>
  </div>
  <script type="application/json" id="manifest">{man_json}</script>
  <script src="page.js"></script>
</body>
</html>
"""
    index_name = "index.html" if lang == "de" else f"index-{lang}.html"
    index_path = os.path.join(web_dir, index_name)
    with open(index_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"wrote {poster_path}")
    print(f"wrote {man_path}")
    print(f"wrote {index_path}  {sum(len(f['aspects']) for f in manifest['fans'])} Aspekte")
    publish_pages_bundle(web_dir, lang)
    print(f"wrote {PAGES_DIR}")


def main(lang="de", skip_raster=False):
    # Apply per-language layout overrides to FAN_GROUPS
    overrides = load_layout_overrides(lang)
    heading_align = overrides.get("HEADING_ALIGN", "center")
    if heading_align not in ("left", "center", "right"):
        raise SystemExit(
            f"HEADING_ALIGN {heading_align!r} — erwartet left, center oder right")
    print(f"Ueberschriften  {heading_align}")
    fan_overrides = overrides.get("FAN_GROUPS_OVERRIDES", {})
    for dm_id, patches in fan_overrides.items():
        if dm_id in FAN_GROUPS:
            FAN_GROUPS[dm_id].update(patches)
    cover_dx_w = float(overrides.get("COVER_DX_W", 0.0) or 0.0)

    a2 = A2.build_a2(write_files=False, draw_seven_liners=False, image_res="web")
    inner = a2["inner"]
    seven = a2["seven_blocks"]
    a2_w, a2_h = a2["page_w"], a2["page_h"]
    shift_x = (A0_W - a2_w) / 2.0
    leit_font = a2.get("kra_leit_font", a2["block_font"] * 2.0)
    heading_font = a2.get(
        "heading_font", leit_font * getattr(A2, "HEADING_TO_LEIT_SCALE", 1.15))
    heading_text_h = heading_font * 1.12  # eine Überschrift-Zeilenhöhe

    kra_dy = KRA_NUDGE_Y + heading_text_h
    # Gesundheit so, dass Freiraum unter beiden Tafeln (7er-Bloecke) gleich ist
    kra_bot = max(b["y1"] for b in a2["kra_blocks"]) + kra_dy
    ges_top_a2 = min(b["y0"] for b in a2["ges_blocks"])
    ges_bot_a2 = max(b["y1"] for b in a2["ges_blocks"])
    # free_kra = ges_top - kra_bot; free_ges = page_bottom - ges_bot; equalize
    ges_dy = (A0_H - PAGE_MARGIN - ges_bot_a2 - ges_top_a2 + kra_bot) / 2.0

    wm_krank = t("Krankheit", context="watermark.krank")
    wm_gesund = t("Gesundheit", context="watermark.gesund")
    ges_panel_dx = float(overrides.get("GESUND_PANEL_DX", 0.0) or 0.0)
    inner_labels_dx = overrides.get("INNER_GESUND_DX", 0.0)
    if isinstance(inner_labels_dx, dict):
        # Deutsche Msgid-Keys auf übersetzte Anzeigewörter mappen.
        de_words = list(A2.INNER_GESUND)
        mapped = {}
        for key, dx in inner_labels_dx.items():
            if key in de_words:
                word = t(key, context=f"inner.gesund.{de_words.index(key)}")
            else:
                word = key
            mapped[word] = dx
        inner_labels_dx = mapped
    inner = _shift_panel(inner, "krankheit", kra_dy, watermark=wm_krank)
    inner = _shift_panel(
        inner, "gesundheit", ges_dy, watermark=wm_gesund, dx=ges_panel_dx)
    if ges_panel_dx:
        print(f"  gesundheit: Panel {abs(ges_panel_dx):.0f} "
              f"{'rechts' if ges_panel_dx > 0 else 'links'}")
    inner = _nudge_panel_inner_labels(
        inner, "gesundheit", inner_labels_dx)

    # Hintergrundschriften: Farbe am finalen A0-Ort (BG − 10 %)
    hg = os.path.join(SG_ASSETS, "web", HINTERGRUND)
    krank_y_a0 = SHIFT_Y + a2.get("krank_wm_y", 0.0) + kra_dy
    ges_y_a0 = SHIFT_Y + a2.get("ges_wm_y", 0.0) + ges_dy
    wm_x_a0 = shift_x + a2_w / 2.0
    # Krankheit 20 % dunkler, dann 4 % heller → 16 % dunkler als BG
    krank_fill = A2.sample_bg_darker(
        hg, A0_W, A0_H, wm_x_a0, krank_y_a0, darken=0.16)
    ges_fill = A2.sample_bg_darker(hg, A0_W, A0_H, wm_x_a0, ges_y_a0)
    inner = A2.recolor_watermark(inner, wm_krank, krank_fill)
    inner = A2.recolor_watermark(inner, wm_gesund, ges_fill)
    print(f"Wasserzeichen  {wm_krank}@{krank_y_a0:.0f}→{krank_fill}  "
          f"{wm_gesund}@{ges_y_a0:.0f}→{ges_fill}")

    de_fields = load_yaml_fields()
    fields = translate_fields(de_fields)

    by_first = {(b["panel"], b["words"][0]): b for b in seven}

    font = a2["block_font"]
    lh = a2["block_lh"]
    # Sichtbare Strahlen-Schlagwortgröße = RAD_FONT × ARC_ZOOM
    # +1: alle 12 Halbkreis-Texte und ihre Feld-Überschriften
    FAN_FONT_BUMP = 2.0
    font_draw = a2.get("rad_font", font) * A2.ARC_ZOOM + FAN_FONT_BUMP
    lh_draw = font_draw * (lh / font) if font else lh
    heading_font = heading_font + FAN_FONT_BUMP
    gutter_w = shift_x - PAGE_MARGIN - 20
    col_w = (gutter_w - COL_GAP) / 2 * FAN_TEXT_WIDTH_SCALE
    left_x = PAGE_MARGIN
    right_x = shift_x + a2_w + 20

    kra_y0 = 70.0 + kra_dy
    ges_y0 = ges_top_a2 + ges_dy
    # Kra darf in die Mitte ragen: gestapelte Spalte ist innen, Gesundheit stapelt aussen
    y_limit = A0_H - PAGE_MARGIN
    y_limit_kra = y_limit

    prepared = []
    for yaml_id, side, panel, label in GROUPS:
        if yaml_id in HIDDEN_GROUPS:
            continue
        field = fields.get(yaml_id)
        if not field or len(field["aspects"]) != 7:
            raise SystemExit(
                f"{yaml_id}: {0 if not field else len(field['aspects'])} Aspekte")
        first = field["aspects"][0]["schlagwort"]
        blk = by_first.get((panel, first))
        if not blk:
            raise SystemExit(f"7er-Block nicht gefunden fuer {first} ({yaml_id})")
        bx = shift_x + blk["x"]
        by_mid = SHIFT_Y + (blk["y0"] + blk["y1"]) / 2
        by_mid += kra_dy if panel == "kra" else ges_dy
        prepared.append({
            "yaml_id": yaml_id,
            "label": label,
            "panel": panel,
            "side": side,
            "fill": CARD_FILL_K if panel == "kra" else CARD_FILL_G,
            "aspects": field["aspects"],
            "anchor": (bx, by_mid),
            "block": blk,
        })

    def gutter_x(side):
        return left_x if side == "left" else right_x

    # --- Fächer-Layout links + rechts (Krankheit/Gesundheit) ---
    fan_items = []
    fan_headings = []
    fan_by_id = {g["yaml_id"]: g for g in prepared if g["yaml_id"] in FAN_GROUPS}
    regular = [g for g in prepared if g["yaml_id"] not in FAN_GROUPS]
    gutter_right_left = shift_x - 40          # rechter Rand linker Gutter
    gutter_left_right = A0_W - gutter_right_left  # spiegelbildlich
    inner_w = col_w - 2 * CARD_PAD
    fan_centers = {}
    fan_bottom = {}
    fan_heading_top = {}
    tri_h = a2.get("tri_h", 0.0)

    for yaml_id in FAN_ORDER:
        fg = fan_by_id.get(yaml_id)
        if not fg:
            continue
        cfg = FAN_GROUPS[yaml_id]
        blocks = wrap_aspects(fg["aspects"], font, inner_w)
        head_max = text_w("Die Wirtschaft ermöglicht", heading_font)
        raw_head = cfg.get("heading_lines")
        if raw_head:
            head_lines = t_lines(
                "\n".join(raw_head), context=f"title_wrap.{yaml_id}")
        else:
            titel = t(fields[yaml_id]["titel"], context=f"{yaml_id}.titel")
            if "\n" in titel:
                head_lines = titel.split("\n")
            else:
                head_lines = wrap_text(titel, heading_font, head_max)
        head_lh = heading_font * 1.12
        head_block_h = heading_font + head_lh
        panel = cfg.get("panel", "kra")
        fan_side = cfg.get("side", "left")
        panel_dy = kra_dy if panel == "kra" else ges_dy
        radial = a2["kra_radial"] if panel == "kra" else a2["ges_radial"]
        y_mode = cfg.get("y_mode", "center")
        v_align = cfg.get("v_align", "center")
        if y_mode == "heading_gap":
            ref_bottom = cfg["ref_bottom"]
            ref_h, ref_b = cfg["heading_gap_ref"]
            if ref_h not in fan_heading_top or ref_b not in fan_bottom:
                raise SystemExit(
                    f"heading_gap fuer {yaml_id}: {ref_h}/{ref_b} fehlt")
            if ref_bottom not in fan_bottom:
                raise SystemExit(f"ref_bottom {ref_bottom} fehlt fuer {yaml_id}")
            gap = fan_heading_top[ref_h] - fan_bottom[ref_b]
            target_head_y = fan_bottom[ref_bottom] + gap
            y_top = fan_y_from_heading(
                target_head_y, blocks, font, lh, heading_font,
                FAN_ARC_HEIGHT, v_align=v_align)
        else:
            ray_center = _ray_center_y(radial, cfg["arc"], panel_dy)
            y_top = fan_y_top(cfg, fan_centers, fan_bottom, ray_center,
                              head_block_h, lh)
        y_top += cfg.get("y_shift_heading_lh", 0.0) * head_lh
        y_top += cfg.get("y_shift_block", 0) * fan_block_height(blocks[0], font, lh)
        y_top += cfg.get("y_shift_tri_frac", 0.0) * tri_h
        text_dx = cfg.get("x_shift_text_frac", 0.0) * col_w
        x_shift = cfg.get("x_shift", 0.0)
        meta = {"anchor": fg["anchor"], "side": fg["side"], "yaml_id": yaml_id}
        gutter_edge = (gutter_right_left if fan_side == "left"
                       else gutter_left_right)
        placed, center_y = place_fan(
            blocks,
            open_side=cfg["open"],
            y_top=y_top,
            gutter_edge=gutter_edge,
            col_w=col_w,
            arc_height=FAN_ARC_HEIGHT,
            arc_bulge=FAN_ARC_BULGE,
            x_shift=x_shift,
            font=font,
            lh=lh,
            meta=meta,
            v_align=v_align,
            side=fan_side,
        )
        if text_dx:
            for p in placed:
                p["x"] += text_dx
        draw_blocks = wrap_aspects(
            fg["aspects"], font_draw, inner_w, split_keyword=True)
        for i, (p, db) in enumerate(zip(placed, draw_blocks)):
            p["draw_block"] = db
            p["aspect_index"] = i
            p["h"] = fan_block_height(db, font_draw, lh_draw)
            p["h_nudge"] = legacy_block_height(db, font_draw, lh_draw, inner_w)
        if fan_side == "left":
            clamp_fan_margin(placed)
        else:
            clamp_fan_margin(
                placed, x_min=gutter_left_right - FAN_ARC_BULGE * 2,
                x_max=A0_W - PAGE_MARGIN)
        cascade_fan_down(placed, font_draw, lh_draw)
        extra_top = 0.0
        if cfg.get("heading_room"):
            extra_top = (lh * FAN_FIELD_HEADING_GAP + head_block_h
                         - heading_font * 0.45)
        lifted = lift_fan_onto_page(
            placed, y_limit, fan_items, font_draw, lh_draw, extra_top=extra_top)
        past_page = [p for p in placed if p["y"] + p["h"] > y_limit + 1]
        if past_page:
            print(f"  {yaml_id}: {len(past_page)} Aspekte unter dem Seitenrand "
                  f"(y={max(p['y']+p['h'] for p in placed):.0f} > {y_limit:.0f})")
        elif lifted > 1:
            print(f"  {yaml_id}: {lifted:.0f} nach oben, bleibt auf der Seite")
        fan_items.extend(placed)
        fan_centers[yaml_id] = center_y
        fan_bottom[yaml_id] = max(p["y"] + p["h"] for p in placed)

        min_y = min(p["y"] for p in placed)
        head_y = min_y - lh * FAN_FIELD_HEADING_GAP - head_block_h + heading_font * 0.45
        fan_heading_top[yaml_id] = head_y
        this_align = cfg.get("heading_align", heading_align)
        if this_align not in ("left", "center", "right"):
            raise SystemExit(
                f"{yaml_id}: heading_align {this_align!r} — erwartet left, center oder right")
        head_x = fan_heading_x(
            placed, this_align, font_draw, ink=bool(cfg.get("heading_ink")))
        fan_headings.append({
            "id": yaml_id,
            "x": head_x,
            "y": head_y,
            "lines": head_lines,
            "font": heading_font,
            "align": this_align,
        })
        align = cfg.get("align_heading_to")
        if align:
            target = None
            ref_items = [p for p in fan_items
                         if p.get("yaml_id") == align["yaml_id"]]
            ref_items.sort(key=lambda p: p["y"])
            ai = align.get("aspect_index")
            if ai is not None and ai < len(ref_items):
                target = ref_items[ai]
            else:
                # Fallback: schlagwort-Lookup (Abwaertskompatibilitaet)
                kw = align.get("schlagwort")
                for p in ref_items:
                    db = p.get("draw_block") or p["block"]
                    if db.get("keyword") == kw:
                        target = p
                        break
            if target is None:
                raise SystemExit(
                    f"{yaml_id}: align_heading_to {align} nicht gefunden")
            dy = (target["y"] - head_y
                  + align.get("y_shift_lh", 0.0) * head_lh)
            for p in placed:
                p["y"] += dy
            head_y += dy
            fan_headings[-1]["y"] = head_y
            fan_heading_top[yaml_id] = head_y
            fan_bottom[yaml_id] = max(p["y"] + p["h"] for p in placed)
            fan_centers[yaml_id] = center_y + dy
            align_label = ai if ai is not None else align.get("schlagwort")
            print(f"  {yaml_id}: Überschrift auf Aspekt {align_label} "
                  f"({dy:+.0f})")

    by_fan = {}
    for p in fan_items:
        by_fan.setdefault(p.get("yaml_id"), []).append(p)
    for yaml_id in FAN_ORDER:
        group = by_fan.get(yaml_id)
        if not group:
            continue
        cfg = FAN_GROUPS[yaml_id]
        extra_top = 0.0
        if cfg.get("heading_room"):
            extra_top = (lh * FAN_FIELD_HEADING_GAP + heading_font * 2.12
                         - heading_font * 0.45)
        others = [p for p in fan_items if p.get("yaml_id") != yaml_id]
        lift_fan_onto_page(
            group, y_limit, others, font_draw, lh_draw, extra_top=extra_top)
    g06 = by_fan.get("dm-06g") or []
    if g06:
        overflow = max(p["y"] + p["h"] for p in g06) - y_limit
        if overflow > 1:
            for fid in ("dm-04g", "dm-05g", "dm-06g"):
                for p in by_fan.get(fid, []):
                    p["y"] -= overflow
            print(f"  dm-04g/05g/06g: {overflow:.0f} nach oben, bleibt auf der Seite")
    for fh in fan_headings:
        group = by_fan.get(fh["id"], [])
        if not group:
            continue
        min_y = min(p["y"] for p in group)
        hf = fh["font"]
        hbh = hf + hf * 1.12
        fh["y"] = min_y - lh * FAN_FIELD_HEADING_GAP - hbh + hf * 0.45
        fan_bottom[fh["id"]] = max(p["y"] + p["h"] for p in group)
        past = [p for p in group if p["y"] + p["h"] > y_limit + 1]
        if past:
            print(f"  {fh['id']}: nach Abstand {len(past)} Aspekte unter dem Seitenrand "
                  f"(y={max(p['y']+p['h'] for p in group):.0f} > {y_limit:.0f})")

    for yaml_id, cfg in FAN_GROUPS.items():
        align = cfg.get("align_heading_to")
        if not align:
            continue
        fh = next((h for h in fan_headings if h["id"] == yaml_id), None)
        group = by_fan.get(yaml_id) or []
        target = None
        ref_items = sorted(
            [p for p in fan_items if p.get("yaml_id") == align["yaml_id"]],
            key=lambda p: p["y"])
        ai = align.get("aspect_index")
        if ai is not None and ai < len(ref_items):
            target = ref_items[ai]
        else:
            kw = align.get("schlagwort")
            for p in ref_items:
                db = p.get("draw_block") or p["block"]
                if db.get("keyword") == kw:
                    target = p
                    break
        if fh is None or target is None or not group:
            continue
        dy = (target["y"] - fh["y"]
              + align.get("y_shift_lh", 0.0) * heading_font * 1.12)
        if abs(dy) < 1:
            continue
        for p in group:
            p["y"] += dy
        fh["y"] += dy
        label = align.get('schlagwort') or f"aspect {align.get('aspect_index', '?')}"
        print(f"  {yaml_id}: Überschrift erneut auf {label} ({dy:+.0f})")

    for yaml_id, cfg in FAN_GROUPS.items():
        if not cfg.get("shift_down_to_page"):
            continue
        group = by_fan.get(yaml_id) or []
        fh = next((h for h in fan_headings if h["id"] == yaml_id), None)
        if not group:
            continue
        slack = y_limit - max(p["y"] + p["h"] for p in group)
        if slack > 1:
            for p in group:
                p["y"] += slack
            if fh:
                fh["y"] += slack
            print(f"  {yaml_id}: {slack:.0f} nach unten, 7. Text bleibt auf der Seite")

    for yaml_id, cfg in FAN_GROUPS.items():
        if not cfg.get("heading_lift_clear"):
            continue
        fh = next((h for h in fan_headings if h["id"] == yaml_id), None)
        if fh is None:
            continue
        hf = fh["font"]
        w = max(text_w(l, hf, bold=True) for l in fh["lines"])
        if fh["align"] == "right":
            hx0, hx1 = fh["x"] - w, fh["x"]
        elif fh["align"] == "left":
            hx0, hx1 = fh["x"], fh["x"] + w
        else:
            hx0, hx1 = fh["x"] - w / 2.0, fh["x"] + w / 2.0
        gap = cfg.get("heading_lift_gap_lh", 0.5) * lh
        others = [p for p in fan_items if p.get("yaml_id") != yaml_id
                  and p["x"] < hx1 + gap and p["x"] + p["w"] > hx0 - gap]
        lifted = 0.0
        for _ in range(len(others) + 1):
            top = fh["y"] - hf * 0.6
            bot = fh["y"] + hf * 1.12 * (len(fh["lines"]) - 1) + hf * 0.6
            hit = [p for p in others
                   if p["y"] < bot + gap and p["y"] + p["h"] > top - gap]
            if not hit:
                break
            dy = (bot + gap) - min(p["y"] for p in hit)
            fh["y"] -= dy
            lifted += dy
        if lifted:
            group = by_fan.get(yaml_id) or []
            for p in group:
                p["y"] -= lifted
            if group:
                fan_bottom[yaml_id] = max(p["y"] + p["h"] for p in group)
            print(f"  {yaml_id}: Fächer {lifted:.0f} nach oben (Überschrift frei)")

    def _shift_fan_y(yaml_id, dy):
        """Ganzen Fächer (7 Texte + Überschrift) vertikal verschieben."""
        group = by_fan.get(yaml_id) or []
        fh = next((h for h in fan_headings if h["id"] == yaml_id), None)
        for p in group:
            p["y"] += dy
        if fh:
            fh["y"] += dy
        if group:
            fan_bottom[yaml_id] = max(p["y"] + p["h"] for p in group)

    def _shift_fan_x(yaml_id, dx):
        """Ganzen Fächer (7 Texte + Überschrift) horizontal verschieben."""
        group = by_fan.get(yaml_id) or []
        fh = next((h for h in fan_headings if h["id"] == yaml_id), None)
        for p in group:
            p["x"] += dx
        if fh:
            fh["x"] += dx

    def _nudge_fans(key):
        for yaml_id, cfg in FAN_GROUPS.items():
            n = cfg.get(key)
            if not n:
                continue
            group = by_fan.get(yaml_id) or []
            if not group:
                continue
            top = min(group, key=lambda p: p["y"])
            dy = n * top.get("h_nudge", top["h"])
            _shift_fan_y(yaml_id, dy)
            direction = "oben" if dy < 0 else "unten"
            print(f"  {yaml_id}: {abs(dy):.0f} nach {direction} "
                  f"({n:g} Texthöhen, ganzer Fächer)")

    # Nach Seitenpin und Überschrift-Frei: explizite Nudges (z. B. dm-06g 1,5 hoch)
    _nudge_fans("y_nudge_blocks")

    # Untersten Text auf den n-ten Aspekt eines anderen Fächers legen
    for yaml_id, cfg in FAN_GROUPS.items():
        align = cfg.get("align_last_to")
        if not align:
            continue
        group = sorted(by_fan.get(yaml_id) or [], key=lambda p: p["y"])
        ref = sorted(by_fan.get(align["yaml_id"]) or [], key=lambda p: p["y"])
        idx = align.get("aspect_index", 0)
        if not group or idx >= len(ref):
            continue
        dy = ref[idx]["y"] - group[-1]["y"]
        extra = align.get("y_shift_blocks", 0)
        if extra:
            dy += extra * group[0].get("h_nudge", group[0]["h"])
        _shift_fan_y(yaml_id, dy)
        print(f"  {yaml_id}: unterster Text auf {idx + 1}. Text von "
              f"{align['yaml_id']} ({dy:+.0f})")

    # Untersten Text knapp oberhalb der Überschrift eines anderen Fächers
    for yaml_id, cfg in FAN_GROUPS.items():
        align = cfg.get("align_last_above_heading")
        if not align:
            continue
        group = by_fan.get(yaml_id) or []
        fh = next((h for h in fan_headings if h["id"] == align["yaml_id"]), None)
        if not group or fh is None:
            continue
        last_bot = max(p["y"] + p["h"] for p in group)
        head_top = fh["y"] - fh["font"] * 0.6
        gap = align.get("gap_lh", 1.0) * lh_draw
        dy = head_top - gap - last_bot
        _shift_fan_y(yaml_id, dy)
        print(f"  {yaml_id}: letzter Text oberhalb Überschrift "
              f"{align['yaml_id']} ({dy:+.0f})")

    # Nach den gegenseitigen Ausrichtungen: weitere Nudges vom aktuellen Bild
    _nudge_fans("y_nudge_after_blocks")

    for yaml_id, cfg in FAN_GROUPS.items():
        n = cfg.get("x_nudge_frac")
        if not n:
            continue
        group = by_fan.get(yaml_id) or []
        if not group:
            continue
        dx = n * group[0]["w"]
        _shift_fan_x(yaml_id, dx)
        direction = "rechts" if dx > 0 else "links"
        print(f"  {yaml_id}: {abs(dx):.0f} nach {direction} "
              f"({n:g} Textbreiten, ganzer Fächer)")

    for nudge in FAN_SHARED_NUDGES:
        ids = nudge["ids"]
        ref = None
        for yaml_id in ids:
            g = by_fan.get(yaml_id)
            if g:
                ref = g
                break
        if not ref:
            continue
        y_n = nudge.get("y_blocks", 0)
        x_n = nudge.get("x_frac", 0)
        ref_top = min(ref, key=lambda p: p["y"])
        dy = y_n * ref_top.get("h_nudge", ref_top["h"]) if y_n else 0.0
        dx = x_n * ref[0]["w"] if x_n else 0.0
        for yaml_id in ids:
            if dy:
                _shift_fan_y(yaml_id, dy)
            if dx:
                _shift_fan_x(yaml_id, dx)
        bits = []
        if dy:
            bits.append(f"{abs(dy):.0f} {'unten' if dy > 0 else 'oben'}")
        if dx:
            bits.append(f"{abs(dx):.0f} {'rechts' if dx > 0 else 'links'}")
        print(f"  {', '.join(ids)}: {' / '.join(bits)} (gemeinsam)")

    separate_stacked_fields(
        fan_items, fan_headings, font_draw, lh_draw, _shift_fan_y)

    if lang == "en":
        def _heading_top(fid):
            fh = next((h for h in fan_headings if h["id"] == fid), None)
            if fh is None:
                return None
            return fh["y"] - fh["font"] * 0.55

        def _seventh(fid):
            group = sorted(by_fan.get(fid) or [], key=lambda p: p["y"])
            return group[6] if len(group) >= 7 else None

        def _open_heading_gap(lower_id, upper_id, gap):
            """Unteres Feld so weit nach unten, dass die Überschrift unter dem 7. Kurztext frei steht."""
            block = _seventh(upper_id)
            head_top = _heading_top(lower_id)
            if block is None or head_top is None:
                return
            need = block["y"] + block["h"] + gap - head_top
            if need > 1:
                _shift_fan_y(lower_id, need)
                kw = (block.get("draw_block") or block["block"]).get("keyword", "")
                print(f"  {lower_id}: {need:.0f} nach unten, Abstand unter {upper_id} „{kw}“")

        # Erst „The Law secures“, danach „enables life“ (dessen 7. Text gerade mitgerückt ist).
        # Etwa eine halbe Kurztexthöhe, damit die Überschrift nicht am Text darüber klebt.
        air = lh_draw * 5.5
        _open_heading_gap("dm-04g", "dm-05k", air)
        _open_heading_gap("dm-06g", "dm-04g", air)
        _open_heading_gap("dm-05g", "dm-06k", air)

        def _kurz_h(fid):
            group = by_fan.get(fid) or []
            if not group:
                return 0.0
            top = min(group, key=lambda p: p["y"])
            return top.get("h_nudge", top["h"])

        up_k = _kurz_h("dm-03k")
        for fid in ("dm-03k", "dm-01k", "dm-02k"):
            _shift_fan_y(fid, -up_k)
        print(f"  dm-03k, dm-01k, dm-02k: {up_k:.0f} nach oben (1 Kurztexthöhe)")
        up_g = 2 * _kurz_h("dm-03g")
        for fid in ("dm-03g", "dm-01g", "dm-02g"):
            _shift_fan_y(fid, -up_g)
        print(f"  dm-03g, dm-01g, dm-02g: {up_g:.0f} nach oben (2 Kurztexthöhen)")

    # Nach dem Auseinanderrücken, damit ein einzelner Fächer nach oben
    # zurückkann, ohne die anderen mitzuschieben.
    _nudge_fans("y_nudge_final_blocks")

    for yaml_id, cfg in FAN_GROUPS.items():
        ref_id = cfg.get("align_heading_y_to")
        if not ref_id:
            continue
        fh = next((h for h in fan_headings if h["id"] == yaml_id), None)
        ref = next((h for h in fan_headings if h["id"] == ref_id), None)
        if fh is None or ref is None:
            continue
        dy = ref["y"] - fh["y"]
        if abs(dy) < 1:
            continue
        _shift_fan_y(yaml_id, dy)
        print(f"  {yaml_id}: Überschrift auf Höhe von {ref_id} ({dy:+.0f})")

    # Vor „unter …“, damit ein Fächer unter der schon verschobenen Vorlage liegt.
    _nudge_fans("y_nudge_settled_blocks")

    pending = [fid for fid, cfg in FAN_GROUPS.items() if cfg.get("place_below")]
    for _ in range(len(pending) + 1):
        if not pending:
            break
        placed_one = False
        for yaml_id in list(pending):
            ref_id = FAN_GROUPS[yaml_id].get("place_below")
            if ref_id in pending:
                continue
            ref = by_fan.get(ref_id) or []
            fh = next((h for h in fan_headings if h["id"] == yaml_id), None)
            pending.remove(yaml_id)
            placed_one = True
            if not ref or fh is None:
                continue
            ref_bot = max(p["y"] + p["h"] for p in ref)
            gap = lh_draw * 1.5
            head_top = fh["y"] - fh["font"] * 0.55
            dy = ref_bot + gap - head_top
            if abs(dy) < 1:
                continue
            _shift_fan_y(yaml_id, dy)
            print(f"  {yaml_id}: unter {ref_id} ({dy:+.0f})")
        if not placed_one:
            print("  place_below bleibt: " + ", ".join(pending))
            break

    # Nach „unter …“, damit ein einzelner Fächer noch nachrücken kann.
    _nudge_fans("y_nudge_after_place_blocks")

    def _span(fid):
        group = by_fan.get(fid) or []
        fh = next((h for h in fan_headings if h["id"] == fid), None)
        if not group:
            return None
        top = min(p["y"] for p in group)
        bot = max(p["y"] + p["h"] for p in group)
        if fh is not None:
            top = min(top, fh["y"] - fh["font"] * 0.55)
        return top, bot

    pending = [
        fid for fid, cfg in FAN_GROUPS.items()
        if cfg.get("place_center_in") or cfg.get("place_heading_at") is not None
    ]
    for _ in range(len(pending) + 1):
        if not pending:
            break
        placed_one = False
        for yaml_id in list(pending):
            cfg = FAN_GROUPS[yaml_id]
            ref_id = cfg.get("place_center_in") or cfg.get("place_heading_at")
            if ref_id in pending:
                continue
            span = _span(ref_id)
            fh = next((h for h in fan_headings if h["id"] == yaml_id), None)
            own = _span(yaml_id)
            pending.remove(yaml_id)
            placed_one = True
            if span is None or fh is None or own is None:
                continue
            if cfg.get("place_center_in"):
                target = (span[0] + span[1]) / 2.0
                dy = target - (own[0] + own[1]) / 2.0
                label = "Mitte in"
            else:
                frac = cfg.get("place_heading_frac", 0.5)
                target = span[0] + frac * (span[1] - span[0])
                dy = target - fh["y"]
                label = "Überschrift in"
            if abs(dy) < 1:
                continue
            _shift_fan_y(yaml_id, dy)
            print(f"  {yaml_id}: {label} {ref_id} ({dy:+.0f})")
        if not placed_one:
            print("  place_in bleibt: " + ", ".join(pending))
            break

    # Nach der Einordnung in einen anderen Fächer, damit nur dieser Fächer nachrückt.
    _nudge_fans("y_nudge_last_blocks")

    for yaml_id, cfg in FAN_GROUPS.items():
        n = cfg.get("x_nudge_last_frac")
        if not n:
            continue
        group = by_fan.get(yaml_id) or []
        if not group:
            continue
        dx = n * group[0]["w"]
        _shift_fan_x(yaml_id, dx)
        direction = "rechts" if dx > 0 else "links"
        print(f"  {yaml_id}: {abs(dx):.0f} nach {direction} "
              f"({n:g} Textbreiten)")

    for yaml_id, cfg in FAN_GROUPS.items():
        n = cfg.get("x_nudge_blocks")
        if not n:
            continue
        group = by_fan.get(yaml_id) or []
        if not group:
            continue
        top = min(group, key=lambda p: p["y"])
        dx = n * top.get("h_nudge", top["h"])
        _shift_fan_x(yaml_id, dx)
        direction = "rechts" if dx > 0 else "links"
        print(f"  {yaml_id}: {abs(dx):.0f} nach {direction} "
              f"({n:g} Texthöhen)")

    satz_lines = {}
    for p in fan_items:
        db = p.get("draw_block") or p["block"]
        n = len(db.get("title") or [])
        satz_lines[n] = satz_lines.get(n, 0) + 1
    print("Schlagsatz-Zeilen  "
          + ", ".join(f"{n}×{k}-zeilig" for k, n in sorted(satz_lines.items())))

    if fan_headings:
        top_h = min(fh["y"] for fh in fan_headings)
        bot_t = max(p["y"] + p["h"] for p in fan_items)
        print(f"Faecher  oben@{top_h:.0f}  unten@{bot_t:.0f}  Rand {PAGE_MARGIN:.0f}…{y_limit:.0f}")

    av_d = av_cx = av_cy = cap_font = 0.0
    cover_y = cover_h = cover_gap = 0.0
    primary_covers = []
    if os.path.isfile(AVATAR_SRC) and tri_h > 0:
        free_top = ges_bot_a2 + ges_dy
        free_bot = A0_H - PAGE_MARGIN
        av_d = tri_h * AVATAR_TRI_FRAC
        cap_font = heading_font * 0.42
        cover_h = COVER_H
        cover_w = cover_h * COVER_ASPECT
        n_primary, _n_sec, primary_dirs = corpus_counts()
        primary_covers = primary_cover_files(primary_dirs)
        n_cov = len(primary_covers)
        cover_gap = COVER_GAP_FRAC * cover_w
        cover_bottom = free_bot - 28.0
        for p in fan_items:
            yaml_id = p.get("yaml_id")
            idx = p.get("aspect_index")
            de_satz = ""
            if yaml_id in de_fields and idx is not None:
                aspects = de_fields[yaml_id].get("aspects") or []
                if 0 <= idx < len(aspects):
                    de_satz = aspects[idx].get("schlagsatz") or ""
            satz = ((p.get("draw_block") or {}).get("schlagsatz")
                    or (p.get("block") or {}).get("schlagsatz") or "")
            if (de_satz.startswith(COVER_ALIGN_SATZ)
                    or satz.startswith(COVER_ALIGN_SATZ)):
                cover_bottom = p["y"] + p["h"]
                print(f"  Cover-Unterkante = {yaml_id} "
                      f"„{(satz or de_satz)[:40]}…“ @{cover_bottom:.0f}")
                break
        cover_y = cover_bottom - cover_h + COVER_DY_H * cover_h
        av_cx = A0_W * AVATAR_X_FRAC
        av_cy = (free_top + free_bot) / 2.0
        av_cy = min(
            av_cy,
            cover_y - COVER_ROW_GAP - av_d / 2.0 - cap_font * 1.2)
        av_cy = max(av_cy, free_top + av_d / 2.0 + 20.0)
        r = av_d / 2.0
        qr_right = av_cx + r + max(36.0, av_d * 0.12) + QR_SIZE
        clear_x = max(av_cx + r, qr_right) + font_draw
        clear_bottom = cover_y + cover_h
        for p in fan_items:
            if (p["x"] < clear_x and p["x"] + p["w"] > av_cx - r - 400
                    and p["y"] < clear_bottom
                    and p["y"] + p["h"] > av_cy - r):
                p["x"] = max(p["x"], clear_x)
        clamp_fan_margin(
            [p for p in fan_items if p.get("yaml_id") == "dm-01g"],
            x_min=PAGE_MARGIN, x_max=A0_W - PAGE_MARGIN)

    clusters = []
    overflow = []
    for side in ("left", "right"):
        x = gutter_x(side)
        kra_batch = [g for g in regular if g["side"] == side and g["panel"] == "kra"]
        placed_k, left_k = place_staggered(
            kra_batch, x, kra_y0, y_limit_kra, col_w, font, lh,
            side=side, start="inner")
        clusters.extend(placed_k)
        overflow.extend(left_k)
        ges_batch = [g for g in regular if g["side"] == side and g["panel"] == "ges"]
        placed_g, left_g = place_staggered(
            ges_batch, x, ges_y0, y_limit, col_w, font, lh,
            side=side, start="outer")
        clusters.extend(placed_g)
        overflow.extend(left_g)

    if overflow:
        extra, still = place_staggered(
            overflow, PAGE_MARGIN, ges_y0, y_limit, col_w, font, lh, side="left")
        clusters.extend(extra)
        overflow = still
        if still:
            raise SystemExit(f"{len(still)} Gruppen passen nicht auf die Seite")

    out = []
    out.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'viewBox="0 0 {A0_W:.2f} {A0_H:.2f}" '
        f'width="{A0_W:.0f}" height="{A0_H:.0f}">')
    out.append(A2.font_face_svg())
    out.append(
        f'  <rect x="0" y="0" width="{A0_W:.2f}" height="{A0_H:.2f}" fill="{BG}"/>')
    hg = os.path.join(SG_ASSETS, "web", HINTERGRUND)
    if os.path.isfile(hg):
        out.append(
            f'  <image href="{HINTERGRUND}" '
            f'x="0" y="0" width="{A0_W:.2f}" height="{A0_H:.2f}" '
            f'preserveAspectRatio="none"/>')

    # Sieben Texte um Titelzeilen mitziehen, bevor sie gezeichnet werden.
    # Die Überschrift verschiebt heading_nudge_lh danach um denselben Schritt.
    for yaml_id, cfg in FAN_GROUPS.items():
        n = cfg.get("blocks_nudge_lh")
        if not n:
            continue
        fh = next((h for h in fan_headings if h["id"] == yaml_id), None)
        group = by_fan.get(yaml_id) or []
        if fh is None or not group:
            continue
        dy = n * fh["font"] * 1.12
        for p in group:
            p["y"] += dy
        print(f"  {yaml_id}: sieben Texte {abs(dy):.0f} nach "
              f"{'unten' if dy > 0 else 'oben'} ({n:g} Titelzeilen)")

    # Fächer-Blöcke (ohne Karten-Rechteck; 7-Zeiler am Dreieck sind aus)
    for fi in fan_items:
        out.append(draw_aspect_group(fi, font_draw, lh_draw))

    # Nur die Feld-Überschrift, der Kurztext darunter bleibt.
    for fh in fan_headings:
        cfg = FAN_GROUPS.get(fh["id"], {})
        n_lh = cfg.get("heading_nudge_lh", 0.0)
        n_frac = cfg.get("heading_nudge_text_frac", 0.0)
        if not n_lh and not n_frac:
            continue
        group = by_fan.get(fh["id"]) or []
        if n_lh:
            dy = n_lh * fh["font"] * 1.12
            fh["y"] += dy
            print(f"  {fh['id']}: Überschrift {abs(dy):.0f} nach "
                  f"{'unten' if dy > 0 else 'oben'} ({n_lh:g} Titelzeilen)")
        if n_frac and group:
            dx = n_frac * group[0]["w"]
            fh["x"] += dx
            print(f"  {fh['id']}: Überschrift {abs(dx):.0f} nach "
                  f"{'rechts' if dx > 0 else 'links'} "
                  f"({n_frac:g} Textbreiten des Textes darunter)")

    for fh in fan_headings:
        out.append(draw_fan_heading(
            fh["x"], fh["y"], fh["lines"], fh["font"],
            align=fh.get("align", "center")))

    # Hauptsatz: alte vertikale Lage, horizontal Mitte der zwei Textblöcke.
    # Die Überschrift darf left/right sein, ohne den Satz mitzuziehen.
    def _text_center_x(yaml_id):
        group = by_fan.get(yaml_id) or []
        if not group:
            raise SystemExit(f"Hauptsatz-Anker {yaml_id} fehlt")
        first = min(group, key=lambda p: p["y"])
        return first["x"] + first["w"] / 2.0

    ges_top = ges_top_a2 + ges_dy
    hauptsatz_lh = HAUPTSATZ_FONT * HAUPTSATZ_LH
    letter_w = text_w("n", HAUPTSATZ_FONT)
    hs_right_frac = float(overrides.get(
        "HAUPTSATZ_X_RIGHT_FRAC", HAUPTSATZ_X_RIGHT_FRAC))
    hs_left_letters = float(overrides.get(
        "HAUPTSATZ_X_LEFT_LETTERS", HAUPTSATZ_X_LEFT_LETTERS))
    hauptsatz_cx = (
        (_text_center_x("dm-06k") + _text_center_x("dm-02k")) / 2.0
        + A0_W * hs_right_frac
        - hs_left_letters * letter_w)
    hauptsatz_cy = (kra_bot + ges_top) / 2.0 - hauptsatz_lh
    hauptsatz_lines = wrap_text(
        t(HAUPTSATZ, context="hauptsatz.quote"),
        HAUPTSATZ_FONT, a2_w * HAUPTSATZ_WIDTH_FRAC)
    out.append(draw_hauptsatz(
        hauptsatz_cx, hauptsatz_cy, hauptsatz_lines,
        HAUPTSATZ_FONT, HAUPTSATZ_COLOR,
        author=t(HAUPTSATZ_AUTHOR, context="hauptsatz.author")))
    print(f"Hauptsatz  @ {hauptsatz_cx:.0f},{hauptsatz_cy:.0f}  "
          f"(alte Höhe, x Mitte + {hs_right_frac:.0%} rechts "
          f"− {hs_left_letters:g} Buchstaben)")

    out.append(f'  <g id="a2-content" transform="translate({shift_x:.2f},{SHIFT_Y:.2f})">')
    out.append(inner.rstrip())
    out.append("  </g>")

    qr_x = qr_y = 0.0
    if av_d > 0:
        gap_av_qr = max(36.0, av_d * 0.12)
        qr_x = av_cx + av_d / 2.0 + gap_av_qr
        qr_y = av_cy - QR_SIZE / 2.0
    else:
        qr_x = A0_W - PAGE_MARGIN - QR_SIZE - 24.0
        qr_y = A0_H - PAGE_MARGIN - QR_SIZE - 24.0

    body = list(out)

    if os.path.isfile(AVATAR_SRC) and tri_h > 0 and av_d > 0:
        n_primary, n_secondary, _ = corpus_counts()
        intro_font = HAUPTSATZ_FONT * INTRO_FONT_SCALE
        intro_x = av_cx - av_d / 2.0 - intro_font * 0.8
        left_edge = PAGE_MARGIN + 80.0
        for p in fan_items:
            if p["x"] + p["w"] < intro_x and p["y"] + p["h"] > av_cy - av_d:
                left_edge = max(left_edge, p["x"] + p["w"] + 48.0)
        intro_w = max(720.0, intro_x - left_edge)
        _intro_text = philo_intro_text(n_primary, n_secondary)
        intro_lines = wrap_text(_intro_text, intro_font, intro_w)
        out.append(draw_philo_band(
            av_cx, av_cy, av_d,
            t(AVATAR_CAPTION, context="avatar.caption"), cap_font,
            intro_lines=intro_lines, intro_font=intro_font, intro_x=intro_x,
            qr_size=QR_SIZE, covers=primary_covers, cover_y=cover_y,
            cover_h=cover_h, cover_gap=cover_gap, cover_dx_w=cover_dx_w))
        print(f"Avatar  {av_d:.0f}px  @ {av_cx:.0f},{av_cy:.0f}  "
              f"QR {QR_SIZE:.0f} rechts  Cover {len(primary_covers)}×"
              f"{cover_h:.0f}h  Primär {n_primary} / Sekundär {n_secondary}")

    out.append("</svg>")
    svg = "\n".join(out) + "\n"

    content_bottom = max(p["y"] + p["h"] for p in fan_items) if fan_items else 0.0
    if fan_headings:
        content_bottom = max(
            content_bottom,
            max(h["y"] + h["font"] * 1.4 for h in fan_headings))
    content_bottom = max(content_bottom, ges_bot_a2 + ges_dy, qr_y + QR_SIZE)
    web_h = min(A0_H, content_bottom + PAGE_MARGIN)
    web_parts = list(body)
    web_parts[0] = (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'viewBox="0 0 {A0_W:.2f} {web_h:.2f}" '
        f'width="{A0_W:.0f}" height="{web_h:.0f}">')
    web_parts[1] = web_font_face_svg()
    web_parts.append(draw_qr(qr_x, qr_y, QR_SIZE, href=QR_HREF))
    web_parts.append("</svg>")
    web_svg = "\n".join(web_parts) + "\n"
    hg = os.path.join(SG_ASSETS, "web", HINTERGRUND)
    manifest = build_web_manifest(
        lang, web_h, fan_items, fan_headings, de_fields, fields, hg)
    write_web_page(lang, web_svg, manifest)

    out_dir = os.path.join(SG_ASSETS, lang)
    os.makedirs(out_dir, exist_ok=True)
    print(f"DIN A0  {A0_W:.0f}×{A0_H:.0f}")
    print(f"kra_dy={kra_dy:.0f}  ges_dy={ges_dy:.0f}  "
          f"ges {ges_top_a2 + ges_dy:.0f}…{ges_bot_a2 + ges_dy:.0f}  "
          f"free≈{(ges_top_a2 + ges_dy) - kra_bot:.0f}")
    print(f"7er-Bloecke: {len(seven)}  Gruppen: {len(clusters)}  "
          f"Faecher: {len(fan_headings)}")
    print(f"Ueberlauf unten: {len(overflow)}")
    print(f"Faecher-Font  {font:.1f} → {font_draw:.1f}  "
          f"(Strahlen {a2.get('rad_font', 0):.1f} × {A2.ARC_ZOOM})")
    fit = estimate_aspect_fit(fan_items, font_draw, lh_draw)
    print(
        f"Kuerzung  {fit['n']} Texte, {fit['n_over']} ueberlaufen: "
        f"ca. {fit['cut_pct']:.0f} % der Erklaertexte "
        f"({fit['chars_now'] - fit['chars_fit']:.0f} von {fit['chars_now']} Zeichen, "
        f"{fit['lines_now'] - fit['lines_fit']} von {fit['lines_now']} Zeilen)"
    )
    import tempfile
    base = FILE_BASENAME.get(lang, FILE_BASENAME["de"])
    out_jpg = os.path.join(out_dir, f"{base}-a0.jpg")
    out_pdf = os.path.join(out_dir, f"{base}-a0.pdf")

    standalone, n_images = standalone_svg(svg)
    out_standalone = os.path.join(out_dir, f"{base}-a0.svg")
    with open(out_standalone, "w", encoding="utf-8") as f:
        f.write(standalone)
    print(f"wrote {out_standalone}  {n_images} Bilder eingebettet")
    publish_standalone_poster(lang, out_standalone)

    if skip_raster:
        print("skip-raster: PDF/JPG unverändert")
        return

    with tempfile.TemporaryDirectory(prefix="a0-render-") as tmp:
        out_svg = os.path.join(tmp, ".a0-render.svg")
        with open(out_svg, "w", encoding="utf-8") as f:
            f.write(svg)
        A2.copy_derived_font(tmp)
        for name in (HINTERGRUND, A2.TRI_KRANK_NAME, A2.TRI_GESUND_NAME):
            src = os.path.join(SG_ASSETS, "web", name)
            if os.path.isfile(src):
                shutil.copy2(src, os.path.join(tmp, name))
        if os.path.isfile(QR_SRC):
            shutil.copy2(QR_SRC, os.path.join(tmp, QR_HREF))
        if os.path.isfile(AVATAR_SRC):
            shutil.copy2(AVATAR_SRC, os.path.join(tmp, AVATAR_HREF))
        for cov in primary_covers:
            shutil.copy2(cov["path"], os.path.join(tmp, cov["href"]))
        png_tmp = os.path.join(tmp, ".a0-render.png")
        subprocess.run(
            ["rsvg-convert", "-w", str(JPG_W), "-h", str(JPG_H),
             out_svg, "-o", png_tmp],
            check=True,
        )
        subprocess.run(
            ["magick", png_tmp,
             "-density", str(DPI), "-units", "PixelsPerInch",
             "-quality", "92",
             out_jpg],
            check=True,
        )
        subprocess.run(
            ["magick", png_tmp,
             "-density", str(DPI), "-units", "PixelsPerInch",
             "-compress", "JPEG", "-quality", "92",
             out_pdf],
            check=True,
        )
    print(f"wrote {out_pdf}  DIN A0  841×1189 mm @ {DPI} dpi")
    print(f"wrote {out_jpg}  {JPG_W}×{JPG_H}")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(description="Soziale Gesundheit A0")
    _parser.add_argument("--lang", default="de",
                         help="Sprache (de, en, …)")
    _parser.add_argument("--skip-raster", action="store_true",
                         help="JPG/PDF nicht erzeugen")
    _args = _parser.parse_args()
    from poster_i18n import set_language
    set_language(_args.lang)
    main(lang=_args.lang, skip_raster=_args.skip_raster)
