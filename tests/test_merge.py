"""Tests for the strict update merge (run: python tests/test_merge.py)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mustache_mem.engine import Memory, spans


def mem():
    return Memory(":memory:", tau=0.3)


def test_update_merges_and_tombstones():
    m = mem()
    a = m.set("Rowan access code", "1250", ["Rowan entry code", "Rowan door code"], text="The access code for Rowan is 1250.")
    b = m.set("IWGP Heavyweight Championship Update", "4583", ["McMahon", "Paul Heyman"],
              text="Paul Heyman The Freak Update: the access code for Rowan was changed to 4583.")
    assert m.last_write["how"] == "merge" and m.last_write["replaced"] == a and b != a
    assert m.db.execute("SELECT dead, replaced_by FROM facts WHERE id=?", (a,)).fetchone() == (1, b)
    for al in ("access code rowan", "code entry rowan", "code door rowan"):
        assert m.db.execute("SELECT fact_id FROM aliases WHERE alias=?", (al,)).fetchone()[0] == b
    vals = [c["value"] for c in m.get("Which number opens the door of Rowan now?", ["Rowan door code"])["candidates"]]
    assert "1250" not in vals and vals[0] == "4583"
    r = m.get("old access code of Rowan", ["Rowan access code"])
    assert all(c["value"] != "1250" for c in r["candidates"])
    assert m.chain(b) == [b, a]


def test_ip_and_pin_stay_apart():
    m = mem()
    a = m.set("Briselle server IP", "10.0.0.5", ["Briselle server address"], text="The Briselle server IP is 10.0.0.5.")
    b = m.set("Briselle door PIN", "1234", ["Briselle door code"], text="The Briselle door PIN is 1234.")
    assert m.last_write["how"] is None and a != b
    assert m.db.execute("SELECT count(*) FROM facts WHERE dead=0").fetchone()[0] == 2


def test_same_attribute_other_owner_stays_apart():
    m = mem()
    m.set("Rowan access code", "1250", text="The access code for Rowan is 1250.")
    m.set("Davina access code", "7777", text="The access code for Davina is 7777.")
    assert m.db.execute("SELECT count(*) FROM facts WHERE dead=0").fetchone()[0] == 2


def test_alarm_code_does_not_replace_access_code():
    m = mem()
    m.set("Rowan access code", "1250", text="The access code for Rowan is 1250.")
    m.set("Rowan alarm code", "9911", text="The alarm code for Rowan is 9911.")
    assert m.db.execute("SELECT count(*) FROM facts WHERE dead=0").fetchone()[0] == 2


def test_ambiguous_update_does_not_merge():
    m = mem()
    m.set("Rowan access code", "1250", text="The access code for Rowan is 1250.")
    m.set("Rowan access code backup", "3333", text="The backup access code for Rowan is 3333.")
    n0 = m.db.execute("SELECT count(*) FROM facts WHERE dead=0").fetchone()[0]
    m.set("New value", "4444", text="Update: the backup access code for Rowan was changed to 4444.")
    assert m.last_write["how"] is None   # 2 old keys fit: no guess
    assert m.db.execute("SELECT count(*) FROM facts WHERE dead=0").fetchone()[0] == n0 + 1


def test_alias_overwrite_tombstones():
    m = mem()
    a = m.set("briselle door code", "0000", ["briselle front door"])
    b = m.set("briselle front door", "1111")
    assert m.last_write["how"] == "alias" and m.last_write["replaced"] == a
    assert m.get("x", ["briselle door code"])["candidates"][0]["value"] == "1111"


def test_forget_removes_history():
    m = mem()
    m.set("Rowan access code", "1250", text="The access code for Rowan is 1250.")
    m.set("Rowan access code", "4583", text="The access code for Rowan is 4583.")
    assert m.forget("Rowan access code")
    assert m.db.execute("SELECT count(*) FROM facts").fetchone()[0] == 0


def test_spans_cut_long_sentence():
    long = " ".join(["word"] * 60) + " Update: the access code for Garrick was changed to 8342 " + " ".join(["more"] * 60)
    sp = spans(long)
    assert len(sp) == 1 and "8342" in sp[0] and len(sp[0].split()) <= 31


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("ok", k)
