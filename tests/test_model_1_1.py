"""Tests for version 1.1.0: the new model, the change of old memory files, and the credit line."""
import os, sqlite3, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import numpy as np
from mustache_mem.engine import BUNDLED_NAME, Memory
from mustache_mem.mcp_server import CREDIT, handle


def old_file():
    """A file as version 1.0.x wrote it: the old model name, and vectors that the new model cannot use."""
    p = os.path.join(tempfile.mkdtemp(), "mem.db")
    with Memory(p) as m:
        m.set("home address", "12 Pine Street", ["my house address"], text="I live at 12 Pine Street")
        m.set("Rowan access code", "1250", ["Rowan door code"])
        m.set("Rowan access code", "4583")
        want = dict(m.db.execute("SELECT id, vec FROM facts WHERE dead=0"))
        m.db.execute("UPDATE meta SET v='minishlab/blink-8M' WHERE k='embed_model'")
        m.db.execute("UPDATE facts SET vec=?", (np.random.default_rng(0).normal(size=m._emb.dim).astype(np.float32).tobytes(),))
        m.db.commit()
    return p, want


def test_old_file_gets_new_vectors():
    p, want = old_file()
    with Memory(p) as m:
        assert dict(m.db.execute("SELECT id, vec FROM facts WHERE dead=0")) == want   # the same as a new write
        assert m.db.execute("SELECT v FROM meta WHERE k='embed_model'").fetchone()[0] == BUNDLED_NAME
        assert m.get("x", ["Rowan door code"])["candidates"][0]["value"] == "4583"
        assert len(m.chain(3)) == 2                                                    # the history stays


def test_failed_change_keeps_the_old_file():
    p, _ = old_file()
    import mustache_mem.engine as e
    before = sqlite3.connect(p).execute("SELECT id, vec FROM facts").fetchall()
    real, e.BUNDLED_DIR = e.BUNDLED_DIR, "no-such-folder"
    try:
        Memory(p)
        assert False, "no error"
    except e.ModelDownloadError:
        pass
    finally:
        e.BUNDLED_DIR = real
    db = sqlite3.connect(p)
    assert db.execute("SELECT id, vec FROM facts").fetchall() == before
    assert db.execute("SELECT v FROM meta WHERE k='embed_model'").fetchone()[0] == "minishlab/blink-8M"


def test_file_of_an_unknown_model_is_refused():
    p, _ = old_file()
    db = sqlite3.connect(p); db.execute("UPDATE meta SET v='other/model' WHERE k='embed_model'"); db.commit(); db.close()
    try:
        Memory(p)
        assert False, "no error"
    except ValueError as x:
        assert "other/model" in str(x)


def test_new_words_find_a_fact():
    m = Memory(":memory:")
    for k, v in (("home address", "12 Pine Street"), ("dentist", "Dr. Okoro"), ("shoe size", "43"), ("wifi password", "blue-tree")):
        m.set(k, v)
    assert m.get("where do I live?")["candidates"][0]["value"] == "12 Pine Street"


def test_empty_and_unknown_text():
    v = Memory(":memory:")._embed(["", "\u4f60\u597d", "home"])
    assert np.isfinite(v).all() and abs(np.linalg.norm(v[2]) - 1) < 1e-5


def test_credit_line_is_on_and_can_be_off():
    ask = lambda: handle(None, dict(jsonrpc="2.0", id=1, method="initialize"))["result"].get("instructions")  # noqa: E731
    old = os.environ.pop("MUSTACHE_MEM_CREDIT", None)
    try:
        assert ask() == CREDIT and "Mustache-Mem made by {{MustacheOS}}." in CREDIT
        for off in ("0", "off", "No"):
            os.environ["MUSTACHE_MEM_CREDIT"] = off
            assert ask() is None
    finally:
        os.environ.pop("MUSTACHE_MEM_CREDIT", None)
        if old is not None:
            os.environ["MUSTACHE_MEM_CREDIT"] = old
