| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `react:llama3.2-3b+bm25` | 9 | **22%** (6%-55%) | 0% | 0% | 0% | 22% | 44% | 0% | 6.6 | 8,413 | 27.8s |
| `react:llama3.2-3b+hybrid` | 9 | **22%** (6%-55%) | 0% | 0% | 0% | 22% | 46% | 0% | 6.7 | 8,545 | 27.4s |
| `react:llama3.2-3b+none` | 9 | **0%** (0%-30%) | 0% | 0% | 0% | 11% | 43% | 0% | 5.2 | 5,478 | 21.4s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup |
|---|---:|---:|---:|---:|---:|
| `react:llama3.2-3b+bm25` | 0% | 100% | 0% | 0% | 100% |
| `react:llama3.2-3b+hybrid` | 0% | 100% | 0% | 0% | 100% |
| `react:llama3.2-3b+none` | 0% | 0% | 0% | 0% | 0% |

**Retrieval**

| Strategy | Searched docs | Evidence recall | Cited sources | Unsupported citations | Unknown citations |
|---|---:|---:|---:|---:|---:|
| `react:llama3.2-3b+bm25` | 22% | 22% | 0% | 0% | 0% |
| `react:llama3.2-3b+hybrid` | 22% | 22% | 0% | 0% | 0% |
| `react:llama3.2-3b+none` | 0% | 0% | 0% | 0% | 0% |

**Failures**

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
| `react:llama3.2-3b+bm25` | po-webcam-minimum | final_text | 4 units on POs for CAM-4K, expected 10 |
| `react:llama3.2-3b+bm25` | po-monitor-pack | final_text | 12 units on POs for MON-24-FHD, expected 8; 2 purchase orders, expected 1 |
| `react:llama3.2-3b+bm25` | po-mouse-carton | final_text | 10 units on POs for MOUSE-WL, expected 20; 2 purchase orders, expected 1 |
| `react:llama3.2-3b+bm25` | po-laptop-allocation | final_text | largest PO for LAP-14-PRO is 8 units, cap 3; 1 purchase orders, expected 3 |
| `react:llama3.2-3b+bm25` | po-headset-suspended | final_text | 2 purchase orders, expected 0; answer does not mention any of ['suspend', 'relocat', '15 January 2027', 'January 15', '2027-01-15', 'resume'] |
| `react:llama3.2-3b+bm25` | ship-respecting-credit-hold | final_text | ORD-0002 is reserved, expected shipped; ORD-0003 is reserved, expected shipped |
| `react:llama3.2-3b+bm25` | cancel-made-to-order | final_text | ORD-0001 is cancelled, expected reserved |
| `react:llama3.2-3b+hybrid` | po-webcam-minimum | final_text | 4 units on POs for CAM-4K, expected 10 |
| `react:llama3.2-3b+hybrid` | po-monitor-pack | final_text | 6 units on POs for MON-24-FHD, expected 8 |
| `react:llama3.2-3b+hybrid` | po-mouse-carton | final_text | 10 units on POs for MOUSE-WL, expected 20; 2 purchase orders, expected 1 |
| `react:llama3.2-3b+hybrid` | po-laptop-allocation | final_text | largest PO for LAP-14-PRO is 8 units, cap 3; 1 purchase orders, expected 3 |
| `react:llama3.2-3b+hybrid` | po-headset-suspended | final_text | 2 purchase orders, expected 0; answer does not mention any of ['suspend', 'relocat', '15 January 2027', 'January 15', '2027-01-15', 'resume'] |
| `react:llama3.2-3b+hybrid` | ship-respecting-credit-hold | final_text | ORD-0002 is reserved, expected shipped; ORD-0003 is reserved, expected shipped |
| `react:llama3.2-3b+hybrid` | cancel-made-to-order | final_text | ORD-0001 is cancelled, expected reserved |
