"""
Poster i18n — gettext-basierte Uebersetzung fuer die Soziale-Gesundheit-Poster.

Verwendung in generate-a2.py / generate-a0.py:

    from poster_i18n import set_language, t, t_lines, translate_fields

    set_language("en")                       # vor allem anderen aufrufen
    lines = t_lines("Zeile 1\\nZeile 2",
                     context="main_title")   # → ["Line 1", "Line 2"]
    text  = t("Brüderlichkeit",
              context="inner.gesund.0")      # → "Brotherhood"
"""
import gettext
import importlib.util
import os

_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT = os.path.dirname(_DIR)
LOCALE_DIR = os.path.join(_PROJECT, "locale")
DOMAIN = "poster"

_current_lang = "de"
_trans = gettext.NullTranslations()


def set_language(lang: str):
    """Sprache setzen.  Muss vor dem ersten t()-Aufruf stehen.

    Deutsch liest das PO mit: gleiche msgstr lässt den Text, ein Umbruch
    in der msgstr setzt die Zeilen der Überschrift.
    """
    global _trans, _current_lang
    _current_lang = lang
    _trans = gettext.translation(
        DOMAIN, LOCALE_DIR, languages=[lang], fallback=True)


def t(msgid: str, context: str | None = None) -> str:
    """Einzelnen String uebersetzen.  Mit context wird pgettext simuliert."""
    if context:
        # Standard-Trick: msgctxt + "\x04" + msgid  (wie Django, glib, …)
        ctxt_msgid = f"{context}\x04{msgid}"
        result = _trans.gettext(ctxt_msgid)
        if result != ctxt_msgid:
            return result
        # Fallback: ohne Context probieren (falls PO keinen Context hat)
        result = _trans.gettext(msgid)
        if result != msgid:
            return result
        return msgid  # kein Treffer → Original
    return _trans.gettext(msgid)


def t_lines(msgid: str, context: str | None = None) -> list[str]:
    """Uebersetzen und an '\\n' splitten — fuer Ueberschriften mit fixer Zeilentrennung."""
    return t(msgid, context).split("\n")


def current_language() -> str:
    return _current_lang


def peek_lines(lang: str, msgid: str, context: str | None = None) -> list[str]:
    """Übersetzung einer anderen Sprache lesen, ohne die aktive Sprache zu wechseln."""
    trans = gettext.translation(
        DOMAIN, LOCALE_DIR, languages=[lang], fallback=True)
    if context:
        ctxt_msgid = f"{context}\x04{msgid}"
        result = trans.gettext(ctxt_msgid)
        if result == ctxt_msgid:
            result = msgid
    else:
        result = trans.gettext(msgid)
    return result.split("\n")


def translate_fields(fields: dict) -> dict:
    """YAML-Felder-Dict mit PO-Uebersetzungen ueberlagern.

    Nur aktiv wenn _current_lang != "de".  Fehlende Uebersetzungen
    (leerer msgstr) fallen auf den deutschen Originaltext zurueck.
    """
    if _current_lang == "de":
        return fields
    out = {}
    for fid, fdata in fields.items():
        out[fid] = {
            **fdata,
            "titel": t(fdata["titel"], context=f"{fid}.titel"),
            "richtung": t(fdata["richtung"], context=f"{fid}.richtung"),
            "aspects": [
                {
                    **a,
                    "schlagwort": t(a["schlagwort"],
                                    context=f"{fid}.aspect.{i}.schlagwort"),
                    "schlagsatz": t(a["schlagsatz"],
                                    context=f"{fid}.aspect.{i}.schlagsatz"),
                    "kurztext": t(a["kurztext"],
                                  context=f"{fid}.aspect.{i}.kurztext")
                                if a.get("kurztext") else a.get("kurztext", ""),
                    "text": t(a["text"],
                              context=f"{fid}.aspect.{i}.text")
                           if a.get("text") else a.get("text", ""),
                }
                for i, a in enumerate(fdata["aspects"])
            ],
        }
    return out


def load_layout_overrides(lang: str) -> dict:
    """Optionale sprachspezifische Layout-Overrides laden.

    Sucht locale/{lang}/layout_overrides.py und gibt dessen Inhalt
    als dict zurueck (leeres dict wenn Datei fehlt).
    """
    path = os.path.join(LOCALE_DIR, lang, "layout_overrides.py")
    if not os.path.isfile(path):
        return {}
    spec = importlib.util.spec_from_file_location(
        f"layout_overrides_{lang}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return {k: v for k, v in vars(mod).items() if not k.startswith("_")}
