# Changelog

## 1.0.2 (2027-01-01)

- Correction: an update of a fact with a short key ("phone number", "birthday") now replaces the old value, also if the old fact has longer aliases and the new write has none. Before, the two values stayed, and an alias could return the old value. `how` is `key` for this update.
- Correction: a short value does not damage the key. Before, "notification sound" with the value "on" became "notificati sound", and the next update did not find it.
- Limit: if the old fact and the new write have the same short key and different longer aliases, the two facts stay, because they can be different facts. Use a key with the owner and the attribute ("Anna phone number").
- This version does not repair files that already have the two values. To repair a fact, use `forget` with each `fact_id`, then store the fact again.
- New tests: `tests/test_short_keys.py`.
- Benchmark suite again, 1k to 32k, with the 1.0.2 engine: 0 false hits with all 3 models. See "Version 1.0.2" in `benchmarks/RESULTS.md`.

## 1.0.1 (2026-12-31)

- The package includes the blink-8M embedding model (MIT License, from minishlab/blink-8M on Hugging Face). mustache-mem does not download a model on the first run, and it works with no network connection.
- If the model cannot be loaded, `set` and `get` show one line: "Couldn't download the blink-8M model from Hugging Face. Check your connection and run again." The exit code is 3. Before, `set` showed a long traceback. The MCP tools return the same text as a tool error.
- New tests: `tests/test_offline.py`.

## 1.0.0 (2026-12-31)

- First public release on PyPI and GitHub.
- SQLite memory file, CLI (`set`, `get`, `forget`), and an MCP server with 3 tools (`remember`, `recall`, `forget`).
- Hybrid read: exact key and alias lookup, then blink-8M dense search and FTS5 BM25, fused with RRF, with 3 gates.
- Strict update merge with tombstones. A replaced value is not read again.
- Benchmarks with Gemma 4 E2B, Gemma 4 26B MoE INT4 and Qwen4-35B-Bitcos-Ternary-Hybrid-Uncensored, 1k to 1M tokens. See `benchmarks/RESULTS.md`.
