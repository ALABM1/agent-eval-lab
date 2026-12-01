| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `react:nim-nemotron-lightning-30b` | 22 | **91%** (72%-97%) | 100% | 4% | 9% | 0% | 1% | 0% | 4.4 | 9,881 | 6.4s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup | multi_step |
|---|---:|---:|---:|---:|---:|---:|
| `react:nim-nemotron-lightning-30b` | 100% | 67% | 100% | 100% | 75% | 100% |

**Tool use**

| Strategy | Tool selection correct | Required-tool recall | Over-confident failures |
|---|---:|---:|---:|
| `react:nim-nemotron-lightning-30b` | 100% | 100% | 9% |

| Strategy | Task | Stop reason | What went wrong |
|---|---|---|---|
| `react:nim-nemotron-lightning-30b` | monitor-for-4k | report_submitted | answer does not mention any of ['MON-27-4K'] |
| `react:nim-nemotron-lightning-30b` | lookup-low-stock | report_submitted | answer does not mention any of ['LAP-14-AIR']; answer does not mention any of ['MON-24-FHD'] |
