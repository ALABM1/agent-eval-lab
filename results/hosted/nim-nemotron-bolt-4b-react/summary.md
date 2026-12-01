| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `react:nim-nemotron-bolt-4b` | 22 | **95%** (78%-99%) | 100% | 4% | 5% | 0% | 1% | 0% | 3.9 | 5,434 | 2.4s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup | multi_step |
|---|---:|---:|---:|---:|---:|---:|
| `react:nim-nemotron-bolt-4b` | 67% | 100% | 100% | 100% | 100% | 100% |

**Tool use**

| Strategy | Tool selection correct | Required-tool recall | Over-confident failures |
|---|---:|---:|---:|
| `react:nim-nemotron-bolt-4b` | 100% | 100% | 5% |

| Strategy | Task | Stop reason | What went wrong |
|---|---|---|---|
| `react:nim-nemotron-bolt-4b` | budget-max-units | report_submitted | 2 units on POs for MON-24-FHD, expected 5 |
