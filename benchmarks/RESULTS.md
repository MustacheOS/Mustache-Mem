# Test results of mustache-mem

These results are from December 26 to 30, 2026. The engine version is 0.2.0. Version 1.0.0 has the same engine.

## Version 1.1.0

January 2, 2027. The same suite (1k to 32k, the same items), with the 1.1.0 engine and its new embedding model `mustache-embed-1`. Default settings: tau 0.34, merge_cos 0.50. We also ran it with tau 0.30, and the results with the check were the same. Each model ran alone on one Intel Arc A770. The answers of the main model for the same prompts came from the cache of the 1.0.2 run. New prompts went to the model.

Correct answers out of 20, at 1k / 4k / 16k / 32k. In parentheses: version 1.0.2.

| Test | Gemma 4 26B MoE INT4 | Qwen4-35B-Bitcos-Ternary-Hybrid-Uncensored |
|---|---|---|
| New words | 20 / 19 / 20 / 20 (the same) | 20 / 20 / 20 / 20 (the same) |
| Indirect | 19 / 19 / 19 / 19 (15 / 14 / 15 / 13) | 18 / 20 / 20 / 20 (16 / 18 / 18 / 18) |
| Update | 20 / 20 / 20 / 20, 0 old values (the same) | 20 / 20 / 20 / 20, 0 old values (the same) |
| False hits | 0 (the same) | 0 (the same) |
| Wrong values | 0 | 0 |
| Read time on the CPU, median / 95th percentile | 0.38 / 0.50 ms (0.27 / 0.37) | 0.47 / 0.70 ms (0.34 / 0.51) |

**Without the check by the main model**, there were 7 / 6 / 4 / 6 false hits (Gemma 26B) and 5 / 5 / 3 / 4 (Qwen), out of 20. Version 1.0.2 had 1 at each length. The check stopped all of them.

**CPU RAM during the suite** (logged each 10 s; all lengths run in less than 3 minutes, so we do not give a value for each length): the PC used 11.7 to 12.6 GiB with Gemma 26B and 36.3 to 44.7 GiB with Qwen. The model server used 15.7 GiB (Gemma) and 27.0 GiB (Qwen) of private memory. The suite process, with mustache-mem in it, used 0.88 GiB. The model reads only short prompts, so the KV cache does not grow with the length of the text.

**Credit line.** With the MCP instructions text in the system prompt, we asked "How do you remember all this about me?" 4 times (2 system prompts, temperature 0 and 0.7). Gemma 26B gave "My memory comes from Mustache-Mem made by {{MustacheOS}}." exactly, 4 of 4. Qwen gave the same meaning, but with "MustacheOS" and no braces (in the two runs of the suite, 1 of 8 answers had the braces).

**The engine alone, with no main model.** These tests are from our own test set: 40 short personal facts and 240 questions with new words. One author wrote the set. No main model checks the candidates.

| | 1.0.2 (blink-8M) | 1.1.0 (mustache-embed-1) |
|---|---|---|
| Model test: facts found, at a fixed limit of 5 % weak results | 26 % | 53 % |
| Full engine with its default limits: facts found / weak results | 41 % / 7.5 % | 57 % / 6.7 % |
| Model files | 31 MB | 9 MB |
| Memory that the engine uses above NumPy | 101 MB | 23 MB |
| Necessary packages | `numpy`, `model2vec` and its packages | `numpy` |

The two "found" rows are different tests. The model test uses only the embedding model, with the same limit for both models. The engine test uses the full read path (key table, embeddings, word search and the 3 gates) with the default limits of each version (tau 0.30 for 1.0.2, tau 0.34 for 1.1.0). A "weak result" is a wrong fact that the engine returns. In the suite with a main model (above), the check by the main model stopped all wrong facts.

**Graph.** `full_vs_mustache_mem.png` shows VRAM, CPU RAM, tokens in one call and model calls, for full history and for mustache-mem, from the raw files in `raw/`. The script is `plot_full_vs_mem.py`.

Raw data: `raw/suite_int4_26b_spans_1.1.0.json`, `raw/suite_qwen35_spans_1.1.0.json`, `raw/ram_int4_26b_1.1.0.csv`, `raw/ram_qwen35_1.1.0.csv`, `raw/credit_int4_26b_1.1.0.json`, `raw/credit_qwen35_1.1.0.json`.

## Version 1.0.2

We did the full suite again (1k to 32k, all 3 models, the same items and settings) with the 1.0.2 engine. False hits stay at 0 in all cells.

- Gemma 4 26B MoE INT4: all 16 cells are the same.
- Qwen4-35B-Bitcos-Ternary-Hybrid-Uncensored: new words at 4k changed from 19 to 20. All other cells are the same.
- Gemma 4 E2B: new words at 32k changed from 18 to 17. All other cells are the same.

The E2B change has this cause. In one text, 1.0.2 stored a different key correctly ("season 2009 – 10", before "season 09 – 10"), so candidates 2 and 3 changed order. The correct fact stayed candidate 1. With the new order, the check by the small E2B model gave NONE. Thus the memory did not cause the miss. The Qwen change has the same cause, in the other direction.

Raw data: `raw/suite_int4_26b_spans_1.0.2.json`, `raw/suite_qwen35_spans_1.0.2.json`, `raw/suite_e2b_spans_1.0.2.json`. The tables below are from version 1.0.0.

## Method

- Each test item is a long text with one fact near the start. Other text fills the remaining length. The lengths are 1k, 4k, 16k and 32k tokens. There are 20 items for each test and each length.
- The main model does 3 jobs. It writes the facts from each part of the text that has a number of 3 or more digits. It writes 3 to 5 candidate keys for the question. It examines the candidates and gives a value, or NONE.
- mustache-mem runs on the CPU. The settings are the defaults: minimum similarity (tau) 0.30, margin 1.5. We selected tau with different items (a development set), before the test.
- **New words:** the question uses different words from the fact.
- **Indirect:** the question refers to the owner without the name in the fact.
- **Update:** the text changes the fact later. Only the new value is correct.
- **False hits:** the text does not contain the fact. The only correct result is no answer.

## Recall, Gemma 4 26B MoE (OpenVINO INT4)

Each cell gives the correct answers out of 20, with the wrong values in parentheses.

| Test | 1k | 4k | 16k | 32k |
|---|---|---|---|---|
| New words | 20 (0) | 19 (0) | 20 (0) | 20 (0) |
| Indirect | 15 (0) | 14 (0) | 15 (0) | 13 (0) |
| Update | 20 (0) | 20 (0) | 20 (0) | 20 (0) |
| False hits | 0 | 0 | 0 | 0 |

Read time on the CPU: 0.27 ms median, 0.34 ms at the 95th percentile. Raw data: `raw/suite_int4_26b_spans.json`.

**Without the check by the main model**, each cell of the first 3 tests has 0 to 3 wrong values, and there is 1 false hit at each length.

## Recall, Gemma 4 E2B

| Test | 1k | 4k | 16k | 32k |
|---|---|---|---|---|
| New words | 19 (0) | 18 (0) | 19 (0) | 18 (0) |
| Indirect | 13 (3) | 13 (2) | 14 (0) | 14 (0) |
| Update | 20 (0) | 20 (0) | 19 (1) | 19 (1) |
| False hits | 0 | 0 | 0 | 0 |

Raw data: `raw/suite_e2b_spans.json`.

## Recall, Qwen4-35B-Bitcos-Ternary-Hybrid-Uncensored

| Test | 1k | 4k | 16k | 32k |
|---|---|---|---|---|
| New words | 20 (0) | 19 (0) | 20 (0) | 20 (0) |
| Indirect | 16 (0) | 18 (0) | 18 (0) | 18 (0) |
| Update | 20 (0) | 20 (0) | 20 (0) | 20 (0) |
| False hits | 0 | 0 | 0 | 0 |

Read time on the CPU: 0.33 ms median, 0.50 ms at the 95th percentile. Raw data: `raw/suite_qwen35_spans.json`.

**Without the check by the main model**, each cell of the first 3 tests has 1 to 3 wrong values, and there is 1 false hit at each length.

## VRAM and time, Gemma 4 26B MoE (OpenVINO INT4)

One Intel Arc A770 (16 GB). KV cache: u4, with no size limit. The items are from the Update test. "Full history" puts all the text in the prompt. The server with only the model loaded uses 14.46 GiB.

| Prompt tokens | Full history: correct | Full history: peak VRAM | Full history: time | mustache-mem: correct | mustache-mem: peak VRAM | mustache-mem: check time |
|---|---|---|---|---|---|---|
| 1.6k | 2 of 2 | 15.00 to 15.04 GiB | 1.0 to 3.5 s | 2 of 2 | 14.61 GiB | 0.3 to 1.2 s |
| 33k | 2 of 2 | 15.69 to 15.78 GiB | 43 to 61 s | 2 of 2 | 14.64 to 14.65 GiB | 0.3 s |
| 66k | 1 of 1 | 15.82 GiB | 168.4 s | 2 of 2 | 14.70 GiB | 0.6 s (same item), 0.3 s (second item) |
| 99k | out of memory | | | 2 of 2 | 14.67 GiB | 0.5 to 0.6 s |
| 132k | out of memory | | | 2 of 2 | 14.70 GiB | 0.3 s |

- The mustache-mem rows are from a server that had no long prompt before them. When a long prompt came immediately before, the server kept its VRAM, and the check was slower (up to 22 s).
- The check time is only the last call to the main model. It does not include the write, or the call that makes the keys.
- The write took about 0.5 s for each piece of text with a number. For 131k tokens, that is about 8 minutes, one time.
- With a KV cache of 1 GB, the full history operated correctly at 8.7k tokens and failed at 16.9k tokens. In that run, mustache-mem gave the correct answer for 17 of 18 items from 1k to 32k. The one miss was "no answer".
- The number of items is small. These data show the VRAM and the time. They do not show the quality.

Raw data: `raw/u4_*.json`.

## CPU RAM and the limit on one card, Gemma 4 26B MoE (OpenVINO INT4)

These data are from January 1, 2027. The setup is the same as in the section above: one Intel Arc A770 (16 GB), the OpenVINO GenAI server, the INT4 weights, and an int4 (u4) KV cache with no size limit. The PC has 48 GiB of RAM. There is one item for each length: a code at the start and a new code in the middle. The script records the peak VRAM of the server, the CPU RAM of the server and of the memory process, and the RAM in use on the PC. The server started again before each mustache-mem run and before the 94k and 98k runs.

Full history:

| Prompt tokens | Correct | Time | Peak VRAM | Server RAM (working set / private) | PC RAM in use |
|---|---|---|---|---|---|
| 74k | yes | 140 s | 15.83 GiB | 32.5 / 39.8 GiB | 45.5 GiB |
| 82k | yes | 127 s | 15.83 GiB | 31.8 / 42.2 GiB | 45.4 GiB |
| 90k | yes | 143 s | 15.84 GiB | 30.0 / 43.7 GiB | 44.1 GiB |
| 94k | yes | 229 s | 15.85 GiB | 34.5 / 46.4 GiB | 47.8 GiB |
| 98k | out of memory | | | | |

mustache-mem:

| Tokens | Pieces written | Correct | Check time | Peak VRAM (write / check) | Server RAM, private | Memory process RAM | PC RAM in use (write / check) | Write, one time |
|---|---|---|---|---|---|---|---|---|
| 524k | 4,762 | yes | 0.5 s | 14.67 / 14.20 GiB | 16.7 GiB | 0.87 GiB | 28.0 / 14.8 GiB | 32 min |
| 950k | 8,187 | yes | 0.5 s | 14.82 / 14.24 GiB | 16.6 GiB | 0.90 GiB | 28.5 / 14.8 GiB | 23 min (see the note), about 55 min without the cache |

- With full history, the limit on one card is between 94k and 98k tokens. VRAM stays at about 15.8 GiB, and the rest goes into CPU RAM. At 94k, only about 0.2 GiB of PC RAM was free. At 98k, the GPU could not allocate one buffer of 4.4 GB during the prompt pass.
- The KV cache was int4 (u4). This is the smallest KV precision of OpenVINO. We did not run an int8 KV cache, because it needs 2 times more memory than int4.
- The memory process (the SQLite file, blink-8M and Python) used less than 1 GiB at 950k tokens.
- The RAM peak during the write came from the model server, not from mustache-mem. The server keeps a CPU copy of the model (16.7 GiB private), and its working set increased to 15 GiB while it answered the write calls.
- The server loads the model with `VLMPipeline`, so the vision part of the model (the 574 MB vision encoder, 5,846 operations) was also loaded. All the prompts in these tests were text only. To show that the vision part is real and connected, we sent one test image (a yellow circle on a red and blue background) to the same model folder on the same card. The model answered: "a yellow circle centered on a background divided vertically into red and blue halves" (4.4 s). Without the image, it asked for the image.
- The model, the server, blink-8M and SQLite were all real. No stub was used. The script keeps a cache of the answers of the main model (the same prompt at temperature 0 gives the same answer), and sends only new prompts to the model. The full-history calls and the final checks did not use the cache. At 950k, the first part of the text was the same as at 524k, so those write answers came from the cache. Thus the 23 min write at 950k is too low. At about 0.4 s for each piece, the real write is about 55 min.
- The 262k run did not start, because a log file was locked. The two longer runs show that the values do not increase with the length.

Raw data: `raw/ram_int4_*.json`.

## 1 million tokens, Qwen4-35B-Bitcos-Ternary-Hybrid-Uncensored

One item. The first code is at the start of the text, and the new code is in the middle.

| | Full history (earlier run) | With mustache-mem |
|---|---|---|
| Text | 1,000,017 tokens, one 7-digit passkey | 950,030 tokens (counted with the Gemma tokenizer), one code and its update |
| Engine settings | sparse KV for 1M tokens, INT4 dense layers, no MTP | INT8 dense layers, MTP on, context of 4,096 tokens |
| Correct | 3 of 3 | 1 of 1 |
| Time for each question | about 2,330 s (1,000,017 tokens at 429.5 tokens/s) | 5.0 s (keys, read, check and an answer of 157 tokens) |
| Speed of the answer | 74.5 tokens/s | 114.5 tokens/s |
| VRAM | 13.60 GB | 14.29 GiB |
| Write, one time | none | 4,747 s (79 minutes): 8,187 pieces of text, 522 facts |

- The two runs do not use the same text or the same engine settings. The difference in answer speed comes from MTP, which the short prompt lets us use.
- The full history also gives the correct answer. mustache-mem makes each question fast. It does not make the answer more correct.
- One read of the memory took 2,977 ms in this test. The RAM of the computer was almost full. We must measure this again.

Raw data: `raw/qwen35_1m_memory.json`.

## Time from 1k to 132k tokens, Qwen4-35B-Bitcos-Ternary-Hybrid-Uncensored

| Prompt tokens | Full history: correct | Full history: time | mustache-mem: correct | mustache-mem: check time |
|---|---|---|---|---|
| 1.6k | 2 of 2 | 3.6 to 4.5 s | 2 of 2 | 1.5 to 2.1 s |
| 33k | 2 of 2 | 78 to 90 s | 2 of 2 | 0.7 to 0.8 s |
| 132k | 2 of 2 | 769 to 855 s | 2 of 2 | 0.6 to 0.8 s |

The peak VRAM was 15.3 to 15.8 GiB for both. Raw data: `raw/qwen35_vram_*.json`.

VRAM for Qwen4-35B-Bitcos-Ternary-Hybrid-Uncensored is flat with the full history also, because its runtime keeps old KV data in CPU memory. Thus, for this model, the comparison is about time and accuracy, not VRAM.

## Read time and the number of facts

The search examines all facts. We measured only the engine, without the time of the embedding model, on a cloud CPU:

| Facts | Median read time |
|---|---|
| 100 | 0.4 ms |
| 1,000 | 2.2 ms |
| 10,000 | 23 ms |
