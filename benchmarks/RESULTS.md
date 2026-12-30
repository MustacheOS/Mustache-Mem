# Test results of mustache-mem

These results are from December 26 to 30, 2026. The engine version is 0.2.0.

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
| New words | 19 (0) | 18 (0) | 19 (0) | 17 (0) |
| Indirect | 13 (3) | 13 (2) | 14 (0) | 14 (0) |
| Update | 20 (0) | 20 (0) | 19 (1) | 19 (1) |
| False hits | 0 | 0 | 0 | 0 |

Raw data: `raw/suite_e2b_spans.json`.

## Recall, Qwen4 35B BITCOS

Update: 20 of 20 at 1k, 4k, 16k and 32k. No wrong values. No false hits.

[PLACEHOLDER: the full table and the raw data.]

## VRAM and time, Gemma 4 26B MoE (OpenVINO INT4)

One Intel Arc A770 (16 GB). KV cache: u4, with no size limit. The items are from the Update test. "Full history" puts all the text in the prompt. The server with only the model loaded uses 14.46 GiB.

| Prompt tokens | Full history: correct | Full history: peak VRAM | Full history: time | mustache-mem: correct | mustache-mem: peak VRAM | mustache-mem: check time |
|---|---|---|---|---|---|---|
| 1.6k | 2 of 2 | 15.00 to 15.04 GiB | 1.0 to 3.5 s | 2 of 2 | 14.61 GiB | 0.3 to 1.2 s |
| 33k | 2 of 2 | 15.69 to 15.78 GiB | 43 to 61 s | 2 of 2 | 14.64 to 14.65 GiB | 0.3 s |
| 66k | 1 of 1 | 15.82 GiB | 168 s | not measured | not measured | not measured |
| 99k | out of memory | | | 2 of 2 | 14.67 GiB | 0.5 to 0.6 s |
| 132k | out of memory | | | 2 of 2 | 14.70 GiB | 0.3 s |

- The mustache-mem rows are from a server that had no long prompt before them. When a long prompt came immediately before, the server kept its VRAM, and the check was slower (up to 22 s).
- The check time is only the last call to the main model. It does not include the write, or the call that makes the keys.
- The write took about 0.5 s for each piece of text with a number. For 131k tokens, that is about 8 minutes, one time.
- With a KV cache of 1 GB, the full history operated correctly at 8.7k tokens and failed at 16.9k tokens. In that run, mustache-mem gave the correct answer for 17 of 18 items from 1k to 32k. The one miss was "no answer".
- The number of items is small. These data show the VRAM and the time. They do not show the quality.

Raw data: `raw/u4_*.json`.

## 1 million tokens, Qwen4 35B BITCOS

[PLACEHOLDER: the needle test with mustache-mem, compared with the full-history receipt.]

VRAM for Qwen4 35B BITCOS is flat with the full history also, because its runtime keeps old KV data in CPU memory. Thus, for this model, the comparison is about time and accuracy, not VRAM.

## Read time and the number of facts

The search examines all facts. We measured only the engine, without the time of the embedding model, on a cloud CPU:

| Facts | Median read time |
|---|---|
| 100 | 0.4 ms |
| 1,000 | 2.2 ms |
| 10,000 | 23 ms |
