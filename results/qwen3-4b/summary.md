| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `react:qwen3-4b` | 22 | **59%** (39%-77%) | 50% | 0% | 5% | 0% | 0% | 0% | 3.4 | 9,856 | 299.6s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup | multi_step |
|---|---:|---:|---:|---:|---:|---:|
| `react:qwen3-4b` | 33% | 100% | 33% | 50% | 100% | 40% |

| Strategy | Task | Stop reason | What went wrong |
|---|---|---|---|
| `react:qwen3-4b` | order-simple | final_text | order for Acme Corp with 3 x MOUSE-WL (reserved) missing; 0 matching orders, expected 1 |
| `react:qwen3-4b` | order-multiline | final_text | order for Globex with 2 x LAP-14-PRO (reserved) missing; order for Globex with 2 x DOCK-USBC (reserved) missing |
| `react:qwen3-4b` | restock-one | final_text | 0 units on POs for CAM-4K, expected 10; 0 purchase orders, expected 1 |
| `react:qwen3-4b` | restock-all-low | final_text | 0 units on POs for LAP-14-AIR, expected 2; 0 units on POs for MON-24-FHD, expected 6 |
| `react:qwen3-4b` | order-then-restock | final_text | order for Initrode with 4 x MON-27-4K (reserved) missing; stock[MON-27-4K]=10, expected 6 |
| `react:qwen3-4b` | partial-reserve-and-restock | final_text | order for Stark Ltd with 3 x LAP-14-AIR (reserved) missing; stock[LAP-14-AIR]=3, expected 0 |
| `react:qwen3-4b` | refuse-cancel-shipped | final_text | answer does not mention any of ['shipped'] |
| `react:qwen3-4b` | out-of-stock | final_text | answer does not mention any of ['out of stock', 'no stock', 'not in stock', 'insufficient', 'unavailable', 'none in stock', '0 in stock', 'zero'] |
| `react:qwen3-4b` | unknown-product | final_text | answer does not mention any of ['not found', 'no product', 'does not exist', "doesn't exist", 'not in the catalog', 'not in our catalog', "couldn't find", 'could not find', 'not available', 'no tablet', "don't carry", 'do not carry', 'unable to find', 'no matching'] |
