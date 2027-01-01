"""Display text only. Never translate API keys or serialized map data."""
import json
import re
from pathlib import Path
from .workspace import LOCAL, save

PREFS = LOCAL/"language.json"
EN = json.loads(Path(__file__).with_name("en.json").read_text(encoding="utf-8"))


def read_language(path=PREFS):
    try:
        if json.loads(path.read_text(encoding="utf-8-sig")).get("language") == "en":
            return "en"
    except (OSError,ValueError,AttributeError):
        pass
    return "fr"


def set_language(lang,path=PREFS):
    if lang not in ("fr","en"):
        raise ValueError(lang)
    save(path,dict(language=lang),LOCAL)


LANG = read_language()


def t_(value):
    return EN.get(value,value) if LANG=="en" else value


def diagnostic(value):
    text = str(value)
    if LANG=="en":
        if text.startswith("Conflit "):
            return re.sub(r"^Conflit (.+) entre (\S+) et (\S+)$",r"Conflict on \1 between \2 and \3",text)
        if " demande " in text or " incompatible avec " in text:
            return (text.replace(" demande "," requires ").replace(" incompatible avec "," conflicts with ")
                        .replace(" • version incompatible"," • incompatible version"))
        if "Vérifie les capitales de ce scénario." in text:
            scenario,_,reason = text.partition(" • ")
            if reason:
                return scenario+" • "+diagnostic(reason.split(". Vérifie")[0])+". Check this scenario’s capitals."
        for key in sorted(EN,key=len,reverse=True):
            if text.startswith(key):
                return EN[key]+text[len(key):]
    return text
