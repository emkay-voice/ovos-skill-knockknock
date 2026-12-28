"""Every language has every text, with the same {fields}, and the files OVOS reads."""
import re

from conftest import LANGS, ROOT, load

FIELD = re.compile(r"\{(\w+)\}")
INTENTS = ["tell", "knock_tell", "nerd", "from", "teach", "knock", "count", "forget",
           "riddle", "riddle_teach", "not_funny", "funny"]


def fields(value):
    texts = value if isinstance(value, list) else [value]
    return [set(FIELD.findall(t)) for t in texts]


def test_every_language_has_every_text():
    en = load(ROOT / "locale/en-US/jokes.json")
    panel = load(ROOT / "locale/en-US/controlpanel.json")
    for lang in LANGS:
        texts = load(ROOT / f"locale/{lang}/jokes.json")
        for part in ("say", "words"):
            assert set(texts[part]) == set(en[part]), (lang, part)
        for key, value in en["say"].items():
            want = fields(value)[0]
            assert all(f == want for f in fields(texts["say"][key])), (lang, key)
        assert set(load(ROOT / f"locale/{lang}/controlpanel.json")) == set(panel), lang
        for intent in INTENTS:
            lines = (ROOT / f"locale/{lang}/{intent}.intent").read_text(encoding="utf-8").split("\n")
            assert [l for l in lines if l.strip()], (lang, intent)
        skill = load(ROOT / f"locale/{lang}/skill.json")
        assert skill["skill_id"] == "ovos-skill-knockknock.emkay-voice" and skill["examples"]


def test_golden_utterances():
    import json
    for lang in LANGS:
        rows = [json.loads(l) for l in (ROOT / f"test/end2end/golden_utterances_{lang}.jsonl")
                .read_text(encoding="utf-8").splitlines() if l.strip()]
        assert rows, lang
        assert {r["intent_label"] for r in rows} >= {f"{i}.intent" for i in ("tell", "knock", "teach")}, lang


def test_the_panel_takes_the_page():
    """A list's meta is a label: a bare "{field}" makes the control panel leave the whole page out."""
    for block in load(ROOT / "controlpanel.json")["blocks"]:
        if "meta" in block:
            assert not str(block["meta"]).startswith("{") or isinstance(block["meta"], dict), block["meta"]
