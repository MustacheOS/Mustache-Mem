"""Tests for updates of short keys (run: python tests/test_short_keys.py)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mustache_mem.engine import Memory


def live(*writes):
    m = Memory(":memory:")
    for w in writes:
        m.set(*w)
    return m, m.db.execute("SELECT key, value FROM facts WHERE dead=0 ORDER BY id").fetchall()


def test_short_key_update_replaces_the_old_value():
    for key, alias in (("phone number", "mobile phone number"), ("birthday", "birth date")):
        m, f = live((key, "old-111", [alias]), (key, "new-222"))
        assert f == [(key, "new-222")] and m.last_write["how"] == "key", f
        assert [c["value"] for c in m.get("x", [alias])["candidates"]] == ["new-222"]


def test_short_key_first_without_aliases():
    _, f = live(("birthday", "old-111"), ("birthday", "new-222", ["birth date"]))
    assert f == [("birthday", "new-222")]


def test_short_key_with_different_aliases_stays_apart():
    _, f = live(("Rowan", "1111", ["Rowan access code"]), ("Rowan", "2222", ["Rowan alarm code"]))
    assert len(f) == 2


def test_other_short_key_and_generic_key_stay_apart():
    _, f = live(("phone number", "111", ["mobile phone number"]), ("birthday", "222"))
    assert len(f) == 2
    _, f = live(("code", "1111", ["Rowan access code"]), ("code", "2222"))
    assert len(f) == 2


def test_stop_words_make_a_different_key():
    for a, b in ((("phone number", "555", ["mobile phone number"]), ("phone", "iPhone 15")),
                 (("phone", "iPhone 15", ["phone model"]), ("phone number", "555")),
                 (("my birthday", "May 1", ["my birth date"]), ("her birthday", "June 2"))):
        _, f = live(a, b)
        assert f == [a[:2], b[:2]], f


def test_two_old_facts_no_guess():
    _, f = live(("Rowan", "1111", ["Rowan access code"]), ("Rowan", "2222", ["Rowan alarm code"]), ("Rowan", "3333"))
    assert len(f) == 3


def test_short_value_does_not_damage_the_key():
    _, f = live(("notification sound", "on"), ("notification sound", "off"))
    assert f == [("notification sound", "off")]


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("ok", k)
