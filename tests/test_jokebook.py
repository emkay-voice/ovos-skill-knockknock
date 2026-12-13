"""The joke book: bundled jokes, the family's, picking, forgetting, sharing."""
import datetime
import json

from ovos_skill_knockknock.jokebook import Jokebook, bundled, in_season, normalize


def test_every_language_has_jokes_and_every_joke_is_whole():
    from conftest import ROOT
    for path in (ROOT / "jokes").glob("*.json"):
        jokes = json.loads(path.read_text(encoding="utf-8"))["jokes"]
        assert jokes, path
        ids = [j["id"] for j in jokes]
        assert len(ids) == len(set(ids)), path
        for j in jokes:
            assert j["kind"] in ("one", "two", "knock", "riddle"), j
            if j["kind"] == "riddle":
                assert j["setup"].endswith("?") and j["punchline"] and j["answers"], j
                # the answer said aloud is one the riddle takes as right
                said = f" {normalize(j['punchline'])} "
                assert any(f" {normalize(a)} " in said for a in j["answers"]), j
            if j["kind"] == "knock":
                assert j["name"] and j["punchline"], j
            else:
                assert j["setup"], j
            if j["kind"] == "two":
                assert j["punchline"], j
            assert j.get("topic") in (None, "nerd", "christmas", "spooky"), j


def test_teach_and_count(book):
    before, family = book.count("da-DK")
    assert family == 0
    item = book.teach("da-DK", "knock", name="Ost", punchline="Ost og kiks!", who="Sofie")
    assert item["lang"] == "da" and item["who"] == "Sofie"
    assert book.count("da-DK") == (before + 1, 1)
    # the same joke again is not kept twice
    assert book.teach("da", "knock", name="ost", punchline="Ost og kiks") ["id"] == item["id"]
    assert len(book.family("da")) == 1


def test_forget_taught_and_block_bundled(book):
    item = book.teach("en", "two", "Why?", "Because.")
    assert book.forget(item["id"])["deleted"]
    assert book.family("en") == []
    first = bundled("en")[0]
    blocked = book.forget(first["id"])
    assert blocked == {"id": f"x-{first['id']}", "blocked": True, "t": blocked["t"]}
    assert first["id"] not in [j["id"] for j in book.pool("en", kind=first["kind"])]
    assert [j["id"] for j in book.blocked("en")] == [first["id"]]
    assert book.unblock(first["id"])["blocked"] is False
    assert book.blocked("en") == []
    assert book.forget("no-such-joke") is None


def test_pick_does_not_repeat_soon(book):
    pool = book.pool("da")
    told = [book.pick("da")["id"] for _ in range(int(len(pool) * 0.6))]
    assert len(set(told)) == len(told)


def test_nerd_only_on_request_and_seasons(book):
    summer = datetime.date(2026, 7, 1)
    december = datetime.date(2026, 12, 13)
    assert all(not j.get("topic") for j in book.pool("en", today=summer))
    assert all(j.get("topic") == "nerd" for j in book.pool("en", topic="nerd"))
    assert any(j.get("topic") == "nerd" for j in book.pool("en", today=summer, also=("nerd",)))
    assert any(j.get("topic") == "christmas" for j in book.pool("en", today=december))
    assert in_season("spooky", datetime.date(2026, 10, 31)) and not in_season("spooky", summer)


def test_from_who(book):
    book.teach("da", "one", "En vits.", who="Sofie")
    assert book.pick("da", who="sofie")["setup"] == "En vits."
    assert book.pick("da", who="Peter") is None


def test_kept_on_disk(tmp_path):
    book = Jokebook(tmp_path)
    book.teach("en", "one", "A joke.", who="Ann")
    again = Jokebook(tmp_path)
    assert again.family("en")[0]["setup"] == "A joke."


def test_merge_newest_wins(book):
    item = book.teach("en", "one", "Old.")
    newer = dict(item, setup="New.", t=item["t"] + 10)
    assert book.merge({item["id"]: newer, "bad": {"id": "other"}})
    assert book.family("en")[0]["setup"] == "New."
    assert not book.merge({item["id"]: dict(item, setup="Older.")})


def test_export_and_import(book, tmp_path):
    book.teach("en", "two", "Why?", "Because.", who="Ann")
    data = book.export()
    other = Jokebook(tmp_path / "other")
    taken = other.import_file(json.loads(json.dumps(data)))
    assert len(taken) == 1 and other.family("en")[0]["who"] == "Ann"


def test_riddles_only_when_asked_for(book):
    book.teach("en", "riddle", "What has keys?", "A piano!", answers=["piano"])
    assert all(j["kind"] != "riddle" for j in book.pool("en"))
    assert any(j["setup"] == "What has keys?" for j in book.pool("en", kind="riddle"))


def test_liked_jokes(book):
    first = book.pool("en")[0]
    book.like(first["id"])
    assert first["id"] in book.liked()
