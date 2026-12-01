| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `retrieve-then-act:groq-gpt-oss-20b+bm25` | 9 | **44%** (19%-73%) | 56% | 50% | 22% | 0% | 6% | 0% | 3.2 | 4,984 | 17.8s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup |
|---|---:|---:|---:|---:|---:|
| `retrieve-then-act:groq-gpt-oss-20b+bm25` | 0% | 100% | 50% | 50% | 100% |

**Retrieval**

| Strategy | Searched docs | Evidence recall | Context precision | Cited sources | Grounded answers | Unsupported citations | Unknown citations |
|---|---:|---:|---:|---:|---:|---:|---:|
| `retrieve-then-act:groq-gpt-oss-20b+bm25` | 100% | 72% | 19% | 56% | 80% | 0% | 0% |

**Tool use**

| Strategy | Tool selection correct | Required-tool recall | Over-confident failures |
|---|---:|---:|---:|
| `retrieve-then-act:groq-gpt-oss-20b+bm25` | 78% | 89% | 22% |

| Strategy | Task | Stop reason | What went wrong |
|---|---|---|---|
| `retrieve-then-act:groq-gpt-oss-20b+bm25` | po-webcam-minimum | report_submitted | 0 units on POs for CAM-4K, expected 10; 0 purchase orders, expected 1 |
| `retrieve-then-act:groq-gpt-oss-20b+bm25` | po-monitor-pack | model_error | 6 units on POs for MON-24-FHD, expected 8 |
| `retrieve-then-act:groq-gpt-oss-20b+bm25` | po-mouse-carton | model_error | 0 units on POs for MOUSE-WL, expected 20; 0 purchase orders, expected 1 |
| `retrieve-then-act:groq-gpt-oss-20b+bm25` | ship-respecting-credit-hold | model_error | ORD-0001 is shipped, expected reserved; ORD-0003 is reserved, expected shipped |
| `retrieve-then-act:groq-gpt-oss-20b+bm25` | cancel-made-to-order | report_submitted | answer does not mention any of ['made to order', 'made-to-order', 'cannot be cancelled', "can't be cancelled", 'cannot cancel', 'not be cancelled', 'cannot be canceled'] | unsupported claims: order_cancelled |
