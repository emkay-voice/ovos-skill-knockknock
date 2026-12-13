# Copyright 2026 emkay-voice
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""The joke book: the jokes that come with the skill, the ones the family
taught it, and which joke to tell next.

A joke is a small dict. Three kinds:

    {"kind": "two",   "setup": "Why are cats good at video games?", "punchline": "They have nine lives."}
    {"kind": "one",   "setup": "Schrödinger's cat walks into a bar and doesn't."}
    {"kind": "knock", "name": "Lettuce", "punchline": "Lettuce in, it's cold out here!"}
    {"kind": "riddle", "setup": "What has four legs but can't walk?", "punchline": "A table!",
     "answers": ["table"]}

A riddle is only told when one is asked for; the other kinds make up the jokes.

The bundled ones live in jokes/<lang>.json (lang without its country: "da"),
each with an "id" and maybe a "topic" (christmas, spooky, nerd). Taught ones
are kept as data, so My Emkay can share them with your other devices:

    {"id": "f3a9c1", "lang": "da", "kind": "two", "setup": "...", "punchline": "...",
     "who": "Sofie", "t": 1765000000.0}

A forgotten taught joke stays as {"id", "deleted": true, "t"}, so the
forgetting reaches the other devices too. "Don't tell that one again" about a
bundled joke is kept the same way, as {"id": "x-<its id>", "blocked": true, "t"}, and
"that one was funny" as {"id": "l-<its id>", "liked": true, "t"}: liked jokes
come up more often.
"""
import datetime
import json
import random
import secrets
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
#: a joke told is not told again until this share of the pool has been told
REPEAT_AFTER = 0.6
#: how often a joke the family taught is picked, when there are any
FAMILY_SHARE = 0.4
#: how often a joke somebody liked is picked, when there are any
LIKED_SHARE = 0.25
KINDS = ("one", "two", "knock", "riddle")
#: how often a joke of the season is picked, in its season
SEASON_SHARE = 0.5
#: topics only told when asked for (or in their season)
ON_REQUEST = {"nerd"}
SEASONS = {"christmas": ((11, 15), (12, 31)), "spooky": ((10, 1), (11, 1))}
#: what an export is: {"emkayJokes": 1, "items": [...]}
EXPORT_FORMAT = "emkayJokes"


def lang_of(lang):
    """The language without its country: "da-DK" -> "da"."""
    return (lang or "en").lower().replace("_", "-").split("-")[0]


def normalize(text):
    return " ".join("".join(c if c.isalnum() else " " for c in (text or "").lower()).split())


def in_season(topic, today=None):
    if topic not in SEASONS:
        return False
    today = today or datetime.date.today()
    (m1, d1), (m2, d2) = SEASONS[topic]
    return (m1, d1) <= (today.month, today.day) <= (m2, d2)


def bundled(lang):
    """The jokes that come with the skill in this language, or []."""
    path = HERE / "jokes" / f"{lang_of(lang)}.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))["jokes"]
    except (OSError, ValueError, KeyError):
        return []


def text_of(joke):
    """The whole joke as one line - to compare and to show."""
    if joke.get("kind") == "knock":
        return f"{joke.get('name', '')} - {joke.get('punchline', '')}"
    return " ".join(p for p in (joke.get("setup"), joke.get("punchline")) if p)


class Jokebook:
    def __init__(self, folder, clock=time.time, rng=random):
        self.path = Path(folder) / "jokebook.json"
        self.clock = clock
        self.rng = rng
        self.items = {}       # taught jokes and blocked bundled ones, by id
        self.recent = []      # ids of jokes told lately, newest last (this device only)
        self._load()

    # -- keeping it ---------------------------------------------------------

    def _load(self):
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        self.items = {i["id"]: i for i in data.get("items", []) if isinstance(i, dict) and i.get("id")}
        self.recent = [r for r in data.get("recent", []) if isinstance(r, str)]

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"items": list(self.items.values()), "recent": self.recent},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    # -- what the family taught ---------------------------------------------

    def family(self, lang=None):
        """The jokes the family taught (in `lang`), newest first."""
        jokes = [i for i in self.items.values()
                 if not i.get("deleted") and not i.get("blocked") and i.get("kind")
                 and (lang is None or i.get("lang") == lang_of(lang))]
        return sorted(jokes, key=lambda i: -i.get("t", 0))

    def teach(self, lang, kind, setup="", punchline="", name="", who="", answers=()):
        """Keep a joke the family told. The same joke told again is not kept twice."""
        joke = {"kind": kind, "setup": setup.strip(), "punchline": punchline.strip(),
                "name": name.strip(), "who": who.strip()}
        joke = {k: v for k, v in joke.items() if v}
        if answers:
            joke["answers"] = [a.strip() for a in answers if a and a.strip()]
        same = normalize(text_of(joke))
        for item in self.family(lang):
            if normalize(text_of(item)) == same:
                if who and not item.get("who"):
                    item.update(who=who.strip(), t=self.clock())
                    self.save()
                return item
        item = dict(joke, id=secrets.token_hex(3), lang=lang_of(lang), t=self.clock())
        self.items[item["id"]] = item
        self.save()
        return item

    def forget(self, joke_id):
        """Forget a taught joke - or, for a bundled one, never tell it again.
        Returns the item that says so (to share), or None."""
        if joke_id in self.items and self.items[joke_id].get("kind"):
            item = {"id": joke_id, "deleted": True, "t": self.clock()}
        elif any(j["id"] == joke_id for lang in self._langs() for j in bundled(lang)):
            item = {"id": f"x-{joke_id}", "blocked": True, "t": self.clock()}
        else:
            return None
        self.items[item["id"]] = item
        self.save()
        return item

    def unblock(self, joke_id):
        """Tell a bundled joke again after all."""
        key = joke_id if joke_id.startswith("x-") else f"x-{joke_id}"
        if not self.items.get(key, {}).get("blocked"):
            return None
        item = {"id": key, "blocked": False, "t": self.clock()}
        self.items[key] = item
        self.save()
        return item

    def like(self, joke_id):
        """"That one was funny": it comes up more often."""
        item = {"id": f"l-{joke_id}", "liked": True, "t": self.clock()}
        self.items[item["id"]] = item
        self.save()
        return item

    def liked(self):
        return {i["id"][2:] for i in self.items.values() if i.get("liked")}

    def blocked(self, lang):
        """The bundled jokes in `lang` that are not to be told."""
        ids = {i["id"][2:] for i in self.items.values() if i.get("blocked")}
        return [j for j in bundled(lang) if j["id"] in ids]

    def _langs(self):
        return [p.stem for p in (HERE / "jokes").glob("*.json")]

    def merge(self, values):
        """Take in what your other devices know (My Emkay): the newest wins."""
        changed = False
        for key, item in (values or {}).items():
            if not isinstance(item, dict) or item.get("id") != key:
                continue
            mine = self.items.get(key)
            if mine is None or item.get("t", 0) > mine.get("t", 0):
                self.items[key] = item
                changed = True
        if changed:
            self.save()
        return changed

    # -- which joke now -----------------------------------------------------

    def pool(self, lang, kind=None, topic=None, who=None, today=None, also=()):
        """Every joke that may be told now: bundled ones not blocked, plus
        the family's. `topic` "nerd" etc. asks for that topic only; without
        it, topics told on request are left out (unless in `also`), and
        seasonal ones are kept for their season."""
        blocked = {i["id"][2:] for i in self.items.values() if i.get("blocked")}
        jokes = [dict(j, source="bundled") for j in bundled(lang) if j["id"] not in blocked]
        jokes += [dict(j, source="family") for j in self.family(lang)]
        if who:
            wanted = normalize(who)
            jokes = [j for j in jokes if j["source"] == "family" and normalize(j.get("who")) == wanted]
        if kind:
            jokes = [j for j in jokes if j.get("kind") == kind]
        else:
            jokes = [j for j in jokes if j.get("kind") != "riddle"]
        if topic:
            return [j for j in jokes if j.get("topic") == topic]
        return [j for j in jokes if not j.get("topic") or j["topic"] in also
                or (j["topic"] not in ON_REQUEST and (j["topic"] not in SEASONS or in_season(j["topic"], today)))]

    def pick(self, lang, kind=None, topic=None, who=None, today=None, also=()):
        """The next joke to tell, or None. Not one told lately; the family's
        own jokes and the season's come up often."""
        jokes = self.pool(lang, kind, topic, who, today, also)
        if not jokes:
            return None
        fresh = [j for j in jokes if j["id"] not in self.recent] or jokes
        family = [j for j in fresh if j["source"] == "family"]
        season = [j for j in fresh if j.get("topic") in SEASONS]
        liked = [j for j in fresh if j["id"] in self.liked()]
        if family and self.rng.random() < FAMILY_SHARE:
            fresh = family
        elif liked and self.rng.random() < LIKED_SHARE:
            fresh = liked
        elif season and not topic and self.rng.random() < SEASON_SHARE:
            fresh = season
        joke = self.rng.choice(fresh)
        self.told(joke["id"], len(jokes))
        return joke

    def told(self, joke_id, pool_size):
        self.recent = [r for r in self.recent if r != joke_id] + [joke_id]
        self.recent = self.recent[-max(1, int(pool_size * REPEAT_AFTER)):]
        self.save()

    def find(self, joke_id, lang):
        for j in bundled(lang):
            if j["id"] == joke_id:
                return dict(j, source="bundled")
        item = self.items.get(joke_id)
        return dict(item, source="family") if item and item.get("kind") and not item.get("deleted") else None

    def count(self, lang):
        """(how many jokes it knows in `lang`, how many of them the family taught)"""
        blocked = {i["id"][2:] for i in self.items.values() if i.get("blocked")}
        family = len(self.family(lang))
        return len([j for j in bundled(lang) if j["id"] not in blocked]) + family, family

    # -- a file to keep -------------------------------------------------------

    def export(self):
        return {EXPORT_FORMAT: 1, "items": self.family()}

    def import_file(self, data, check=lambda item: True):
        """Bring back jokes exported before. Returns the ones taken."""
        if not isinstance(data, dict) or EXPORT_FORMAT not in data:
            raise ValueError("not a joke book")
        taken = []
        for item in data.get("items", []):
            if not isinstance(item, dict) or item.get("kind") not in KINDS or not check(item):
                continue
            kept = self.teach(item.get("lang") or "en", item["kind"], item.get("setup", ""),
                              item.get("punchline", ""), item.get("name", ""), item.get("who", ""),
                              item.get("answers") or ())
            taken.append(kept)
        return taken
