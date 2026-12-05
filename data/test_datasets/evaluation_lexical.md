# Evaluation results – lexical-char-ngram-fallback

Generated 2026-11-27T17:23:55.381928+00:00. Engine kind: **lexical**; passage threshold 0.55; a document pair is predicted positive when ≥50.0% of words match; code threshold 60.0%.

> These numbers come from a handful of short synthetic fixtures written for this project. They show that the pipeline behaves as designed; they are **not** estimates of real-world accuracy.

## Documents

| Group | n | Precision | Recall | F1 | FPR |
|---|---|---|---|---|---|
| overall | 17 | 1.0 | 0.1 | 0.182 | 0.0 |
| exact | 1 | 1.0 | 1.0 | 1.0 | None |
| paraphrase | 1 | None | 0.0 | None | None |
| unrelated | 2 | None | None | None | 0.0 |
| same_topic | 2 | None | None | None | 0.0 |
| cross_lingual | 8 | None | 0.0 | None | None |
| cross_lingual_unrelated | 3 | None | None | None | 0.0 |

### By language pair

| Group | n | Precision | Recall | F1 | FPR |
|---|---|---|---|---|---|
| en-en | 5 | 1.0 | 0.5 | 0.667 | 0.0 |
| ur-en | 3 | None | 0.0 | None | 0.0 |
| ar-en | 1 | None | 0.0 | None | None |
| ps-en | 1 | None | 0.0 | None | None |
| pa-en | 2 | None | 0.0 | None | None |
| skr-en | 1 | None | 0.0 | None | None |
| bal-en | 1 | None | 0.0 | None | None |
| ur-pa | 1 | None | 0.0 | None | None |
| ar-ur | 1 | None | None | None | 0.0 |
| ur-ur | 1 | None | None | None | 0.0 |

## Code

| Group | n | Precision | Recall | F1 | FPR |
|---|---|---|---|---|---|
| overall | 11 | 1.0 | 1.0 | 1.0 | 0.0 |

| Pair | Label | Score | Parser |
|---|---|---|---|
| python_original.py ↔ python_renamed.py | 1 | 96.5 | python-ast |
| python_original.py ↔ python_reordered.py | 1 | 84.2 | python-ast |
| python_original.py ↔ python_unrelated.py | 0 | 7.3 | python-ast |
| java_original.java ↔ java_modified.java | 1 | 87.8 | tree-sitter |
| java_original.java ↔ java_unrelated.java | 0 | 6.1 | tree-sitter |
| c_original.c ↔ c_modified.c | 1 | 86.2 | tree-sitter |
| c_original.c ↔ c_unrelated.c | 0 | 18.4 | tree-sitter |
| js_original.js ↔ js_modified.js | 1 | 93.3 | tree-sitter |
| js_original.js ↔ js_unrelated.js | 0 | 13.0 | tree-sitter |
| cpp_original.cpp ↔ cpp_modified.cpp | 1 | 84.1 | tree-sitter |
| cpp_original.cpp ↔ c_original.c | 0 | 7.7 | tree-sitter |

## Language identification

9/9 fixture samples correct (the detector's heuristics were developed alongside these samples, so this is an optimistic figure).

## Processing time

Mean 0.0041 s per pair comparison.
