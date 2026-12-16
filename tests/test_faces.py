"""The face plays along: at the door, at the punchline - and not for every line."""
import pytest

from ovos_skill_knockknock import FACE

RIDDLE = {"id": "r", "kind": "riddle", "setup": "What has four legs but can't walk?", "punchline": "A table!",
          "answers": ["a table", "table"]}


@pytest.fixture
def timeline(skill):
    """What happened, in order: ("say", line) and ("face", name)."""
    log = []
    say, ask = skill.speak, skill.get_response
    skill.speak = lambda text, *a, **k: (log.append(("say", text)), say(text))
    skill.get_response = lambda dialog="", *a, **k: (log.append(("say", dialog)), ask(dialog))[1]
    original = skill.bus.emit

    def emit(message):
        if message.msg_type == FACE:
            log.append(("face", message.data["name"]))
            assert 1 <= message.data["seconds"] <= 4          # a moment, never the whole skill
        return original(message)
    skill.bus.emit = emit
    return log


def faces(log):
    return [x for k, x in log if k == "face"]


def test_knock_knock_looks_at_the_door_then_laughs(skill, timeline):
    skill.replies = ["who's there", "lettuce who"]
    joke = skill.book.pool("en", kind="knock")[0]
    skill.book.pick = lambda *a, **k: joke
    skill.handle_tell_knock(None)
    assert faces(timeline) == ["look-left", "skeptical", "laughing"]
    # each one just before its line: the door before "Knock knock!", the laugh with the punchline
    assert timeline[timeline.index(("face", "look-left")) + 1] == ("say", "Knock knock!")
    assert timeline[-2:] == [("face", "laughing"), ("say", joke["punchline"])]


def test_stopping_halfway_has_no_punchline_face(skill, timeline):
    skill.replies = ["stop"]
    skill.book.pick = lambda *a, **k: skill.book.pool("en", kind="knock")[0]
    skill.handle_tell_knock(None)
    assert faces(timeline) == ["look-left"]


def test_a_riddle_ponders_and_is_proud_when_you_guess(skill, timeline):
    skill.book.pick = lambda *a, **k: RIDDLE
    skill.replies = ["a chair", "a table"]
    skill.handle_riddle(None)
    assert faces(timeline) == ["pondering", "proud"]


def test_a_riddle_given_up_is_laughed_at(skill, timeline):
    skill.book.pick = lambda *a, **k: RIDDLE
    skill.replies = ["I don't know"]
    skill.handle_riddle(None)
    assert faces(timeline) == ["pondering", "laughing"]


def test_a_nerd_joke_is_crazy(skill, timeline):
    skill.book.pick = lambda *a, **k: {"id": "n", "kind": "one", "topic": "nerd", "setup": "There are 10 kinds."}
    skill.handle_tell_nerd(None)
    assert faces(timeline) == ["crazy"]


def test_emkay_gives_up_on_your_riddle_then_laughs(skill, timeline):
    skill.replies = ["what has keys but no locks", "a piano", "nobody"]
    skill.handle_riddle_teach(None)
    assert faces(timeline) == ["confused", "laughing"]


def test_someone_tells_a_joke_and_it_laughs(skill, timeline):
    skill.lang = "da-DK"
    skill.replies = ["Ost", "ost og kiks", "no"]
    skill.handle_knock(None)
    assert faces(timeline) == ["laughing"]


def test_not_funny_is_shy_and_funny_is_happy(skill, timeline):
    skill.book.pick = lambda *a, **k: {"id": "j", "kind": "one", "setup": "A joke."}
    skill.handle_tell(None)
    skill.handle_not_funny(None)
    assert faces(timeline)[-1] == "shy"
    skill.handle_tell(None)
    skill.handle_funny(None)
    assert faces(timeline)[-1] == "happy"


def test_counting_and_forgetting_have_no_face(skill, timeline):
    skill.handle_count(None)
    skill.handle_forget(None)
    assert faces(timeline) == []
