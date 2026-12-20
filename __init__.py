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

"""Knock knock - and other jokes, and riddles, and add your own.

The assistant tells jokes as a game: "Knock knock!" waits for "who's
there?", a riddle-style joke waits for your guess before the punchline, and
a little drum (ba-dum-tss) follows when ovos-phal-plugin-midi is there.
"Tell me a riddle" asks one and gives two guesses. "That wasn't funny" right
after a joke keeps it from being told again; "that was funny" brings it up
more often.

The best part: you can teach it jokes. Say "knock knock", or "I want to
teach you a joke", tell it, and say who taught it - "this one's from Sofie!"
it says next time. With My Emkay, a joke taught to one device is known on
your others too. Nothing rude is learned (good manners' word lists).

The jokes it comes with are offline: JokeAPI's safe jokes (MIT), traditional
knock-knock jokes and a few that work in every language. Made for Emkay,
works on any OpenVoiceOS. See README.md.

No threads of its own and nothing that waits for the bus: Emkay runs in a
browser (Pyodide), where neither works.
"""
import base64
import json
import random
import time

from ovos_bus_client.message import Message
from ovos_bus_names import add_event_both
from ovos_patient_listening import PatientListening
from ovos_utils import classproperty
from ovos_utils.process_utils import RuntimeRequirements
from ovos_workshop.decorators import intent_handler
from ovos_workshop.skills import OVOSSkill

from . import manners
from .jokebook import Jokebook, lang_of, normalize, text_of

BUS = "ovos.knockknock."
DEFAULTS = {
    "rimshot": True,    # ba-dum-tss after a punchline (needs ovos-phal-plugin-midi)
    "nerd": False,      # nerd jokes in the mix too, not only when asked for
}
#: "forget that joke" works this long after a joke was told (seconds)
FORGET_WINDOW = 300
#: marks this skill's own question to My Emkay's sync plugin (see fallback-learn)
SYNC_CONTEXT = "knockknock_sync"
#: ba-dum-tss on General MIDI's drum channel: snare, tom, then kick and crash
RIMSHOT = [["note", 0.0, 9, 38, 110, 0.12], ["note", 0.2, 9, 45, 105, 0.15],
           ["note", 0.45, 9, 36, 110, 0.2], ["note", 0.45, 9, 49, 100, 1.2]]
#: the face's expressions (ovos-gui-web draws them; other GUIs ignore the message)
FACE = "ovos.face.expression"


class KnockKnockSkill(PatientListening, OVOSSkill):

    @classproperty
    def runtime_requirements(self):
        return RuntimeRequirements(
            internet_before_load=False, network_before_load=False,
            requires_internet=False, requires_network=False,
            no_internet_fallback=True, no_network_fallback=True)

    def __init__(self, *args, **kwargs):
        self.book = None
        self._last = None          # (joke id, when) - for "forget that joke"
        self._rimshot_next = False  # the drum, when this speech is over
        self._uploads = {}
        super().__init__(*args, **kwargs)

    def initialize(self):
        self.book = Jokebook(self.file_system.path)
        for msg_type, handler in (("jokes", self.handle_panel_jokes),
                                  ("blocked", self.handle_panel_blocked),
                                  ("form", self.handle_panel_form),
                                  ("teach", self.handle_panel_teach),
                                  ("forget", self.handle_panel_forget),
                                  ("unblock", self.handle_panel_unblock),
                                  ("export", self.handle_export),
                                  ("import", self.handle_import)):
            self.add_event(BUS + msg_type, handler)
        add_event_both(self, "recognizer_loop:audio_output_end", self.handle_spoken)   # and ovos.audio.output.ended, once
        self.add_event("ovos.sync.changed", self.handle_sync_changed)
        self.add_event("ovos.sync.get.response", self.handle_sync_values)
        self._ask_sync()

    # -- texts ------------------------------------------------------------------

    def _setting(self, key):
        return self.settings.get(key, DEFAULTS[key])

    def _texts(self):
        return self.resources.load_json_file("jokes.json")

    def _line(self, key, **values):
        text = self._texts()["say"][key]
        if isinstance(text, list):
            text = random.choice(text)
        return text.format(**values)

    def _say(self, key, **values):
        self.speak(self._line(key, **values))

    def _words(self, key):
        return [normalize(w) for w in self._texts()["words"][key]]

    def _has(self, reply, key):
        said = f" {normalize(reply)} "
        return any(f" {w} " in said for w in self._words(key))

    def _is_rude(self, *texts):
        return any(manners.is_rude(t, self.lang) for t in texts if t)

    def _face(self, name, seconds=3):
        """The face for a moment - looking at the door, laughing at the
        punchline. Sent just before the line: the eyes keep it while it
        speaks, and a look comes back when it stops."""
        self.bus.emit(Message(FACE, {"name": name, "seconds": seconds}))

    # -- telling --------------------------------------------------------------------

    @intent_handler("tell.intent")
    def handle_tell(self, message):
        """"Tell me a joke"."""
        self._tell(self.book.pick(self.lang, also=("nerd",) if self._setting("nerd") else ()), "no_jokes")

    @intent_handler("knock_tell.intent")
    def handle_tell_knock(self, message):
        """"Tell me a knock knock joke"."""
        self._tell(self.book.pick(self.lang, kind="knock"), "no_knock")

    @intent_handler("nerd.intent")
    def handle_tell_nerd(self, message):
        """"Tell me a nerd joke" - the programmers' jokes."""
        self._tell(self.book.pick(self.lang, topic="nerd"), "no_nerd")

    @intent_handler("riddle.intent")
    def handle_riddle(self, message):
        """"Tell me a riddle"."""
        self._tell(self.book.pick(self.lang, kind="riddle"), "no_riddles")

    @intent_handler("from.intent")
    def handle_tell_from(self, message):
        """"Tell me Sofie's joke", "a joke from Sofie"."""
        who = (message.data.get("who") or "").strip()
        joke = None
        # "Sofies vittighed", "Sofie's joke": the name with or without its s
        for name in dict.fromkeys([who, who.removesuffix("'s"), who.removesuffix("s")]):
            joke = joke or (self.book.pick(self.lang, who=name) if name else None)
        self._tell(joke, "none_from", who=self._name(who.removesuffix("'s")))

    def _tell(self, joke, none_key, **values):
        if joke is None:
            self._say(none_key, **values)
            return
        self._last = (joke["id"], time.time())
        credit = self._line("credit", who=joke["who"]) + " " if joke.get("who") else ""
        if joke.get("kind") == "knock":
            self._tell_knock(joke, credit)
        elif joke.get("kind") == "riddle":
            self._tell_riddle(joke, credit)
        elif joke.get("kind") == "two" and joke.get("punchline") and joke["setup"].rstrip().endswith("?"):
            # a question waits for a guess before the punchline
            self._face("pondering", 4)
            guess = self.ask_patiently(credit + joke["setup"], reminders=0)
            right = guess and not self._has(guess, "dont_know") and \
                normalize(joke["punchline"]) in normalize(guess)
            self._punchline((self._line("guessed") + " ") * bool(right) + joke["punchline"],
                            "proud" if right else self._laughing(joke))
        else:
            self._punchline(" ".join(p for p in (credit + joke["setup"], joke.get("punchline")) if p),
                            self._laughing(joke))

    @staticmethod
    def _laughing(joke):
        """A nerd joke gets the crazy face - made for exactly that."""
        return "crazy" if joke.get("topic") == "nerd" else "laughing"

    def _tell_knock(self, joke, credit):
        """Knock knock! - who's there? - Lettuce. - Lettuce who? - punchline."""
        self._face("look-left", 4)                 # at the door
        reply = self.ask_patiently(credit + self._line("knock"), reminders=0)
        if reply and not self._has(reply, "who"):
            if self._has(reply, "stop"):
                return
            reply = self.ask_patiently(self._line("say_who"), reminders=0)
        if not reply or self._has(reply, "stop"):
            return
        self._face("skeptical", 4)                 # waiting for "… who?"
        reply = self.ask_patiently(joke["name"], reminders=0)
        if reply is not None and self._has(reply, "stop"):
            return
        self._punchline(joke["punchline"], self._laughing(joke))

    def _tell_riddle(self, joke, credit):
        """A riddle: two guesses, then the answer."""
        answers = [normalize(a) for a in joke.get("answers") or [joke.get("punchline", "")] if normalize(a)]
        right = lambda reply: any(f" {a} " in f" {normalize(reply)} " for a in answers)
        self._face("pondering", 4)                 # thinking along while you guess
        guess = self.ask_patiently(credit + joke["setup"], reminders=0)
        if guess and not right(guess) and not self._has(guess, "dont_know") and not self._has(guess, "stop"):
            guess = self.ask_patiently(self._line("riddle_wrong"), reminders=0)
        if guess and self._has(guess, "stop") and not right(guess):
            return
        if guess and right(guess):
            self._punchline(self._line("riddle_right", answer=joke["punchline"]), "proud")   # for you
        else:
            self._punchline(self._line("riddle_answer", answer=joke["punchline"]), self._laughing(joke))

    def _punchline(self, text, face="laughing"):
        """Say the punchline - the drum follows when the speech is over."""
        self._rimshot_next = bool(self._setting("rimshot"))
        self._face(face)
        self.speak(text)

    def handle_spoken(self, message):
        if self._rimshot_next:
            self._rimshot_next = False
            self.bus.emit(Message("ovos.midi.events", {"source": self.skill_id,
                                                       "at": time.time() + 0.15, "events": RIMSHOT}))

    # -- learning a joke --------------------------------------------------------

    @intent_handler("knock.intent")
    def handle_knock(self, message):
        """Someone says "knock knock": play along, laugh - and ask to keep it."""
        name = self.ask_patiently(self._line("who_there"), reminders=1)
        if not name or self._has(name, "stop"):
            return
        punchline = self.ask_patiently(self._line("name_who", name=name), reminders=1)
        if not punchline or self._has(punchline, "stop"):
            return
        self._laugh()
        if self.ask_yesno(self._line("ask_keep")) != "yes":
            self._say("not_kept")
            return
        self._keep("knock", name=name, punchline=punchline)

    @intent_handler("teach.intent")
    def handle_teach(self, message):
        """"I want to teach you a joke": the start, the punchline, who."""
        setup = self.ask_patiently(self._line("teach_start"), reminders=1)
        if not setup or self._has(setup, "stop"):
            return
        if self._has(setup, "knock_words"):     # a knock-knock joke after all
            return self.handle_knock(message)
        punchline = self.ask_patiently(self._line("teach_punchline"), reminders=1)
        if punchline is not None and self._has(punchline, "stop"):
            return
        if not punchline or self._has(punchline, "done"):
            kind, punchline = "one", ""
        else:
            kind = "two"
        self._laugh()
        self._keep(kind, setup=setup, punchline=punchline)

    @intent_handler("riddle_teach.intent")
    def handle_riddle_teach(self, message):
        """"I have a riddle for you": the assistant tries, gives up, learns it."""
        question = self.ask_patiently(self._line("riddle_teach_start"), reminders=1)
        if not question or self._has(question, "stop"):
            return
        self._face("confused", 4)                  # Emkay gives up
        answer = self.ask_patiently(self._line("riddle_give_up"), reminders=1)
        if not answer or self._has(answer, "stop"):
            return
        self._laugh()
        self._keep("riddle", setup=question, punchline=answer, answers=[answer])

    def _laugh(self):
        self._rimshot_next = bool(self._setting("rimshot"))
        self._face("laughing")
        self._say("laugh")

    def _keep(self, kind, setup="", punchline="", name="", answers=()):
        if self._is_rude(setup, punchline, name):
            self._say("not_nice")
            return
        who = self.ask_patiently(self._line("ask_who"), reminders=0) or ""
        if self._has(who, "nobody") or self._is_rude(who):
            who = ""
        who = self._name(who)
        item = self.book.teach(self.lang, kind, setup, punchline, name, who, answers)
        self._share(item)
        self._last = (item["id"], time.time())
        self._say("kept", who=who) if who else self._say("kept_anon")

    def _name(self, said):
        """"It was Sofie" -> "Sofie": the words around a name dropped."""
        drop = set(self._words("name_filler"))
        words = [w for w in (said or "").replace(".", " ").replace("!", " ").split()
                 if normalize(w) not in drop]
        return " ".join(w[:1].upper() + w[1:] for w in words[:3])

    # -- what it knows ------------------------------------------------------------

    @intent_handler("count.intent")
    def handle_count(self, message):
        count, family = self.book.count(self.lang)
        self._say("count" if family else "count_none", count=count, family=family, more=count + 1)

    @intent_handler("forget.intent")
    def handle_forget(self, message):
        """"Forget that joke" just after one: a taught one is forgotten, a
        bundled one is not told again."""
        last, self._last = self._last, None
        if not last or time.time() - last[1] > FORGET_WINDOW:
            self._say("forget_nothing")
            return
        family = bool(self.book.items.get(last[0], {}).get("kind"))
        item = self.book.forget(last[0])
        if item:
            self._share(item)
        self._say("forgot_family" if family else "forgot_bundled")

    @intent_handler("not_funny.intent")
    def handle_not_funny(self, message):
        """"That wasn't funny": not told again, on any of your devices."""
        last, self._last = self._last, None
        if not last or time.time() - last[1] > FORGET_WINDOW:
            self._say("forget_nothing")
            return
        item = self.book.forget(last[0])
        if item:
            self._share(item)
        self._face("shy", 2)
        self._say("not_funny")

    @intent_handler("funny.intent")
    def handle_funny(self, message):
        """"That one was funny": told more often."""
        if not self._last or time.time() - self._last[1] > FORGET_WINDOW:
            self._say("forget_nothing")
            return
        self._share(self.book.like(self._last[0]))
        self._face("happy")
        self._say("funny")

    # -- sharing with your other devices (My Emkay) --------------------------------

    def _share(self, item):
        self.bus.emit(Message("ovos.sync.set", {"ns": self.skill_id, "key": item["id"], "value": item}))

    def _ask_sync(self):
        """Ask My Emkay's sync plugin what your other devices know. Without
        the plugin nothing answers, and the jokes stay on this device."""
        self.bus.emit(Message("ovos.sync.get", {"ns": self.skill_id}, {SYNC_CONTEXT: self.skill_id}))

    def handle_sync_values(self, message):
        if (message.context or {}).get(SYNC_CONTEXT) != self.skill_id:
            return
        values = message.data.get("values")
        if not isinstance(values, dict):
            return
        self.book.merge(values)
        for key, item in list(self.book.items.items()):
            if key not in values:
                self._share(item)

    def handle_sync_changed(self, message):
        if self.skill_id in (message.data.get("ns") or []):
            self._ask_sync()

    # -- the control panel -----------------------------------------------------------

    def _row(self, joke):
        if joke.get("kind") == "knock":
            title, text = self._line("knock") + " " + joke.get("name", ""), joke.get("punchline", "")
        else:
            title, text = joke.get("setup", ""), joke.get("punchline", "")
        return {"id": joke["id"], "title": title, "text": text, "who": joke.get("who", "")}

    def handle_panel_jokes(self, message):
        self.bus.emit(message.response({"items": [self._row(j) for j in self.book.family(self.lang)]}))

    def handle_panel_blocked(self, message):
        self.bus.emit(message.response({"items": [self._row(j) for j in self.book.blocked(self.lang)]}))

    def handle_panel_form(self, message):
        self.bus.emit(message.response({"setup": "", "punchline": "", "who": ""}))

    def handle_panel_teach(self, message):
        data = message.data or {}
        setup, punchline = (data.get("setup") or "").strip(), (data.get("punchline") or "").strip()
        who = (data.get("who") or "").strip()
        if not setup:
            self.bus.emit(message.response({"error": "a joke"}))
            return
        if self._is_rude(setup, punchline, who):
            self.bus.emit(message.response({"error": self._line("not_nice")}))
            return
        item = self.book.teach(self.lang, "two" if punchline else "one", setup, punchline, "", who)
        self._share(item)
        self.bus.emit(message.response({"id": item["id"]}))

    def handle_panel_forget(self, message):
        item = self.book.forget((message.data or {}).get("id") or "")
        if item:
            self._share(item)
        self.bus.emit(message.response({"forgotten": bool(item)}))

    def handle_panel_unblock(self, message):
        item = self.book.unblock((message.data or {}).get("id") or "")
        if item:
            self._share(item)
        self.bus.emit(message.response({"done": bool(item)}))

    def handle_export(self, message):
        """The family's jokes, as a file to keep or move."""
        raw = json.dumps(self.book.export(), ensure_ascii=False, indent=1).encode("utf-8")
        self.bus.emit(message.response({"data": base64.b64encode(raw).decode("ascii"),
                                        "count": len(self.book.family())}))

    def handle_import(self, message):
        """A file exported before, in parts (base64); the last part brings it in."""
        data = message.data or {}
        upload, part, parts = data.get("upload"), int(data.get("part", 0)), int(data.get("parts", 1))
        chunks = self._uploads.setdefault(upload, [])
        chunks.append(base64.b64decode(data.get("data") or ""))
        if part + 1 < parts:
            self.bus.emit(message.response({"part": part}))
            return
        raw = b"".join(self._uploads.pop(upload, chunks))
        try:
            taken = self.book.import_file(json.loads(raw.decode("utf-8")),
                                          check=lambda i: not self._is_rude(text_of(i), i.get("who", "")))
        except (ValueError, UnicodeDecodeError):
            self.bus.emit(message.response({"error": "not a joke book"}))
            return
        for item in taken:
            self._share(item)
        self.bus.emit(message.response({"imported": len(taken)}))
