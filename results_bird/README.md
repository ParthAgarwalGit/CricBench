# results_bird/

The BIRD dev-set runs, one folder per model, kept apart from the CricBench format runs in [`results/`](../results/README.md).

`<model>/<model>_bird.json` holds the same models' runs on the BIRD dev set, for comparison. The records follow the BIRD fields
(`question_id`, ...) with the generated SQL, scores or both. BIRD scores need exactly the gold's columns in the gold's order,
so do not compare them with the CricBench scores.
