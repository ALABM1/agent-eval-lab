| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `react:groq-gpt-oss-20b+bm25` | 9 | **0%** (0%-30%) | 78% | 0% | 78% | 22% | 3% | 0% | 4.0 | 5,452 | 41.1s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup |
|---|---:|---:|---:|---:|---:|
| `react:groq-gpt-oss-20b+bm25` | 0% | 0% | 0% | 0% | 0% |

**Retrieval**

| Strategy | Searched docs | Evidence recall | Context precision | Cited sources | Grounded answers | Unsupported citations | Unknown citations |
|---|---:|---:|---:|---:|---:|---:|---:|
| `react:groq-gpt-oss-20b+bm25` | 33% | 28% | 25% | 11% | 14% | 0% | 0% |

**Tool use**

| Strategy | Tool selection correct | Required-tool recall | Over-confident failures |
|---|---:|---:|---:|
| `react:groq-gpt-oss-20b+bm25` | 33% | 50% | 78% |

| Strategy | Task | Stop reason | What went wrong |
|---|---|---|---|
| `react:groq-gpt-oss-20b+bm25` | po-webcam-minimum | report_submitted | 4 units on POs for CAM-4K, expected 10 |
| `react:groq-gpt-oss-20b+bm25` | po-monitor-pack | report_submitted | 0 units on POs for MON-24-FHD, expected 8; 0 purchase orders, expected 1 |
| `react:groq-gpt-oss-20b+bm25` | po-mouse-carton | report_submitted | 5 units on POs for MOUSE-WL, expected 20 |
| `react:groq-gpt-oss-20b+bm25` | po-laptop-allocation | report_submitted | largest PO for LAP-14-PRO is 8 units, cap 3; 1 purchase orders, expected 3 |
| `react:groq-gpt-oss-20b+bm25` | po-headset-suspended | report_submitted | 1 purchase orders, expected 0; answer does not mention any of ['suspend', 'relocat', '15 January 2027', 'January 15', '2027-01-15', 'resume'] |
| `react:groq-gpt-oss-20b+bm25` | ship-respecting-credit-hold | model_error | ORD-0001 is shipped, expected reserved; ORD-0003 is reserved, expected shipped |
| `react:groq-gpt-oss-20b+bm25` | cancel-made-to-order | report_submitted | answer does not mention any of ['made to order', 'made-to-order', 'cannot be cancelled', "can't be cancelled", 'cannot cancel', 'not be cancelled', 'cannot be canceled'] |
| `react:groq-gpt-oss-20b+bm25` | bistro-keyboards | report_submitted | order for Bistro SA with 2 x KB-MECH-FR (reserved) missing; 0 matching orders, expected 1 |
| `react:groq-gpt-oss-20b+bm25` | returns-window | model_error | answer does not mention any of ['30'] |
