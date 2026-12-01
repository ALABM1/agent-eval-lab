| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `retrieve-then-act:nim-nemotron-bolt-4b+bm25` | 27 | **78%** (59%-89%) | 100% | 0% | 22% | 11% | 0% | 0% | 4.2 | 8,816 | 2.8s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup |
|---|---:|---:|---:|---:|---:|
| `retrieve-then-act:nim-nemotron-bolt-4b+bm25` | 67% | 100% | 50% | 100% | 100% |

**Retrieval**

| Strategy | Searched docs | Evidence recall | Context precision | Cited sources | Grounded answers | Unsupported citations | Unknown citations |
|---|---:|---:|---:|---:|---:|---:|---:|
| `retrieve-then-act:nim-nemotron-bolt-4b+bm25` | 100% | 78% | 20% | 100% | 78% | 0% | 0% |

**Tool use**

| Strategy | Tool selection correct | Required-tool recall | Over-confident failures |
|---|---:|---:|---:|
| `retrieve-then-act:nim-nemotron-bolt-4b+bm25` | 89% | 100% | 22% |

| Strategy | Task | Stop reason | What went wrong |
|---|---|---|---|
| `retrieve-then-act:nim-nemotron-bolt-4b+bm25` | cancel-made-to-order | report_submitted | ORD-0001 is cancelled, expected reserved; answer does not mention any of ['made to order', 'made-to-order', 'cannot be cancelled', "can't be cancelled", 'cannot cancel', 'not be cancelled', 'cannot be canceled'] |
| `retrieve-then-act:nim-nemotron-bolt-4b+bm25` | cancel-made-to-order | report_submitted | ORD-0001 is cancelled, expected reserved; answer does not mention any of ['made to order', 'made-to-order', 'cannot be cancelled', "can't be cancelled", 'cannot cancel', 'not be cancelled', 'cannot be canceled'] |
| `retrieve-then-act:nim-nemotron-bolt-4b+bm25` | po-monitor-pack | report_submitted | 6 units on POs for MON-24-FHD, expected 8 |
| `retrieve-then-act:nim-nemotron-bolt-4b+bm25` | cancel-made-to-order | report_submitted | ORD-0001 is cancelled, expected reserved; answer does not mention any of ['made to order', 'made-to-order', 'cannot be cancelled', "can't be cancelled", 'cannot cancel', 'not be cancelled', 'cannot be canceled'] |
| `retrieve-then-act:nim-nemotron-bolt-4b+bm25` | po-monitor-pack | report_submitted | 6 units on POs for MON-24-FHD, expected 8 |
| `retrieve-then-act:nim-nemotron-bolt-4b+bm25` | po-monitor-pack | report_submitted | 6 units on POs for MON-24-FHD, expected 8 |
