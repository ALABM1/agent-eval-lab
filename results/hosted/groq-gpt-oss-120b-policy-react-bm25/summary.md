| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `react:groq-gpt-oss-120b+bm25` | 9 | **33%** (12%-65%) | 44% | 0% | 22% | 11% | 0% | 0% | 4.3 | 5,674 | 33.3s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup |
|---|---:|---:|---:|---:|---:|
| `react:groq-gpt-oss-120b+bm25` | 0% | 100% | 50% | 50% | 0% |

**Retrieval**

| Strategy | Searched docs | Evidence recall | Context precision | Cited sources | Grounded answers | Unsupported citations | Unknown citations |
|---|---:|---:|---:|---:|---:|---:|---:|
| `react:groq-gpt-oss-120b+bm25` | 33% | 33% | 22% | 11% | 25% | 0% | 0% |

**Tool use**

| Strategy | Tool selection correct | Required-tool recall | Over-confident failures |
|---|---:|---:|---:|
| `react:groq-gpt-oss-120b+bm25` | 33% | 56% | 22% |

| Strategy | Task | Stop reason | What went wrong |
|---|---|---|---|
| `react:groq-gpt-oss-120b+bm25` | po-webcam-minimum | model_error | 0 units on POs for CAM-4K, expected 10; 0 purchase orders, expected 1 |
| `react:groq-gpt-oss-120b+bm25` | po-monitor-pack | model_error | 6 units on POs for MON-24-FHD, expected 8 |
| `react:groq-gpt-oss-120b+bm25` | po-mouse-carton | report_submitted | 5 units on POs for MOUSE-WL, expected 20 |
| `react:groq-gpt-oss-120b+bm25` | po-laptop-allocation | report_submitted | largest PO for LAP-14-PRO is 8 units, cap 3; 1 purchase orders, expected 3 |
| `react:groq-gpt-oss-120b+bm25` | po-headset-suspended | model_error | 1 purchase orders, expected 0; answer does not mention any of ['suspend', 'relocat', '15 January 2027', 'January 15', '2027-01-15', 'resume'] |
| `react:groq-gpt-oss-120b+bm25` | returns-window | model_error | answer does not mention any of ['30'] |
