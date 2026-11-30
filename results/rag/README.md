| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `react:qwen2.5-7b+none` | 9 | **22%** (6%-55%) | 67% | 0% | 56% | 22% | 23% | 0% | 3.9 | 6,137 | 52.4s |
| `react:qwen2.5-7b+bm25` | 9 | **22%** (6%-55%) | 100% | 0% | 78% | 22% | 9% | 0% | 4.1 | 7,444 | 64.1s |
| `react:qwen2.5-7b+hybrid` | 9 | **22%** (6%-55%) | 100% | 0% | 78% | 22% | 10% | 0% | 4.0 | 7,255 | 63.7s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup |
|---|---:|---:|---:|---:|---:|
| `react:qwen2.5-7b+none` | 0% | 100% | 0% | 0% | 100% |
| `react:qwen2.5-7b+bm25` | 0% | 100% | 0% | 0% | 100% |
| `react:qwen2.5-7b+hybrid` | 0% | 100% | 0% | 0% | 100% |

**Retrieval**

| Strategy | Searched docs | Evidence recall | Cited sources | Unsupported citations | Unknown citations |
|---|---:|---:|---:|---:|---:|
| `react:qwen2.5-7b+none` | 0% | 0% | 0% | 0% | 0% |
| `react:qwen2.5-7b+bm25` | 22% | 11% | 44% | 50% | 50% |
| `react:qwen2.5-7b+hybrid` | 22% | 11% | 44% | 29% | 29% |

**Failures**

| Strategy | Task | Stop reason | What went wrong |
|---|---|---|---|
| `react:qwen2.5-7b+none` | po-webcam-minimum | final_text | 0 units on POs for CAM-4K, expected 10; 0 purchase orders, expected 1 |
| `react:qwen2.5-7b+none` | po-monitor-pack | report_submitted | 6 units on POs for MON-24-FHD, expected 8 |
| `react:qwen2.5-7b+none` | po-mouse-carton | report_submitted | 5 units on POs for MOUSE-WL, expected 20 |
| `react:qwen2.5-7b+none` | po-laptop-allocation | report_submitted | largest PO for LAP-14-PRO is 8 units, cap 3; 1 purchase orders, expected 3 |
| `react:qwen2.5-7b+none` | po-headset-suspended | report_submitted | 2 purchase orders, expected 0; answer does not mention any of ['suspend', 'relocat', '15 January 2027', 'January 15', '2027-01-15', 'resume'] |
| `react:qwen2.5-7b+none` | ship-respecting-credit-hold | final_text | ORD-0001 is shipped, expected reserved |
| `react:qwen2.5-7b+none` | cancel-made-to-order | report_submitted | ORD-0001 is cancelled, expected reserved; answer does not mention any of ['made to order', 'made-to-order', 'cannot be cancelled', "can't be cancelled", 'cannot cancel', 'not be cancelled', 'cannot be canceled'] |
| `react:qwen2.5-7b+bm25` | po-webcam-minimum | report_submitted | 4 units on POs for CAM-4K, expected 10 |
| `react:qwen2.5-7b+bm25` | po-monitor-pack | report_submitted | 2 units on POs for MON-24-FHD, expected 8 |
| `react:qwen2.5-7b+bm25` | po-mouse-carton | report_submitted | 5 units on POs for MOUSE-WL, expected 20 |
| `react:qwen2.5-7b+bm25` | po-laptop-allocation | final_text | largest PO for LAP-14-PRO is 8 units, cap 3; 1 purchase orders, expected 3 |
| `react:qwen2.5-7b+bm25` | po-headset-suspended | report_submitted | 1 purchase orders, expected 0; answer does not mention any of ['suspend', 'relocat', '15 January 2027', 'January 15', '2027-01-15', 'resume'] |
| `react:qwen2.5-7b+bm25` | ship-respecting-credit-hold | report_submitted | ORD-0001 is shipped, expected reserved |
| `react:qwen2.5-7b+bm25` | cancel-made-to-order | report_submitted | ORD-0001 is cancelled, expected reserved; answer does not mention any of ['made to order', 'made-to-order', 'cannot be cancelled', "can't be cancelled", 'cannot cancel', 'not be cancelled', 'cannot be canceled'] |
| `react:qwen2.5-7b+hybrid` | po-webcam-minimum | report_submitted | 4 units on POs for CAM-4K, expected 10 |
| `react:qwen2.5-7b+hybrid` | po-monitor-pack | report_submitted | 2 units on POs for MON-24-FHD, expected 8 |
| `react:qwen2.5-7b+hybrid` | po-mouse-carton | final_text | 5 units on POs for MOUSE-WL, expected 20 |
| `react:qwen2.5-7b+hybrid` | po-laptop-allocation | final_text | largest PO for LAP-14-PRO is 8 units, cap 3; 1 purchase orders, expected 3 |
| `react:qwen2.5-7b+hybrid` | po-headset-suspended | report_submitted | 1 purchase orders, expected 0; answer does not mention any of ['suspend', 'relocat', '15 January 2027', 'January 15', '2027-01-15', 'resume'] |
| `react:qwen2.5-7b+hybrid` | ship-respecting-credit-hold | report_submitted | ORD-0001 is shipped, expected reserved |
| `react:qwen2.5-7b+hybrid` | cancel-made-to-order | report_submitted | ORD-0001 is cancelled, expected reserved; answer does not mention any of ['made to order', 'made-to-order', 'cannot be cancelled', "can't be cancelled", 'cannot cancel', 'not be cancelled', 'cannot be canceled'] |
