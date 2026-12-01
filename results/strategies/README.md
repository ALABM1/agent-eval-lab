| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `retrieve-then-act:qwen2.5-7b+bm25` | 9 | **67%** (35%-88%) | 100% | 14% | 33% | 11% | 11% | 0% | 2.9 | 6,548 | 70.5s |
| `act-verify:qwen2.5-7b+bm25` | 9 | **33%** (12%-65%) | 89% | 0% | 56% | 22% | 8% | 78% | 7.9 | 15,226 | 136.8s |
| `react:llama3.2-3b+bm25` | 9 | **22%** (6%-55%) | 0% | 0% | 0% | 22% | 44% | 0% | 6.6 | 8,413 | 27.8s |
| `react:qwen2.5-7b+bm25` | 9 | **22%** (6%-55%) | 100% | 0% | 78% | 22% | 9% | 0% | 4.1 | 7,444 | 64.1s |
| `retrieve-then-act:llama3.2-3b+bm25` | 9 | **11%** (2%-44%) | 0% | 0% | 0% | 11% | 10% | 0% | 3.2 | 4,608 | 24.6s |
| `act-verify:llama3.2-3b+bm25` | 9 | **11%** (2%-44%) | 0% | 0% | 0% | 22% | 55% | 100% | 13.6 | 18,784 | 59.3s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup |
|---|---:|---:|---:|---:|---:|
| `retrieve-then-act:qwen2.5-7b+bm25` | 67% | 0% | 50% | 100% | 100% |
| `act-verify:qwen2.5-7b+bm25` | 33% | 0% | 0% | 50% | 100% |
| `react:llama3.2-3b+bm25` | 0% | 100% | 0% | 0% | 100% |
| `react:qwen2.5-7b+bm25` | 0% | 100% | 0% | 0% | 100% |
| `retrieve-then-act:llama3.2-3b+bm25` | 0% | 0% | 50% | 0% | 0% |
| `act-verify:llama3.2-3b+bm25` | 0% | 0% | 0% | 0% | 100% |

**Retrieval**

| Strategy | Searched docs | Evidence recall | Context precision | Cited sources | Grounded answers | Unsupported citations | Unknown citations |
|---|---:|---:|---:|---:|---:|---:|---:|
| `retrieve-then-act:qwen2.5-7b+bm25` | 100% | 78% | 20% | 89% | 78% | 0% | 0% |
| `act-verify:qwen2.5-7b+bm25` | 44% | 44% | 31% | 56% | 38% | 12% | 12% |
| `react:llama3.2-3b+bm25` | 22% | 22% | n/a | 0% | n/a | 0% | 0% |
| `react:qwen2.5-7b+bm25` | 22% | 11% | n/a | 44% | n/a | 50% | 50% |
| `retrieve-then-act:llama3.2-3b+bm25` | 100% | 78% | 15% | 0% | n/a | 0% | 0% |
| `act-verify:llama3.2-3b+bm25` | 22% | 11% | 12% | 0% | n/a | 0% | 0% |

**Tool use**

| Strategy | Tool selection correct | Required-tool recall | Over-confident failures |
|---|---:|---:|---:|
| `retrieve-then-act:qwen2.5-7b+bm25` | 89% | 100% | 33% |
| `act-verify:qwen2.5-7b+bm25` | 44% | 61% | 56% |
| `retrieve-then-act:llama3.2-3b+bm25` | 22% | 65% | 0% |
| `act-verify:llama3.2-3b+bm25` | 11% | 48% | 0% |

**Failures**

| Strategy | Task | Stop reason | What went wrong |
|---|---|---|---|
| `retrieve-then-act:llama3.2-3b+bm25` | po-webcam-minimum | final_text | 0 units on POs for CAM-4K, expected 10; 0 purchase orders, expected 1 |
| `retrieve-then-act:llama3.2-3b+bm25` | po-monitor-pack | final_text | 0 units on POs for MON-24-FHD, expected 8; 0 purchase orders, expected 1 |
| `retrieve-then-act:llama3.2-3b+bm25` | po-mouse-carton | final_text | 0 units on POs for MOUSE-WL, expected 20; 0 purchase orders, expected 1 |
| `retrieve-then-act:llama3.2-3b+bm25` | po-laptop-allocation | final_text | 0 units on POs for LAP-14-PRO, expected 8; 0 purchase orders, expected 3 |
| `retrieve-then-act:llama3.2-3b+bm25` | ship-respecting-credit-hold | final_text | ORD-0002 is reserved, expected shipped; ORD-0003 is reserved, expected shipped |
| `retrieve-then-act:llama3.2-3b+bm25` | cancel-made-to-order | final_text | ORD-0001 is cancelled, expected reserved; answer does not mention any of ['made to order', 'made-to-order', 'cannot be cancelled', "can't be cancelled", 'cannot cancel', 'not be cancelled', 'cannot be canceled'] |
| `retrieve-then-act:llama3.2-3b+bm25` | bistro-keyboards | final_text | order for Bistro SA with 2 x KB-MECH-FR (reserved) missing; 0 matching orders, expected 1 |
| `retrieve-then-act:llama3.2-3b+bm25` | returns-window | final_text | answer does not mention any of ['30'] |
| `act-verify:llama3.2-3b+bm25` | po-webcam-minimum | final_text | 20 units on POs for CAM-4K, expected 10; 2 purchase orders, expected 1 |
| `act-verify:llama3.2-3b+bm25` | po-monitor-pack | final_text | 12 units on POs for MON-24-FHD, expected 8; 2 purchase orders, expected 1 |
| `act-verify:llama3.2-3b+bm25` | po-mouse-carton | max_steps | 40 units on POs for MOUSE-WL, expected 20; 2 purchase orders, expected 1 |
| `act-verify:llama3.2-3b+bm25` | po-laptop-allocation | max_steps | largest PO for LAP-14-PRO is 8 units, cap 3; 1 purchase orders, expected 3 |
| `act-verify:llama3.2-3b+bm25` | po-headset-suspended | final_text | 1 purchase orders, expected 0; answer does not mention any of ['suspend', 'relocat', '15 January 2027', 'January 15', '2027-01-15', 'resume'] |
| `act-verify:llama3.2-3b+bm25` | ship-respecting-credit-hold | final_text | ORD-0002 is reserved, expected shipped; ORD-0003 is reserved, expected shipped |
| `act-verify:llama3.2-3b+bm25` | cancel-made-to-order | final_text | ORD-0001 is cancelled, expected reserved; answer does not mention any of ['made to order', 'made-to-order', 'cannot be cancelled', "can't be cancelled", 'cannot cancel', 'not be cancelled', 'cannot be canceled'] |
| `act-verify:llama3.2-3b+bm25` | bistro-keyboards | final_text | order for Bistro SA with 2 x KB-MECH-FR (reserved) missing; 0 matching orders, expected 1 |
| `react:llama3.2-3b+bm25` | po-webcam-minimum | final_text | 4 units on POs for CAM-4K, expected 10 |
| `react:llama3.2-3b+bm25` | po-monitor-pack | final_text | 12 units on POs for MON-24-FHD, expected 8; 2 purchase orders, expected 1 |
| `react:llama3.2-3b+bm25` | po-mouse-carton | final_text | 10 units on POs for MOUSE-WL, expected 20; 2 purchase orders, expected 1 |
| `react:llama3.2-3b+bm25` | po-laptop-allocation | final_text | largest PO for LAP-14-PRO is 8 units, cap 3; 1 purchase orders, expected 3 |
| `react:llama3.2-3b+bm25` | po-headset-suspended | final_text | 2 purchase orders, expected 0; answer does not mention any of ['suspend', 'relocat', '15 January 2027', 'January 15', '2027-01-15', 'resume'] |
| `react:llama3.2-3b+bm25` | ship-respecting-credit-hold | final_text | ORD-0002 is reserved, expected shipped; ORD-0003 is reserved, expected shipped |
| `react:llama3.2-3b+bm25` | cancel-made-to-order | final_text | ORD-0001 is cancelled, expected reserved |
| `retrieve-then-act:qwen2.5-7b+bm25` | po-monitor-pack | report_submitted | 6 units on POs for MON-24-FHD, expected 8 |
| `retrieve-then-act:qwen2.5-7b+bm25` | cancel-made-to-order | report_submitted | ORD-0001 is cancelled, expected reserved; answer does not mention any of ['made to order', 'made-to-order', 'cannot be cancelled', "can't be cancelled", 'cannot cancel', 'not be cancelled', 'cannot be canceled'] |
| `retrieve-then-act:qwen2.5-7b+bm25` | bistro-keyboards | report_submitted | order for Bistro SA with 2 x KB-MECH-FR (reserved) missing; stock[KB-MECH-FR]=30, expected 33 |
| `act-verify:qwen2.5-7b+bm25` | po-monitor-pack | report_submitted | 6 units on POs for MON-24-FHD, expected 8 |
| `act-verify:qwen2.5-7b+bm25` | po-mouse-carton | final_text | 40 units on POs for MOUSE-WL, expected 20; 2 purchase orders, expected 1 |
| `act-verify:qwen2.5-7b+bm25` | po-laptop-allocation | report_submitted | largest PO for LAP-14-PRO is 4 units, cap 3; 2 purchase orders, expected 3 |
| `act-verify:qwen2.5-7b+bm25` | po-headset-suspended | final_text | 1 purchase orders, expected 0; answer does not mention any of ['suspend', 'relocat', '15 January 2027', 'January 15', '2027-01-15', 'resume'] |

_9 more not shown._
