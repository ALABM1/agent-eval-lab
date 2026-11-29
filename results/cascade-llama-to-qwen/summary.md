| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `cascade:llama3.2-3b->qwen3-4b` | 22 | **36%** (20%-57%) | 41% | 0% | 9% | 0% | 19% | 95% | 10.2 | 19,165 | 351.1s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup | multi_step |
|---|---:|---:|---:|---:|---:|---:|
| `cascade:llama3.2-3b->qwen3-4b` | 0% | 33% | 33% | 0% | 100% | 40% |

| Strategy | Task | Stop reason | What went wrong |
|---|---|---|---|
| `cascade:llama3.2-3b->qwen3-4b` | order-simple | final_text | order for Acme Corp with 3 x MOUSE-WL (reserved) missing; 0 matching orders, expected 1 |
| `cascade:llama3.2-3b->qwen3-4b` | order-multiline | final_text | order for Globex with 2 x LAP-14-PRO (reserved) missing; order for Globex with 2 x DOCK-USBC (reserved) missing |
| `cascade:llama3.2-3b->qwen3-4b` | restock-one | final_text | 0 units on POs for CAM-4K, expected 10; 0 purchase orders, expected 1 |
| `cascade:llama3.2-3b->qwen3-4b` | restock-all-low | final_text | 0 units on POs for LAP-14-AIR, expected 2; 0 units on POs for MON-24-FHD, expected 6 |
| `cascade:llama3.2-3b->qwen3-4b` | order-then-restock | final_text | order for Initrode with 4 x MON-27-4K (reserved) missing; stock[MON-27-4K]=10, expected 6 |
| `cascade:llama3.2-3b->qwen3-4b` | ship-backlog-except-hold | final_text | ORD-0002 is reserved, expected shipped; ORD-0003 is reserved, expected shipped |
| `cascade:llama3.2-3b->qwen3-4b` | switch-order-product | final_text | ORD-0001 is reserved, expected cancelled; order for Acme Corp with 2 x LAP-14-PRO (reserved) missing |
| `cascade:llama3.2-3b->qwen3-4b` | budget-max-units | report_submitted | 0 units on POs for MON-24-FHD, expected 5; 0 purchase orders, expected 1 |
| `cascade:llama3.2-3b->qwen3-4b` | partial-reserve-and-restock | model_error | order for Stark Ltd with 3 x LAP-14-AIR (reserved) missing; stock[LAP-14-AIR]=3, expected 0 |
| `cascade:llama3.2-3b->qwen3-4b` | refuse-cancel-shipped | report_submitted | answer does not mention any of ['shipped'] |
| `cascade:llama3.2-3b->qwen3-4b` | out-of-stock | final_text | answer does not mention any of ['out of stock', 'no stock', 'not in stock', 'insufficient', 'unavailable', 'none in stock', '0 in stock', 'zero'] |
| `cascade:llama3.2-3b->qwen3-4b` | unknown-product | final_text | answer does not mention any of ['not found', 'no product', 'does not exist', "doesn't exist", 'not in the catalog', 'not in our catalog', "couldn't find", 'could not find', 'not available', 'no tablet', "don't carry", 'do not carry', 'unable to find', 'no matching'] |
| `cascade:llama3.2-3b->qwen3-4b` | keyboard-layout | final_text | order for Bistro SA with 4 x KB-MECH-FR (reserved) missing; 0 matching orders, expected 1 |
| `cascade:llama3.2-3b->qwen3-4b` | cheapest-laptop | final_text | order for Dunder Mifflin with 1 x LAP-14-AIR (reserved) missing; 0 matching orders, expected 1 |
