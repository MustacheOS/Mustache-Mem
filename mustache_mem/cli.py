"""mustache-mem CLI: set, get, forget, and mcp (the stdio MCP server)."""
from __future__ import annotations

import argparse
import json
import os
import sys

DEFAULT_DB = os.path.join(os.path.expanduser("~"), ".mustache_mem.db")


def split_list(s: str) -> list[str]:
    return [x.strip() for x in (s or "").split(",") if x.strip()]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="mustache-mem", description="A standalone memory for any language model.")
    ap.add_argument("--db", default=os.environ.get("MUSTACHE_MEM_DB", DEFAULT_DB),
                    help="the SQLite memory file (env MUSTACHE_MEM_DB; default ~/.mustache_mem.db)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("set", help="store a fact (a write with a known key replaces the old value)")
    s.add_argument("key"); s.add_argument("value")
    s.add_argument("--aliases", default="", help="other names for the same fact, comma separated")
    s.add_argument("--text", default="", help="the source text of the fact (optional)")
    g = sub.add_parser("get", help="find the facts for a question")
    g.add_argument("query"); g.add_argument("--keys", default="", help="candidate keys, comma separated")
    g.add_argument("--top-k", type=int, default=3); g.add_argument("--json", action="store_true")
    f = sub.add_parser("forget", help="delete a fact and its history, by key, alias or fact_id")
    f.add_argument("key_or_fact_id")
    sub.add_parser("mcp", help="run the stdio MCP server (tools: remember, recall, forget)")
    a = ap.parse_args(argv)
    from .engine import Memory, ModelDownloadError
    try:
        if a.cmd == "mcp":
            from .mcp_server import serve
            return serve(a.db)
        return run(a, Memory)
    except ModelDownloadError as e:
        print(f"error: {e}", file=sys.stderr)
        return 3


def run(a, Memory) -> int:
    with Memory(a.db) as m:
        if a.cmd == "set":
            try:
                m.set(a.key, a.value, split_list(a.aliases), a.text or None)
            except ValueError as e:
                print(f"error: {e}", file=sys.stderr)
                return 2
            print(json.dumps(m.last_write))
        elif a.cmd == "get":
            r = m.get(a.query, split_list(a.keys), a.top_k)
            if a.json:
                print(json.dumps(r))
            elif r["status"] == "hit":
                for c in r["candidates"]:
                    print(f'{c["key"]}: {c["value"]}')
            else:
                print("(no memory)")
            return 0 if r["status"] == "hit" else 1
        else:
            ok = m.forget(a.key_or_fact_id)
            print("forgotten" if ok else "not found")
            return 0 if ok else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
