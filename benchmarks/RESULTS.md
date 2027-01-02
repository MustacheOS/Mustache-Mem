# Test results of mustache-mem

These results are from December 26 to 30, 2026. The engine version is 0.2.0. Version 1.0.0 has the same engine.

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
