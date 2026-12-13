"""Bring JokeAPI's jokes into jokes/<lang>.json - offline, filtered.

    python tools/jokeapi.py

JokeAPI (Sv443, MIT, https://github.com/Sv443-Network/JokeAPI) moved to
git.sv443.net; its GitHub repo keeps the joke files in its history. This
takes them from the last commit that had them, keeps only the jokes JokeAPI
marks safe with no flags, leaves out the ones listed in LEAVE_OUT (grown-up
themes, people's looks, nations, death - this is a family assistant, and the
"safe" mark is not quite enough for that), and writes them into
jokes/<lang>.json. Jokes there that did not come from JokeAPI (their ids do
not start with "jokeapi-") are kept as they are.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = "https://github.com/Sv443-Network/JokeAPI.git"
#: the last commit with data/jokes/regular/jokes-<lang>.json (the next one removed them)
COMMIT = "92269b022ec4d47831174184906485a677b56979~1"
#: the languages JokeAPI has that Emkay speaks (fr has no jokes, pt only a
#: Brazilian one about a film character)
LANGS = ["en", "de", "es"]
TOPICS = {"Programming": "nerd", "Christmas": "christmas", "Spooky": "spooky"}
LEAVE_OUT = {
    "en": {2, 12, 20, 28, 32, 36, 38, 41, 45, 52, 53, 54, 56, 58, 67, 81, 86, 136, 169, 177, 188, 201,
           238, 257, 265, 266, 273, 281, 282, 283, 284, 285, 286, 306, 308, 312, 313},
    "de": {1, 2, 14, 15, 17, 31},
    "es": {6},
}
#: JokeAPI's knock-knock jokes, told as knock-knock games: id -> (name, punchline)
KNOCK = {("en", 180): ("Recursion", "Knock knock.")}
JOKES = Path(__file__).resolve().parent.parent / "jokes"


def fetch(folder):
    subprocess.run(["git", "clone", "-q", "--filter=blob:none", "--no-checkout", REPO, folder], check=True)
    out = {}
    for lang in LANGS:
        raw = subprocess.run(["git", "-C", folder, "show", f"{COMMIT}:data/jokes/regular/jokes-{lang}.json"],
                             check=True, capture_output=True).stdout
        out[lang] = json.loads(raw)["jokes"]
    return out


def spoken(text):
    return " ".join((text or "").replace("\n", " ").split())


def convert(lang, joke):
    entry = {"id": f"jokeapi-{joke['id']}"}
    if (lang, joke["id"]) in KNOCK:
        name, punchline = KNOCK[(lang, joke["id"])]
        entry.update(kind="knock", name=name, punchline=punchline)
    elif joke["type"] == "twopart":
        entry.update(kind="two", setup=spoken(joke["setup"]), punchline=spoken(joke["delivery"]))
    else:
        entry.update(kind="one", setup=spoken(joke["joke"]))
    if joke["category"] in TOPICS:
        entry["topic"] = TOPICS[joke["category"]]
    return entry


def main():
    with tempfile.TemporaryDirectory() as folder:
        data = fetch(folder + "/jokeapi")
    for lang, jokes in data.items():
        keep = [convert(lang, j) for j in jokes
                if j.get("safe") and not any(j.get("flags", {}).values()) and j["id"] not in LEAVE_OUT[lang]]
        path = JOKES / f"{lang}.json"
        book = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"jokes": []}
        own = [j for j in book["jokes"] if not j["id"].startswith("jokeapi-")]
        book["jokes"] = own + keep
        path.write_text(json.dumps(book, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(lang, len(keep), "from JokeAPI,", len(own), "own", file=sys.stderr)


if __name__ == "__main__":
    main()
