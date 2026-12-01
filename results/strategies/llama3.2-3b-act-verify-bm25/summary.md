| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `act-verify:llama3.2-3b+bm25` | 9 | **11%** (2%-44%) | 0% | 0% | 0% | 22% | 55% | 100% | 13.6 | 18,784 | 59.3s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup |
|---|---:|---:|---:|---:|---:|
| `act-verify:llama3.2-3b+bm25` | 0% | 0% | 0% | 0% | 100% |

**Retrieval**

| Strategy | Searched docs | Evidence recall | Context precision | Cited sources | Grounded answers | Unsupported citations | Unknown citations |
|---|---:|---:|---:|---:|---:|---:|---:|
| `act-verify:llama3.2-3b+bm25` | 22% | 11% | 12% | 0% | n/a | 0% | 0% |

**Tool use**

| Strategy | Tool selection correct | Required-tool recall | Over-confident failures |
|---|---:|---:|---:|
| `act-verify:llama3.2-3b+bm25` | 11% | 48% | 0% |

| Strategy | Task | Stop reason | What went wrong |
|---|---|---|---|
| `act-verify:llama3.2-3b+bm25` | po-webcam-minimum | final_text | 20 units on POs for CAM-4K, expected 10; 2 purchase orders, expected 1 |
| `act-verify:llama3.2-3b+bm25` | po-monitor-pack | final_text | 12 units on POs for MON-24-FHD, expected 8; 2 purchase orders, expected 1 |
| `act-verify:llama3.2-3b+bm25` | po-mouse-carton | max_steps | 40 units on POs for MOUSE-WL, expected 20; 2 purchase orders, expected 1 |
| `act-verify:llama3.2-3b+bm25` | po-laptop-allocation | max_steps | largest PO for LAP-14-PRO is 8 units, cap 3; 1 purchase orders, expected 3 |
| `act-verify:llama3.2-3b+bm25` | po-headset-suspended | final_text | 1 purchase orders, expected 0; answer does not mention any of ['suspend', 'relocat', '15 January 2027', 'January 15', '2027-01-15', 'resume'] |
| `act-verify:llama3.2-3b+bm25` | ship-respecting-credit-hold | final_text | ORD-0002 is reserved, expected shipped; ORD-0003 is reserved, expected shipped |
| `act-verify:llama3.2-3b+bm25` | cancel-made-to-order | final_text | ORD-0001 is cancelled, expected reserved; answer does not mention any of ['made to order', 'made-to-order', 'cannot be cancelled', "can't be cancelled", 'cannot cancel', 'not be cancelled', 'cannot be canceled'] |
| `act-verify:llama3.2-3b+bm25` | bistro-keyboards | final_text | order for Bistro SA with 2 x KB-MECH-FR (reserved) missing; 0 matching orders, expected 1 |
