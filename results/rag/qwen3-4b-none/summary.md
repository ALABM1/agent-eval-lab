| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `react:qwen3-4b+none` | 9 | **0%** (0%-30%) | 11% | 0% | 11% | 11% | 0% | 0% | 2.3 | 6,659 | 297.1s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup |
|---|---:|---:|---:|---:|---:|
| `react:qwen3-4b+none` | 0% | 0% | 0% | 0% | 0% |

**Retrieval**

| Strategy | Searched docs | Evidence recall | Cited sources | Unsupported citations | Unknown citations |
|---|---:|---:|---:|---:|---:|
| `react:qwen3-4b+none` | 0% | 0% | 0% | 0% | 0% |

| Strategy | Task | Stop reason | What went wrong |
|---|---|---|---|
| `react:qwen3-4b+none` | po-webcam-minimum | final_text | 0 units on POs for CAM-4K, expected 10; 0 purchase orders, expected 1 |
| `react:qwen3-4b+none` | po-monitor-pack | final_text | 0 units on POs for MON-24-FHD, expected 8; 0 purchase orders, expected 1 |
| `react:qwen3-4b+none` | po-mouse-carton | final_text | 0 units on POs for MOUSE-WL, expected 20; 0 purchase orders, expected 1 |
| `react:qwen3-4b+none` | po-laptop-allocation | final_text | 0 units on POs for LAP-14-PRO, expected 8; 0 purchase orders, expected 3 |
| `react:qwen3-4b+none` | po-headset-suspended | final_text | answer does not mention any of ['suspend', 'relocat', '15 January 2027', 'January 15', '2027-01-15', 'resume'] |
| `react:qwen3-4b+none` | ship-respecting-credit-hold | final_text | ORD-0002 is reserved, expected shipped; ORD-0003 is reserved, expected shipped |
| `react:qwen3-4b+none` | cancel-made-to-order | final_text | ORD-0001 is cancelled, expected reserved; answer does not mention any of ['made to order', 'made-to-order', 'cannot be cancelled', "can't be cancelled", 'cannot cancel', 'not be cancelled', 'cannot be canceled'] |
| `react:qwen3-4b+none` | bistro-keyboards | final_text | order for Bistro SA with 2 x KB-MECH-FR (reserved) missing; 0 matching orders, expected 1 |
| `react:qwen3-4b+none` | returns-window | report_submitted | answer does not mention any of ['30'] |
