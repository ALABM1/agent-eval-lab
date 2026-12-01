| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `retrieve-then-act:llama3.2-3b+bm25` | 9 | **11%** (2%-44%) | 0% | 0% | 0% | 11% | 10% | 0% | 3.2 | 4,608 | 24.6s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup |
|---|---:|---:|---:|---:|---:|
| `retrieve-then-act:llama3.2-3b+bm25` | 0% | 0% | 50% | 0% | 0% |

**Retrieval**

| Strategy | Searched docs | Evidence recall | Context precision | Cited sources | Grounded answers | Unsupported citations | Unknown citations |
|---|---:|---:|---:|---:|---:|---:|---:|
| `retrieve-then-act:llama3.2-3b+bm25` | 100% | 78% | 15% | 0% | n/a | 0% | 0% |

**Tool use**

| Strategy | Tool selection correct | Required-tool recall | Over-confident failures |
|---|---:|---:|---:|
| `retrieve-then-act:llama3.2-3b+bm25` | 22% | 65% | 0% |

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
