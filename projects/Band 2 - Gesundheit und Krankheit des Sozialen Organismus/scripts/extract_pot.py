#!/usr/bin/env python3
"""
POT-Extraktor fuer die Soziale-Gesundheit-Poster.

Liest die Script-Konstanten und die YAML-Felder und erzeugt
locale/poster.pot  (und optional locale/de/LC_MESSAGES/poster.po).

    python extract_pot.py              # erzeugt .pot
    python extract_pot.py --seed-de    # erzeugt zusaetzlich de.po (Identitaet)
    python extract_pot.py --seed-en    # erzeugt zusaetzlich en.po (leer)

Danach:  msgmerge -U locale/en/LC_MESSAGES/poster.po locale/poster.pot
"""
import argparse
import importlib.util
import os
import re
import sys
import textwrap
from datetime import datetime, timezone

_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT = os.path.dirname(_DIR)
LOCALE_DIR = os.path.join(_PROJECT, "locale")
YAML_PATH = os.path.join(
    os.path.dirname(os.path.dirname(_PROJECT)),
    "sources", "typologies", "soziale-gesundheit.yaml")


def _load_a2():
    path = os.path.join(_DIR, "generate-a2.py")
    spec = importlib.util.spec_from_file_location("a2", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _po_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def _entry(context: str, msgid: str, comment: str = "") -> str:
    lines = []
    if comment:
        lines.append(f"#. {comment}")
    lines.append(f'msgctxt "{_po_escape(context)}"')
    lines.append(f'msgid "{_po_escape(msgid)}"')
    lines.append('msgstr ""')
    return "\n".join(lines) + "\n\n"


def _identity_entry(context: str, msgid: str, comment: str = "") -> str:
    """Fuer de.po: msgstr = msgid."""
    lines = []
    if comment:
        lines.append(f"#. {comment}")
    lines.append(f'msgctxt "{_po_escape(context)}"')
    lines.append(f'msgid "{_po_escape(msgid)}"')
    lines.append(f'msgstr "{_po_escape(msgid)}"')
    return "\n".join(lines) + "\n\n"


def _po_header(lang: str = "") -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M+0000")
    return textwrap.dedent(f"""\
        # Soziale Gesundheit Poster — {"Translations template" if not lang else lang}
        # Copyright (c) 2026 Michael Schmidt
        #
        msgid ""
        msgstr ""
        "Project-Id-Version: soziale-gesundheit-poster 1.0\\n"
        "POT-Creation-Date: {now}\\n"
        "PO-Revision-Date: {now}\\n"
        "Language: {lang}\\n"
        "MIME-Version: 1.0\\n"
        "Content-Type: text/plain; charset=UTF-8\\n"
        "Content-Transfer-Encoding: 8bit\\n"

    """)


def extract_script_entries(a2):
    """Kategorie A: Konstanten aus den Scripts."""
    entries = []

    # 0. Wasserzeichen
    entries.append(("watermark.krank", "Krankheit",
                    "Hintergrund-Wasserzeichen obere Haelfte"))
    entries.append(("watermark.gesund", "Gesundheit",
                    "Hintergrund-Wasserzeichen untere Haelfte"))

    # 1. Haupttitel
    entries.append(("main_title",
                    "\n".join(a2.MAIN_TITLE_LINES),
                    "Haupttitel (fixe Zeilentrennung beibehalten)"))

    # 2. Dreieck-Ecken
    for i, label in enumerate(a2.VERTEX_LABELS):
        if isinstance(label, list):
            text = "\n".join(label)
        else:
            text = label
        entries.append((f"vertex.{i}", text,
                        f"Dreieck-Ecke {i} (fixe Zeilentrennung)"))

    # 3. Innentexte
    for i, word in enumerate(a2.INNER_KRANK):
        entries.append((f"inner.krank.{i}", word, "Krankheits-Dreieck innen"))
    for _idx, _side, _anch, _color, before, after in a2.KRANK_CHAINS:
        entries.append((before[1], before[0], "Krankheits-Dreieck, Kette"))
        entries.append((after[1], after[0], "Krankheits-Dreieck, Kette"))
    for i, word in enumerate(a2.INNER_GESUND):
        entries.append((f"inner.gesund.{i}", word, "Gesundheits-Dreieck innen"))

    # 4. Richtungs-Labels in Halbkreisen
    for arc_idx, lines in sorted(a2.DIRECTION_PREFIX.items()):
        text = "\n".join(lines)
        entries.append((f"direction.{arc_idx}", text,
                        "Richtung im Halbkreis (fixe Zeilentrennung)"))

    # 5. Feld-Titel mit fixem Zeilenumbruch (TITLE_WRAP)
    for dm_id, lines in sorted(a2.TITLE_WRAP.items()):
        text = "\n".join(lines)
        entries.append((f"title_wrap.{dm_id}", text,
                        "Feld-Titel (fixe Zeilentrennung)"))

    # 6. Footer
    entries.append(("footer.name", a2.FOOTER_NAME, "Footer: Name"))
    entries.append(("footer.curated", a2.FOOTER_CURATED, "Footer: kuratiert von"))
    entries.append(("footer.curator", a2.FOOTER_CURATOR, "Footer: Kurator"))

    # 7. QR-Labels
    entries.append(("qr.left", a2.QR_A2_LEFT, "QR-Code: linkes Label"))
    entries.append(("qr.right", a2.QR_A2_RIGHT, "QR-Code: rechtes Label"))

    # 8. A0-spezifisch: Hauptsatz, Avatar, Intro — aus generate-a0.py lesen
    a0_path = os.path.join(_DIR, "generate-a0.py")
    with open(a0_path, encoding="utf-8") as f:
        a0_src = f.read()

    # Hauptsatz
    m = re.search(r'HAUPTSATZ\s*=\s*\((.*?)\)', a0_src, re.S)
    if m:
        raw = m.group(1)
        # Python-String-Konkatenation auswerten
        parts = re.findall(r'"([^"]*)"', raw)
        hauptsatz = "".join(parts)
        entries.append(("hauptsatz.quote", hauptsatz,
                        "Steiner-Zitat (Fliesstext, auto-wrap)"))

    m = re.search(r'HAUPTSATZ_AUTHOR\s*=\s*"([^"]+)"', a0_src)
    if m:
        entries.append(("hauptsatz.author", m.group(1), "Zitat-Autor"))

    # Avatar-Caption
    m = re.search(r'AVATAR_CAPTION\s*=\s*"([^"]+)"', a0_src)
    if m:
        entries.append(("avatar.caption", m.group(1), "Avatar-Beschriftung"))

    # Philo-Intro: den Text als ganzen Block extrahieren
    m = re.search(r'def philo_intro_text\(date\):\s*return\s*\((.*?)\)',
                  a0_src, re.S)
    if m:
        raw = m.group(1)
        parts = re.findall(r'"([^"]*)"', raw)
        intro = "".join(parts)
        # {date} Placeholder beibehalten
        entries.append(("philo_intro", intro,
                        "Philo-Vorstellung (Fliesstext, {date} ist Platzhalter)"))

    # Monate
    months_de = {
        1: "Jan.", 2: "Feb.", 3: "März", 4: "Apr.", 5: "Mai", 6: "Juni",
        7: "Juli", 8: "Aug.", 9: "Sep.", 10: "Okt.", 11: "Nov.", 12: "Dez.",
    }
    for num, name in months_de.items():
        entries.append((f"month.{num}", name, f"Monatsname {num}"))

    # GROUPS-Labels (A0: Richtungslabels in der Faecher-Legende)
    # Diese sind identisch mit den Richtungen aus der YAML → uebersetzen via richtung
    # Aber die GROUPS haben eigene Strings, die ebenfalls uebersetzbar sein muessen
    group_labels = set()
    for gm in re.finditer(
            r'\("(dm-\d+[gk])",\s*"(left|right)",\s*"(kra|ges)",\s*"([^"]+)"\)',
            a0_src):
        label = gm.group(4)
        if label not in group_labels:
            group_labels.add(label)
            entries.append((f"group_label.{label}", label,
                            "Richtungs-Label in A0-Faecher-Legende"))

    # heading_lines aus FAN_GROUPS (fixe Zeilentrennung)
    for hm in re.finditer(
            r'"(dm-\d+[gk])":\s*\{[^}]*"heading_lines":\s*\[([^\]]+)\]',
            a0_src):
        dm_id = hm.group(1)
        raw_lines = re.findall(r'"([^"]+)"', hm.group(2))
        text = "\n".join(raw_lines)
        ctx = f"title_wrap.{dm_id}"
        # Nur hinzufuegen wenn nicht schon via TITLE_WRAP vorhanden
        if not any(c == ctx for c, _, _ in entries):
            entries.append((ctx, text,
                            "Feld-Titel A0 (fixe Zeilentrennung)"))

    return entries


def extract_yaml_entries(a2):
    """Kategorie B: Inhalte aus der YAML."""
    fields = a2.load_yaml_fields()
    entries = []

    for fid in sorted(fields):
        f = fields[fid]
        entries.append((f"{fid}.titel", f["titel"], f"Feld-Titel {fid}"))
        entries.append((f"{fid}.richtung", f["richtung"],
                        f"Richtung {fid}"))
        for i, a in enumerate(f["aspects"]):
            prefix = f"{fid}.aspect.{i}"
            entries.append((f"{prefix}.schlagwort", a["schlagwort"],
                            f"Schlagwort {fid}[{i}]"))
            entries.append((f"{prefix}.schlagsatz", a["schlagsatz"],
                            f"Schlagsatz {fid}[{i}]"))
            if a.get("kurztext"):
                entries.append((f"{prefix}.kurztext", a["kurztext"],
                                f"Kurztext {fid}[{i}] (A2, Fliesstext)"))
            if a.get("text"):
                entries.append((f"{prefix}.text", a["text"],
                                f"Text {fid}[{i}] (A0, Fliesstext)"))

    return entries


def main():
    parser = argparse.ArgumentParser(description="POT-Extraktor")
    parser.add_argument("--seed-de", action="store_true",
                        help="de.po mit Identitaets-Mapping erzeugen")
    parser.add_argument("--seed-en", action="store_true",
                        help="en.po mit leeren msgstr erzeugen")
    args = parser.parse_args()

    a2 = _load_a2()
    script_entries = extract_script_entries(a2)
    yaml_entries = extract_yaml_entries(a2)
    all_entries = script_entries + yaml_entries

    print(f"Extrahiert: {len(script_entries)} Script + "
          f"{len(yaml_entries)} YAML = {len(all_entries)} Eintraege")

    # POT schreiben
    pot_path = os.path.join(LOCALE_DIR, "poster.pot")
    with open(pot_path, "w", encoding="utf-8") as f:
        f.write(_po_header())
        for ctx, msgid, comment in all_entries:
            f.write(_entry(ctx, msgid, comment))
    print(f"  → {pot_path}")

    # de.po (Identitaet)
    if args.seed_de:
        de_path = os.path.join(LOCALE_DIR, "de", "LC_MESSAGES", "poster.po")
        with open(de_path, "w", encoding="utf-8") as f:
            f.write(_po_header("de"))
            for ctx, msgid, comment in all_entries:
                f.write(_identity_entry(ctx, msgid, comment))
        print(f"  → {de_path}")

    # en.po (leer)
    if args.seed_en:
        en_path = os.path.join(LOCALE_DIR, "en", "LC_MESSAGES", "poster.po")
        with open(en_path, "w", encoding="utf-8") as f:
            f.write(_po_header("en"))
            for ctx, msgid, comment in all_entries:
                f.write(_entry(ctx, msgid, comment))
        print(f"  → {en_path}")


if __name__ == "__main__":
    main()
