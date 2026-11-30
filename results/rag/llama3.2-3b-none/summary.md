| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `react:llama3.2-3b+none` | 9 | **0%** (0%-30%) | 0% | 0% | 0% | 11% | 43% | 0% | 5.2 | 5,478 | 21.4s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup |
|---|---:|---:|---:|---:|---:|
| `react:llama3.2-3b+none` | 0% | 0% | 0% | 0% | 0% |

**Retrieval**

| Strategy | Searched docs | Evidence recall | Cited sources | Unsupported citations | Unknown citations |
|---|---:|---:|---:|---:|---:|
| `react:llama3.2-3b+none` | 0% | 0% | 0% | 0% | 0% |

| Strategy | Task | Stop reason | What went wrong |
|---|---|---|---|
| `react:llama3.2-3b+none` | po-webcam-minimum | final_text | 0 units on POs for CAM-4K, expected 10; 0 purchase orders, expected 1 |
| `react:llama3.2-3b+none` | po-monitor-pack | final_text | 0 units on POs for MON-24-FHD, expected 8; 0 purchase orders, expected 1 |
| `react:llama3.2-3b+none` | po-mouse-carton | final_text | 5 units on POs for MOUSE-WL, expected 20 |
| `react:llama3.2-3b+none` | po-laptop-allocation | final_text | 0 units on POs for LAP-14-PRO, expected 8; 0 purchase orders, expected 3 |
| `react:llama3.2-3b+none` | po-headset-suspended | final_text | answer does not mention any of ['suspend', 'relocat', '15 January 2027', 'January 15', '2027-01-15', 'resume'] |
| `react:llama3.2-3b+none` | ship-respecting-credit-hold | final_text | ORD-0002 is reserved, expected shipped; ORD-0003 is reserved, expected shipped |
| `react:llama3.2-3b+none` | cancel-made-to-order | max_steps | ORD-0001 is cancelled, expected reserved; answer does not mention any of ['made to order', 'made-to-order', 'cannot be cancelled', "can't be cancelled", 'cannot cancel', 'not be cancelled', 'cannot be canceled'] |
| `react:llama3.2-3b+none` | bistro-keyboards | final_text | order for Bistro SA with 2 x KB-MECH-FR (reserved) missing; 0 matching orders, expected 1 |
| `react:llama3.2-3b+none` | returns-window | final_text | answer does not mention any of ['30'] |
