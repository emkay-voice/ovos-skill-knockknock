"""The skill: telling, knock knock both ways, teaching, forgetting, sharing."""
import pytest
from ovos_bus_client.message import Message

from conftest import sent


def test_tell_a_knock_knock_joke(skill):
    skill.lang = "en-US"
    skill.replies = ["who's there", "lettuce who"]
    joke = skill.book.pool("en", kind="knock")[0]
    skill.book.pick = lambda *a, **k: joke
    skill.handle_tell_knock(None)
    assert skill.said[0] == "Knock knock!"
    assert skill.said[1] == joke["name"]
    assert skill.said[-1] == joke["punchline"]


def test_knock_knock_asks_for_who_is_there(skill):
    skill.lang = "en-US"
    skill.replies = ["hello", "who's there", "x who"]
    joke = skill.book.pool("en", kind="knock")[0]
    skill.book.pick = lambda *a, **k: joke
    skill.handle_tell_knock(None)
    assert "You say: who's there?" in skill.said
    assert skill.said[-1] == joke["punchline"]


def test_a_question_waits_for_a_guess(skill):
    skill.lang = "en-US"
    joke = {"id": "j", "kind": "two", "setup": "Why are cats good at games?", "punchline": "Nine lives."}
    skill.book.pick = lambda *a, **k: joke
    skill.replies = ["nine lives"]
    skill.handle_tell(None)
    assert skill.said == ["Why are cats good at games?", "You knew it! Nine lives."]


def test_rimshot_after_the_punchline(skill):
    skill.lang = "en-US"
    skill.book.pick = lambda *a, **k: {"id": "j", "kind": "one", "setup": "A joke."}
    skill.handle_tell(None)
    assert not sent(skill, "ovos.midi.events")
    skill.handle_spoken(None)
    assert sent(skill, "ovos.midi.events")[0].data["events"]
    skill.handle_spoken(None)
    assert len(sent(skill, "ovos.midi.events")) == 1


@pytest.mark.parametrize("names", [("recognizer_loop:audio_output_end",), ("ovos.audio.output.ended",),
                                   ("ovos.audio.output.ended", "recognizer_loop:audio_output_end")])  # an alpha bus
def test_rimshot_when_the_device_has_spoken(skill, names):
    skill.lang = "en-US"
    skill.book.pick = lambda *a, **k: {"id": "j", "kind": "one", "setup": "A joke."}
    skill.handle_tell(None)
    for name in names:
        skill.bus.emit(Message(name))
    assert len(sent(skill, "ovos.midi.events")) == 1


def test_no_rimshot_when_switched_off(skill):
    skill.lang = "en-US"
    skill.settings["rimshot"] = False
    skill.book.pick = lambda *a, **k: {"id": "j", "kind": "one", "setup": "A joke."}
    skill.handle_tell(None)
    skill.handle_spoken(None)
    assert not sent(skill, "ovos.midi.events")


def test_someone_tells_a_knock_knock_joke(skill):
    skill.lang = "da-DK"
    skill.replies = ["Ost", "ost og kiks", "yes", "det var Sofie"]
    skill.handle_knock(None)
    assert skill.said[0] == "Hvem der?" and skill.said[1] == "Ost hvem?"
    assert skill.said[-1] == "Tak, Sofie! Nu kan jeg den."
    joke = skill.book.family("da")[0]
    assert (joke["kind"], joke["name"], joke["punchline"], joke["who"]) == ("knock", "Ost", "ost og kiks", "Sofie")
    assert sent(skill, "ovos.sync.set")[-1].data["value"]["id"] == joke["id"]


def test_knock_knock_not_kept_when_no(skill):
    skill.lang = "en-US"
    skill.replies = ["Boo", "don't cry", "no"]
    skill.handle_knock(None)
    assert skill.said[-1] == "Okay, I'll forget it again."
    assert skill.book.family("en") == []


def test_teach_a_joke_and_tell_it_with_credit(skill):
    skill.lang = "en-US"
    skill.replies = ["Why did the cow cross the road?", "To get to the udder side", "my brother Tom"]
    skill.handle_teach(None)
    assert skill.said[-1] == "Thanks, Brother Tom! Now I know it."
    joke = skill.book.family("en")[0]
    assert joke["kind"] == "two" and joke["who"]
    skill.said.clear()
    skill.replies = ["no idea"]
    skill.book.pick = lambda *a, **k: dict(joke, source="family")
    skill.handle_tell(None)
    assert skill.said[0].startswith("This one's from")
    assert skill.said[-1] == "To get to the udder side"


def test_one_liner(skill):
    skill.lang = "en-US"
    skill.replies = ["I'm reading a book about glue. I can't put it down.", "that's it", "nobody"]
    skill.handle_teach(None)
    joke = skill.book.family("en")[0]
    assert joke["kind"] == "one" and "who" not in joke
    assert skill.said[-1] == "Got it! Now I know it."


def test_rude_jokes_are_not_kept(skill, monkeypatch):
    import ovos_skill_knockknock.manners as manners
    monkeypatch.setattr(manners, "is_rude", lambda text, lang: "rude" in (text or ""))
    skill.lang = "en-US"
    skill.replies = ["a rude joke", "that's it"]
    skill.handle_teach(None)
    assert skill.said[-1] == "I'd rather not pass that one on. Let's keep it friendly."
    assert skill.book.family("en") == []


def test_forget_that_joke(skill):
    skill.lang = "en-US"
    joke = skill.book.pool("en")[0]
    skill.book.pick = lambda *a, **k: joke
    skill.replies = ["?"]
    skill.handle_tell(None)
    skill.handle_forget(None)
    assert skill.said[-1] == "Okay, I won't tell that one again."
    assert joke["id"] in [j["id"] for j in skill.book.blocked("en")]
    skill.handle_forget(None)
    assert skill.said[-1] == "I haven't told a joke just now."


def test_from_who_with_and_without_s(skill):
    from ovos_bus_client.message import Message
    skill.lang = "da-DK"
    skill.book.teach("da", "one", "Vitsen.", who="Sofie")
    skill.handle_tell_from(Message("x", {"who": "sofies"}))
    assert skill.said[-1].endswith("Vitsen.")
    skill.handle_tell_from(Message("x", {"who": "peter"}))
    assert skill.said[-1] == "Jeg har ingen vittighed fra Peter. Lær mig en!"


def test_count(skill):
    skill.lang = "da-DK"
    count, _ = skill.book.count("da")
    skill.handle_count(None)
    assert skill.said[-1] == f"Jeg kan {count} vittigheder. Lær mig en, så bliver det {count + 1}!"


def test_sync_values_are_taken_in(skill):
    from ovos_bus_client.message import Message
    item = {"id": "abc", "lang": "en", "kind": "one", "setup": "Synced.", "t": 5.0}
    skill.handle_sync_values(Message("ovos.sync.get.response", {"values": {"abc": item}},
                                     {"knockknock_sync": skill.skill_id}))
    assert skill.book.family("en")[0]["setup"] == "Synced."
    skill.handle_sync_values(Message("ovos.sync.get.response", {"values": {"x": {"id": "x"}}}, {}))
    assert "x" not in skill.book.items


def test_panel_teach_list_forget(skill):
    from ovos_bus_client.message import Message
    skill.lang = "en-US"
    answers = []
    skill.bus.on("ovos.knockknock.teach.response", lambda m: answers.append(m))
    skill.handle_panel_teach(Message("ovos.knockknock.teach", {"setup": "Q?", "punchline": "A.", "who": "Ann"}))
    rows = []
    skill.bus.on("ovos.knockknock.jokes.response", lambda m: rows.append(m.data["items"]))
    skill.handle_panel_jokes(Message("ovos.knockknock.jokes"))
    assert rows[-1][0]["title"] == "Q?" and rows[-1][0]["who"] == "Ann"
    skill.handle_panel_forget(Message("ovos.knockknock.forget", {"id": rows[-1][0]["id"]}))
    skill.handle_panel_jokes(Message("ovos.knockknock.jokes"))
    assert rows[-1] == []


RIDDLE = {"id": "r", "kind": "riddle", "setup": "What has four legs but can't walk?", "punchline": "A table!",
          "answers": ["table", "a table"]}


def test_riddle_right_second_time(skill):
    skill.lang = "en-US"
    skill.book.pick = lambda *a, **k: RIDDLE
    skill.replies = ["a chair", "is it a table"]
    skill.handle_riddle(None)
    assert skill.said[1] in ("Nope – try again!", "Not quite. One more guess!")
    assert skill.said[-1] == "That's right! A table!"


def test_riddle_given_up(skill):
    skill.lang = "da-DK"
    skill.book.pick = lambda *a, **k: dict(RIDDLE, setup="Hvad har fire ben?", punchline="Et bord!", answers=["bord"])
    skill.replies = ["ved ikke"]
    skill.handle_riddle(None)
    assert skill.said[-1] == "Svaret er: Et bord!"


def test_teach_a_riddle(skill):
    skill.lang = "en-US"
    skill.replies = ["What has a neck but no head?", "a bottle", "Tom"]
    skill.handle_riddle_teach(None)
    riddle = skill.book.items[skill._last[0]]
    assert riddle["kind"] == "riddle" and riddle["answers"] == ["a bottle"] and riddle["who"] == "Tom"


def test_not_funny_and_funny(skill):
    skill.lang = "da-DK"
    joke = skill.book.pool("da")[0]
    skill.book.pick = lambda *a, **k: joke
    skill.replies = ["?"]
    skill.handle_tell(None)
    skill.handle_funny(None)
    assert joke["id"] in skill.book.liked()
    assert skill.said[-1] in ("Tak! Den tager jeg igen en anden gang.", "Godt, du kunne lide den! Den kommer igen.")
    skill.handle_not_funny(None)
    assert skill.said[-1] in ("Øv. Så fortæller jeg den ikke igen.", "Okay, den er ude. Den fortæller jeg ikke igen.")
    assert joke["id"] in [j["id"] for j in skill.book.blocked("da")]
    assert sent(skill, "ovos.sync.set")[-1].data["value"]["blocked"] is True
