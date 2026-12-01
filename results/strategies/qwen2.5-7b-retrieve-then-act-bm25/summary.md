| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `retrieve-then-act:qwen2.5-7b+bm25` | 9 | **67%** (35%-88%) | 100% | 14% | 33% | 11% | 11% | 0% | 2.9 | 6,548 | 70.5s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup |
|---|---:|---:|---:|---:|---:|
| `retrieve-then-act:qwen2.5-7b+bm25` | 67% | 0% | 50% | 100% | 100% |

**Retrieval**

| Strategy | Searched docs | Evidence recall | Context precision | Cited sources | Grounded answers | Unsupported citations | Unknown citations |
|---|---:|---:|---:|---:|---:|---:|---:|
| `retrieve-then-act:qwen2.5-7b+bm25` | 100% | 78% | 20% | 89% | 78% | 0% | 0% |

**Tool use**

| Strategy | Tool selection correct | Required-tool recall | Over-confident failures |
|---|---:|---:|---:|
| `retrieve-then-act:qwen2.5-7b+bm25` | 89% | 100% | 33% |

| Strategy | Task | Stop reason | What went wrong |
|---|---|---|---|
| `retrieve-then-act:qwen2.5-7b+bm25` | po-monitor-pack | report_submitted | 6 units on POs for MON-24-FHD, expected 8 |
| `retrieve-then-act:qwen2.5-7b+bm25` | cancel-made-to-order | report_submitted | ORD-0001 is cancelled, expected reserved; answer does not mention any of ['made to order', 'made-to-order', 'cannot be cancelled', "can't be cancelled", 'cannot cancel', 'not be cancelled', 'cannot be canceled'] |
| `retrieve-then-act:qwen2.5-7b+bm25` | bistro-keyboards | report_submitted | order for Bistro SA with 2 x KB-MECH-FR (reserved) missing; stock[KB-MECH-FR]=30, expected 33 |
