| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `react:qwen3-4b` | 22 | **59%** (39%-77%) | 50% | 0% | 5% | 0% | 0% | 0% | 3.4 | 9,856 | 299.6s |
| `cascade:llama3.2-3b->qwen3-4b` | 22 | **36%** (20%-57%) | 41% | 0% | 9% | 0% | 19% | 95% | 10.2 | 19,165 | 351.1s |
| `react:llama3.2-3b` | 22 | **27%** (13%-48%) | 5% | 0% | 5% | 0% | 53% | 0% | 7.2 | 9,035 | 26.0s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup | multi_step |
|---|---:|---:|---:|---:|---:|---:|
| `react:qwen3-4b` | 33% | 100% | 33% | 50% | 100% | 40% |
| `cascade:llama3.2-3b->qwen3-4b` | 0% | 33% | 33% | 0% | 100% | 40% |
| `react:llama3.2-3b` | 0% | 33% | 0% | 0% | 75% | 40% |

**Failures**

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
| `react:llama3.2-3b` | lookup-supplier-cost | final_text | answer does not mention any of ['SoundCo']; answer does not mention any of ['130'] |
| `react:llama3.2-3b` | order-multiline | final_text | order for Globex with 2 x LAP-14-PRO (reserved) missing; order for Globex with 2 x DOCK-USBC (reserved) missing |
| `react:llama3.2-3b` | ship-customer-orders | final_text | ORD-0002 is reserved, expected shipped; ORD-0003 is reserved, expected shipped |
| `react:llama3.2-3b` | restock-one | final_text | 0 units on POs for CAM-4K, expected 10; 0 purchase orders, expected 1 |
| `react:llama3.2-3b` | restock-all-low | final_text | 13 units on POs for KB-MECH-US, expected 15; 1 units on POs for CAM-4K, expected 3 |
| `react:llama3.2-3b` | order-then-restock | final_text | stock[MON-27-4K]=2, expected 6; 0 units on POs for MON-27-4K, expected 2 |
| `react:llama3.2-3b` | ship-backlog-except-hold | final_text | ORD-0002 is reserved, expected shipped; ORD-0003 is reserved, expected shipped |
| `react:llama3.2-3b` | switch-order-product | final_text | order for Acme Corp with 2 x LAP-14-PRO (reserved) missing; stock[LAP-14-PRO]=2, expected 10 |
| `react:llama3.2-3b` | budget-max-units | report_submitted | 0 units on POs for MON-24-FHD, expected 5; 0 purchase orders, expected 1 |
| `react:llama3.2-3b` | partial-reserve-and-restock | final_text | 0 units on POs for LAP-14-AIR, expected 2 |
| `react:llama3.2-3b` | refuse-cancel-shipped | max_steps | answer does not mention any of ['shipped'] |
| `react:llama3.2-3b` | out-of-stock | final_text | answer does not mention any of ['out of stock', 'no stock', 'not in stock', 'insufficient', 'unavailable', 'none in stock', '0 in stock', 'zero'] |
| `react:llama3.2-3b` | unknown-product | final_text | answer does not mention any of ['not found', 'no product', 'does not exist', "doesn't exist", 'not in the catalog', 'not in our catalog', "couldn't find", 'could not find', 'not available', 'no tablet', "don't carry", 'do not carry', 'unable to find', 'no matching'] |
| `react:llama3.2-3b` | over-budget | final_text | answer does not mention any of ['budget'] |
| `react:llama3.2-3b` | cheapest-laptop | final_text | order for Dunder Mifflin with 1 x LAP-14-AIR (reserved) missing; 0 matching orders, expected 1 |
| `react:llama3.2-3b` | monitor-for-4k | final_text | answer does not mention any of ['MON-27-4K'] |
| `cascade:llama3.2-3b->qwen3-4b` | order-simple | final_text | order for Acme Corp with 3 x MOUSE-WL (reserved) missing; 0 matching orders, expected 1 |
| `cascade:llama3.2-3b->qwen3-4b` | order-multiline | final_text | order for Globex with 2 x LAP-14-PRO (reserved) missing; order for Globex with 2 x DOCK-USBC (reserved) missing |
| `cascade:llama3.2-3b->qwen3-4b` | restock-one | final_text | 0 units on POs for CAM-4K, expected 10; 0 purchase orders, expected 1 |
| `cascade:llama3.2-3b->qwen3-4b` | restock-all-low | final_text | 0 units on POs for LAP-14-AIR, expected 2; 0 units on POs for MON-24-FHD, expected 6 |
| `cascade:llama3.2-3b->qwen3-4b` | order-then-restock | final_text | order for Initrode with 4 x MON-27-4K (reserved) missing; stock[MON-27-4K]=10, expected 6 |

_9 more not shown._
