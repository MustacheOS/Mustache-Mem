"""Tests: the SQLite file keeps the memory, the CLI (set, get, forget) and the 3-tool MCP server.
Run: python tests/test_store.py"""
import json, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from mustache_mem.engine import Memory

ENV = {**os.environ, "PYTHONPATH": ROOT, "PYTHONIOENCODING": "utf-8"}


def tmpdb():
    d = tempfile.mkdtemp()
    return os.path.join(d, "mem.db")


def test_file_keeps_memory_after_close():
    p = tmpdb()
    with Memory(p) as m:
        a = m.set("Rowan access code", "1250", ["Rowan door code", "Rowan entry code"])
    with Memory(p) as m:                        # a new process would see the same file
        r = m.get("door code of Rowan", ["Rowan door code"])
        assert r["status"] == "hit" and r["candidates"][0]["value"] == "1250"
        b = m.set("Rowan access code", "4583")  # update after a restart: tombstone and move the aliases
        assert m.last_write == dict(fact_id=b, replaced=a, how="alias")
    with Memory(p) as m:
        assert m.get("x", ["Rowan entry code"])["candidates"][0]["value"] == "4583"
        assert m.chain(b) == [b, a]
        assert m.db.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_embedding_model_is_checked():
    p = tmpdb()
    Memory(p).close()
    try:
        Memory(p, embed_model="some/other-model")
    except ValueError as e:
        assert "embedding model" in str(e)
    else:
        raise AssertionError("a different embedding model must be refused")


def test_value_in_key_is_dropped():
    # INT4 26B wrote "Garrick access code 5678" for the update. That key must still replace the old fact.
    m = Memory(":memory:", tau=0.3)
    a = m.set("Garrick access code", "2345", ["Garrick door code"], text="The access code for Garrick is 2345.")
    b = m.set("Garrick access code 5678", "5678", ["Garrick door code 5678"],
              text="Update: the access code for Garrick was changed to 5678.")
    assert m.last_write["replaced"] == a
    live = [(f["key"], f["value"]) for f in json.loads(m.dump())]
    assert live == [("Garrick access code", "5678")], live
    m.set("Briselle access code 9930.14", "9930.14", [])
    assert json.loads(m.dump())[-1]["key"] == "Briselle access code"


def test_mcp_batch_array_does_not_stop_the_server():
    msgs = [[dict(jsonrpc="2.0", id=1, method="ping")], dict(jsonrpc="2.0", id=2, method="ping")]
    r = subprocess.run([sys.executable, "-m", "mustache_mem", "--db", tmpdb(), "mcp"], input="\n".join(map(json.dumps, msgs)) + "\n",
                       capture_output=True, text=True, env=ENV, encoding="utf-8", timeout=300)
    out = [json.loads(x) for x in r.stdout.splitlines()]
    assert out[0]["error"]["code"] == -32600 and out[1] == dict(jsonrpc="2.0", id=2, result={}), r.stdout + r.stderr


def cli(p, *args):
    return subprocess.run([sys.executable, "-m", "mustache_mem", "--db", p, *args], capture_output=True, text=True,
                          env=ENV, encoding="utf-8")


def test_cli_set_get_forget():
    p = tmpdb()
    r = cli(p, "set", "Briselle access code", "4821", "--aliases", "Briselle door code,Briselle entry pin")
    assert r.returncode == 0, r.stderr
    w = json.loads(r.stdout)
    assert w["how"] is None and w["replaced"] is None
    r = cli(p, "get", "Which digits open the door of Briselle?", "--keys", "Briselle door code")
    assert r.returncode == 0 and "4821" in r.stdout
    r = cli(p, "get", "x", "--keys", "Briselle entry pin", "--json")
    assert json.loads(r.stdout)["path"] == "alias"
    r = cli(p, "set", "Briselle door code", "7000")
    assert json.loads(r.stdout)["how"] == "alias"
    assert "7000" in cli(p, "get", "x", "--keys", "Briselle access code").stdout
    assert cli(p, "forget", "Briselle entry pin").stdout.strip() == "forgotten"
    r = cli(p, "get", "x", "--keys", "Briselle access code")
    assert r.returncode == 1 and "(no memory)" in r.stdout
    assert cli(p, "forget", "Briselle entry pin").returncode == 1
    assert cli(p, "set", "Briselle code", " ").returncode == 2


def test_mcp_three_tools():
    p = tmpdb()
    msgs = [
        dict(jsonrpc="2.0", id=1, method="initialize", params=dict(protocolVersion="2025-06-18", capabilities={},
                                                                     clientInfo=dict(name="t", version="0"))),
        dict(jsonrpc="2.0", method="notifications/initialized"),
        dict(jsonrpc="2.0", id=2, method="tools/list"),
        dict(jsonrpc="2.0", id=3, method="tools/call", params=dict(name="remember", arguments=dict(
            key="Hollis vault PIN", value="0076", aliases=["Hollis safe code", "Hollis vault code"]))),
        dict(jsonrpc="2.0", id=4, method="tools/call", params=dict(name="recall", arguments=dict(
            query="What is the PIN of the Hollis vault?", keys=["Hollis vault code"]))),
        dict(jsonrpc="2.0", id=5, method="tools/call", params=dict(name="forget", arguments=dict(key_or_fact_id="Hollis safe code"))),
        dict(jsonrpc="2.0", id=6, method="tools/call", params=dict(name="recall", arguments=dict(
            query="x", keys=["Hollis vault code"]))),
        dict(jsonrpc="2.0", id=7, method="tools/call", params=dict(name="remember", arguments=dict(key="Hollis"))),
        dict(jsonrpc="2.0", id=8, method="tools/call", params=dict(name="nope", arguments={})),
    ]
    r = subprocess.run([sys.executable, "-m", "mustache_mem", "--db", p, "mcp"], input="\n".join(map(json.dumps, msgs)) + "\n",
                       capture_output=True, text=True, env=ENV, encoding="utf-8", timeout=300)
    out = {x["id"]: x for x in map(json.loads, r.stdout.splitlines())}
    assert sorted(out) == [1, 2, 3, 4, 5, 6, 7, 8], r.stdout + r.stderr   # no answer to the notification
    assert out[1]["result"]["serverInfo"]["name"] == "mustache-mem"
    assert [t["name"] for t in out[2]["result"]["tools"]] == ["remember", "recall", "forget"]
    assert out[3]["result"]["isError"] is False
    rec = out[4]["result"]["structuredContent"]
    assert rec["status"] == "hit" and rec["candidates"][0]["value"] == "0076"
    assert out[5]["result"]["structuredContent"] == {"forgotten": True}
    assert out[6]["result"]["structuredContent"]["status"] == "abstain"
    assert out[7]["result"]["isError"] is True                # missing value: a tool error
    assert out[8]["error"]["code"] == -32602


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f(); print("ok", k)
