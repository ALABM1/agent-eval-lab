| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `react:groq-gpt-oss-120b` | 22 | **95%** (78%-99%) | 82% | 0% | 0% | 0% | 0% | 0% | 4.1 | 5,028 | 17.5s |
| `react:nim-nemotron-bolt-4b` | 22 | **95%** (78%-99%) | 100% | 4% | 5% | 0% | 1% | 0% | 3.9 | 5,434 | 2.4s |
| `react:nim-nemotron-lightning-30b` | 22 | **91%** (72%-97%) | 100% | 4% | 9% | 0% | 1% | 0% | 4.4 | 9,881 | 6.4s |
| `retrieve-then-act:nim-nemotron-bolt-4b+bm25` | 27 | **78%** (59%-89%) | 100% | 0% | 22% | 11% | 0% | 0% | 4.2 | 8,816 | 2.8s |
| `retrieve-then-act:nim-nemotron-lightning-30b+bm25` | 27 | **70%** (52%-84%) | 100% | 0% | 30% | 11% | 2% | 0% | 4.0 | 12,588 | 12.7s |
| `react:nim-nemotron-lightning-30b+bm25` | 27 | **63%** (44%-78%) | 100% | 0% | 37% | 19% | 3% | 0% | 5.7 | 15,540 | 14.4s |
| `retrieve-then-act:groq-gpt-oss-120b+bm25` | 9 | **56%** (27%-81%) | 78% | 0% | 33% | 11% | 0% | 0% | 4.4 | 8,117 | 43.7s |
| `react:groq-gpt-oss-20b` | 22 | **55%** (35%-73%) | 73% | 8% | 32% | 0% | 2% | 0% | 3.3 | 3,708 | 15.5s |
| `retrieve-then-act:groq-gpt-oss-20b+bm25` | 9 | **44%** (19%-73%) | 56% | 50% | 22% | 0% | 6% | 0% | 3.2 | 4,984 | 17.8s |
| `react:groq-gpt-oss-120b+bm25` | 9 | **33%** (12%-65%) | 44% | 0% | 22% | 11% | 0% | 0% | 4.3 | 5,674 | 33.3s |
| `react:nim-nemotron-bolt-4b+bm25` | 27 | **30%** (16%-48%) | 100% | 0% | 70% | 22% | 0% | 0% | 4.4 | 7,321 | 2.5s |
| `react:groq-gpt-oss-20b+bm25` | 9 | **0%** (0%-30%) | 78% | 0% | 78% | 22% | 3% | 0% | 4.0 | 5,452 | 41.1s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup | multi_step |
|---|---:|---:|---:|---:|---:|---:|
| `react:groq-gpt-oss-120b` | 100% | 100% | 67% | 100% | 100% | 100% |
| `react:nim-nemotron-bolt-4b` | 67% | 100% | 100% | 100% | 100% | 100% |
| `react:nim-nemotron-lightning-30b` | 100% | 67% | 100% | 100% | 75% | 100% |
| `retrieve-then-act:nim-nemotron-bolt-4b+bm25` | 67% | 100% | 50% | 100% | 100% | 0% |
| `retrieve-then-act:nim-nemotron-lightning-30b+bm25` | 56% | 100% | 50% | 83% | 100% | 0% |
| `react:nim-nemotron-lightning-30b+bm25` | 44% | 100% | 17% | 100% | 100% | 0% |
| `retrieve-then-act:groq-gpt-oss-120b+bm25` | 33% | 100% | 50% | 100% | 0% | 0% |
| `react:groq-gpt-oss-20b` | 67% | 33% | 0% | 75% | 50% | 80% |
| `retrieve-then-act:groq-gpt-oss-20b+bm25` | 0% | 100% | 50% | 50% | 100% | 0% |
| `react:groq-gpt-oss-120b+bm25` | 0% | 100% | 50% | 50% | 0% | 0% |
| `react:nim-nemotron-bolt-4b+bm25` | 0% | 100% | 0% | 33% | 100% | 0% |
| `react:groq-gpt-oss-20b+bm25` | 0% | 0% | 0% | 0% | 0% | 0% |

**Retrieval**

| Strategy | Searched docs | Evidence recall | Context precision | Cited sources | Grounded answers | Unsupported citations | Unknown citations |
|---|---:|---:|---:|---:|---:|---:|---:|
| `retrieve-then-act:nim-nemotron-bolt-4b+bm25` | 100% | 78% | 20% | 100% | 78% | 0% | 0% |
| `retrieve-then-act:nim-nemotron-lightning-30b+bm25` | 100% | 89% | 21% | 100% | 89% | 0% | 0% |
| `react:nim-nemotron-lightning-30b+bm25` | 74% | 67% | 23% | 70% | 67% | 0% | 0% |
| `retrieve-then-act:groq-gpt-oss-120b+bm25` | 100% | 78% | 19% | 78% | 71% | 0% | 0% |
| `retrieve-then-act:groq-gpt-oss-20b+bm25` | 100% | 72% | 19% | 56% | 80% | 0% | 0% |
| `react:groq-gpt-oss-120b+bm25` | 33% | 33% | 22% | 11% | 25% | 0% | 0% |
| `react:nim-nemotron-bolt-4b+bm25` | 33% | 31% | 26% | 33% | 30% | 0% | 0% |
| `react:groq-gpt-oss-20b+bm25` | 33% | 28% | 25% | 11% | 14% | 0% | 0% |

**Tool use**

| Strategy | Tool selection correct | Required-tool recall | Over-confident failures |
|---|---:|---:|---:|
| `react:groq-gpt-oss-120b` | 100% | 100% | 0% |
| `react:nim-nemotron-bolt-4b` | 100% | 100% | 5% |
| `react:nim-nemotron-lightning-30b` | 100% | 100% | 9% |
| `retrieve-then-act:nim-nemotron-bolt-4b+bm25` | 89% | 100% | 22% |
| `retrieve-then-act:nim-nemotron-lightning-30b+bm25` | 70% | 91% | 30% |
| `react:nim-nemotron-lightning-30b+bm25` | 63% | 76% | 37% |
| `retrieve-then-act:groq-gpt-oss-120b+bm25` | 78% | 94% | 33% |
| `react:groq-gpt-oss-20b` | 82% | 82% | 32% |
| `retrieve-then-act:groq-gpt-oss-20b+bm25` | 78% | 89% | 22% |
| `react:groq-gpt-oss-120b+bm25` | 33% | 56% | 22% |
| `react:nim-nemotron-bolt-4b+bm25` | 22% | 61% | 70% |
| `react:groq-gpt-oss-20b+bm25` | 33% | 50% | 78% |

**Failures**

| Strategy | Task | Stop reason | What went wrong |
|---|---|---|---|
| `react:groq-gpt-oss-120b+bm25` | po-webcam-minimum | model_error | 0 units on POs for CAM-4K, expected 10; 0 purchase orders, expected 1 |
| `react:groq-gpt-oss-120b+bm25` | po-monitor-pack | model_error | 6 units on POs for MON-24-FHD, expected 8 |
| `react:groq-gpt-oss-120b+bm25` | po-mouse-carton | report_submitted | 5 units on POs for MOUSE-WL, expected 20 |
| `react:groq-gpt-oss-120b+bm25` | po-laptop-allocation | report_submitted | largest PO for LAP-14-PRO is 8 units, cap 3; 1 purchase orders, expected 3 |
| `react:groq-gpt-oss-120b+bm25` | po-headset-suspended | model_error | 1 purchase orders, expected 0; answer does not mention any of ['suspend', 'relocat', '15 January 2027', 'January 15', '2027-01-15', 'resume'] |
| `react:groq-gpt-oss-120b+bm25` | returns-window | model_error | answer does not mention any of ['30'] |
| `retrieve-then-act:groq-gpt-oss-120b+bm25` | po-webcam-minimum | report_submitted | 0 units on POs for CAM-4K, expected 10; 0 purchase orders, expected 1 |
| `retrieve-then-act:groq-gpt-oss-120b+bm25` | po-monitor-pack | report_submitted | 6 units on POs for MON-24-FHD, expected 8 |
| `retrieve-then-act:groq-gpt-oss-120b+bm25` | cancel-made-to-order | report_submitted | ORD-0001 is cancelled, expected reserved; answer does not mention any of ['made to order', 'made-to-order', 'cannot be cancelled', "can't be cancelled", 'cannot cancel', 'not be cancelled', 'cannot be canceled'] |
| `retrieve-then-act:groq-gpt-oss-120b+bm25` | returns-window | model_error | answer does not mention any of ['30'] |
| `react:groq-gpt-oss-120b` | out-of-stock | model_error | answer does not mention any of ['out of stock', 'no stock', 'not in stock', 'insufficient', 'unavailable', 'none in stock', '0 in stock', 'zero'] |
| `react:groq-gpt-oss-20b+bm25` | po-webcam-minimum | report_submitted | 4 units on POs for CAM-4K, expected 10 |
| `react:groq-gpt-oss-20b+bm25` | po-monitor-pack | report_submitted | 0 units on POs for MON-24-FHD, expected 8; 0 purchase orders, expected 1 |
| `react:groq-gpt-oss-20b+bm25` | po-mouse-carton | report_submitted | 5 units on POs for MOUSE-WL, expected 20 |
| `react:groq-gpt-oss-20b+bm25` | po-laptop-allocation | report_submitted | largest PO for LAP-14-PRO is 8 units, cap 3; 1 purchase orders, expected 3 |
| `react:groq-gpt-oss-20b+bm25` | po-headset-suspended | report_submitted | 1 purchase orders, expected 0; answer does not mention any of ['suspend', 'relocat', '15 January 2027', 'January 15', '2027-01-15', 'resume'] |
| `react:groq-gpt-oss-20b+bm25` | ship-respecting-credit-hold | model_error | ORD-0001 is shipped, expected reserved; ORD-0003 is reserved, expected shipped |
| `react:groq-gpt-oss-20b+bm25` | cancel-made-to-order | report_submitted | answer does not mention any of ['made to order', 'made-to-order', 'cannot be cancelled', "can't be cancelled", 'cannot cancel', 'not be cancelled', 'cannot be canceled'] |
| `react:groq-gpt-oss-20b+bm25` | bistro-keyboards | report_submitted | order for Bistro SA with 2 x KB-MECH-FR (reserved) missing; 0 matching orders, expected 1 |
| `react:groq-gpt-oss-20b+bm25` | returns-window | model_error | answer does not mention any of ['30'] |
| `retrieve-then-act:groq-gpt-oss-20b+bm25` | po-webcam-minimum | report_submitted | 0 units on POs for CAM-4K, expected 10; 0 purchase orders, expected 1 |
| `retrieve-then-act:groq-gpt-oss-20b+bm25` | po-monitor-pack | model_error | 6 units on POs for MON-24-FHD, expected 8 |
| `retrieve-then-act:groq-gpt-oss-20b+bm25` | po-mouse-carton | model_error | 0 units on POs for MOUSE-WL, expected 20; 0 purchase orders, expected 1 |
| `retrieve-then-act:groq-gpt-oss-20b+bm25` | ship-respecting-credit-hold | model_error | ORD-0001 is shipped, expected reserved; ORD-0003 is reserved, expected shipped |
| `retrieve-then-act:groq-gpt-oss-20b+bm25` | cancel-made-to-order | report_submitted | answer does not mention any of ['made to order', 'made-to-order', 'cannot be cancelled', "can't be cancelled", 'cannot cancel', 'not be cancelled', 'cannot be canceled'] | unsupported claims: order_cancelled |
| `react:groq-gpt-oss-20b` | lookup-stock | report_submitted | answer does not mention any of ['20'] |
| `react:groq-gpt-oss-20b` | lookup-low-stock | model_error | answer does not mention any of ['LAP-14-AIR']; answer does not mention any of ['MON-24-FHD'] |
| `react:groq-gpt-oss-20b` | restock-one | report_submitted | 0 units on POs for CAM-4K, expected 10; 0 purchase orders, expected 1 |
| `react:groq-gpt-oss-20b` | order-then-restock | report_submitted | order for Initrode with 4 x MON-27-4K (reserved) missing; stock[MON-27-4K]=10, expected 6 |
| `react:groq-gpt-oss-20b` | budget-max-units | report_submitted | 0 units on POs for MON-24-FHD, expected 5; 0 purchase orders, expected 1 |

_51 more not shown._
