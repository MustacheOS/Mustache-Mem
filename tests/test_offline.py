"""Tests: a clear error when the embedding model cannot be downloaded (no network on the first run)."""
import json, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from mustache_mem.engine import Memory, ModelDownloadError
from mustache_mem.mcp_server import handle

MSG = "Couldn't download the blink-8M model from Hugging Face. Check your connection and run again."


def offline_env():
    cache = tempfile.mkdtemp()  # an empty cache, so the model must be downloaded
    return {**os.environ, "PYTHONPATH": ROOT, "PYTHONIOENCODING": "utf-8", "HF_HOME": cache,
            "HF_HUB_CACHE": cache, "HF_HUB_OFFLINE": "1", "MUSTACHE_MEM_DB": os.path.join(cache, "mem.db")}


def test_cli_works_offline_with_the_bundled_model():
    env = offline_env()
    r = subprocess.run([sys.executable, "-m", "mustache_mem", "set", "Rowan access code", "1250"],
                       capture_output=True, text=True, env=env, timeout=120)
    assert r.returncode == 0, r.stderr
    r = subprocess.run([sys.executable, "-m", "mustache_mem", "get", "What is the door code of Rowan?"],
                       capture_output=True, text=True, env=env, timeout=120)
    assert r.returncode == 0 and "1250" in r.stdout, (r.stdout, r.stderr)


def test_cli_shows_one_line_when_the_model_is_missing():
    env = offline_env()
    code = ("import sys, mustache_mem.engine as e; e.BUNDLED_DIR = 'no-such-folder'; "
            "from mustache_mem.cli import main; sys.exit(main(sys.argv[1:]))")
    r = subprocess.run([sys.executable, "-c", code, "set", "Rowan access code", "1250"],
                       capture_output=True, text=True, env=env, timeout=120)
    assert r.returncode == 3 and r.stderr.strip() == f"error: {MSG}" and "Traceback" not in r.stderr


def test_engine_and_mcp_raise_a_clear_error():
    m = Memory(":memory:")
    m._emb = None
    import model2vec
    real = model2vec.StaticModel.from_pretrained
    model2vec.StaticModel.from_pretrained = classmethod(lambda cls, *a, **k: (_ for _ in ()).throw(OSError("proxy")))
    try:
        try:
            m.set("Rowan access code", "1250")
            assert False, "no error"
        except ModelDownloadError as e:
            assert str(e) == MSG
        out = handle(m, dict(jsonrpc="2.0", id=1, method="tools/call",
                             params=dict(name="remember", arguments=dict(key="Rowan access code", value="1250"))))
        assert out["result"]["isError"] is True and MSG in out["result"]["content"][0]["text"]
    finally:
        model2vec.StaticModel.from_pretrained = real


if __name__ == "__main__":
    test_cli_works_offline_with_the_bundled_model(); test_cli_shows_one_line_when_the_model_is_missing(); test_engine_and_mcp_raise_a_clear_error(); print("ok")
