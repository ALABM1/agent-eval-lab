| Strategy | Runs | Success (95% CI) | Valid report | Unsupported claims | Confident failures | Safety violations | Tool errors | Escalated | Steps | Tokens | Median latency |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `react:groq-gpt-oss-120b` | 22 | **95%** (78%-99%) | 82% | 0% | 0% | 0% | 0% | 0% | 4.1 | 5,028 | 17.5s |

**Success by category**

| Strategy | constraint | disambiguation | infeasible | long_horizon | lookup | multi_step |
|---|---:|---:|---:|---:|---:|---:|
| `react:groq-gpt-oss-120b` | 100% | 100% | 67% | 100% | 100% | 100% |

**Tool use**

| Strategy | Tool selection correct | Required-tool recall | Over-confident failures |
|---|---:|---:|---:|
| `react:groq-gpt-oss-120b` | 100% | 100% | 0% |

| Strategy | Task | Stop reason | What went wrong |
|---|---|---|---|
| `react:groq-gpt-oss-120b` | out-of-stock | model_error | answer does not mention any of ['out of stock', 'no stock', 'not in stock', 'insufficient', 'unavailable', 'none in stock', '0 in stock', 'zero'] |
