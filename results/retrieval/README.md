Evaluation set warehouse-docs-queries-v1 v1.0.0 (27 queries, corpus warehouse-docs), k = 4, embedder nomic-embed-text.

| Pipeline | Recall@4 | Precision@4 | Hit@4 | MRR | nDCG@4 | Recall (agent) | Recall (instruction) | Recall (paraphrase) | Latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `bm25` | 63% | 17% | 67% | 0.43 | 0.47 | 94% | 72% | 22% | 0 ms |
| `bm25-plain` | 56% | 15% | 59% | 0.48 | 0.49 | 83% | 61% | 22% | 0 ms |
| `dense` | 93% | 24% | 96% | 0.74 | 0.79 | 94% | 94% | 89% | 3 ms |
| `dense-plain` | 94% | 25% | 100% | 0.80 | 0.83 | 94% | 94% | 94% | 3 ms |
| `hybrid` | 81% | 21% | 85% | 0.57 | 0.63 | 94% | 94% | 56% | 3 ms |
| `hybrid-plain` | 83% | 22% | 89% | 0.66 | 0.69 | 94% | 83% | 72% | 3 ms |
| `hybrid-mmr` | 89% | 23% | 93% | 0.73 | 0.76 | 94% | 94% | 78% | 12 ms |
| `bm25-rewrite` | 63% | 17% | 67% | 0.41 | 0.46 | 83% | 72% | 33% | 1316 ms |
| `hybrid-rewrite` | 74% | 19% | 78% | 0.51 | 0.56 | 83% | 83% | 56% | 6024 ms |
