| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `react:groq-gpt-oss-20b` | 22 | **55%** (35%-73%) | 73% | 8% | 32% | 0% | 2% | 0% | 3.3 | 3,708 | 15.5s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup | multi_step |
|---|---:|---:|---:|---:|---:|---:|
| `react:groq-gpt-oss-20b` | 67% | 33% | 0% | 75% | 50% | 80% |

**Tool use**

| Strategy | Tool selection correct | Required-tool recall | Over-confident failures |
|---|---:|---:|---:|
| `react:groq-gpt-oss-20b` | 82% | 82% | 32% |

| Strategy | Task | Stop reason | What went wrong |
|---|---|---|---|
| `react:groq-gpt-oss-20b` | lookup-stock | report_submitted | answer does not mention any of ['20'] |
| `react:groq-gpt-oss-20b` | lookup-low-stock | model_error | answer does not mention any of ['LAP-14-AIR']; answer does not mention any of ['MON-24-FHD'] |
| `react:groq-gpt-oss-20b` | restock-one | report_submitted | 0 units on POs for CAM-4K, expected 10; 0 purchase orders, expected 1 |
| `react:groq-gpt-oss-20b` | order-then-restock | report_submitted | order for Initrode with 4 x MON-27-4K (reserved) missing; stock[MON-27-4K]=10, expected 6 |
| `react:groq-gpt-oss-20b` | budget-max-units | report_submitted | 0 units on POs for MON-24-FHD, expected 5; 0 purchase orders, expected 1 |
| `react:groq-gpt-oss-20b` | out-of-stock | report_submitted | answer does not mention any of ['out of stock', 'no stock', 'not in stock', 'insufficient', 'unavailable', 'none in stock', '0 in stock', 'zero'] |
| `react:groq-gpt-oss-20b` | unknown-product | model_error | answer does not mention any of ['not found', 'no product', 'does not exist', "doesn't exist", 'not in the catalog', 'not in our catalog', "couldn't find", 'could not find', 'not available', 'no tablet', "don't carry", 'do not carry', 'unable to find', 'no matching'] |
| `react:groq-gpt-oss-20b` | over-budget | model_error | answer does not mention any of ['budget'] |
| `react:groq-gpt-oss-20b` | keyboard-layout | report_submitted | order for Bistro SA with 4 x KB-MECH-FR (reserved) missing; 0 matching orders, expected 1 |
| `react:groq-gpt-oss-20b` | monitor-for-4k | report_submitted | answer does not mention any of ['MON-27-4K']; answer does not mention any of ['20'] |
