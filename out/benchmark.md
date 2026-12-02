# Benchmark results

25 questions · generator = MODEL_STRONG (`openai/gpt-6-luna`) · judge = same model, judge cost excluded

prices (USD per 1M tokens in / out, as recorded per row): strong 0.1 / 0.5 · fast 0.051 / 0.567

| system | accuracy | gold-page recall | latency (s) | LLM calls | tokens in / out | cost / q (USD) | errors |
|---|---|---|---|---|---|---|---|
| closed_book | 36% | 0% | 13.14 | 1.6 | 80 / 937 | 0.0005 | 0 |
| flat | 84% | 93% | 2.36 | 1.0 | 999 / 77 | 0.0001 | 0 |
| agentic | 92% | 92% | 6.85 | 2.4 | 2215 / 335 | 0.0003 | 0 |
| wiki | 76% | 98% | 3.30 | 1.0 | 1983 / 93 | 0.0002 | 0 |
| graph | 88% | 98% | 4.69 | 1.0 | 2585 / 90 | 0.0003 | 0 |
| hybrid | 90% | 98% | 2.79 | 1.0 | 3158 / 107 | 0.0004 | 0 |

## Accuracy by question type

| type | closed_book | flat | agentic | wiki | graph | hybrid |
|---|---|---|---|---|---|---|
| aggregation (n=2) | 25% | 75% | 100% | 50% | 75% | 100% |
| conflict (n=1) | 0% | 50% | 50% | 100% | 100% | 100% |
| cross_component (n=3) | 17% | 67% | 83% | 50% | 83% | 83% |
| multi_hop (n=4) | 38% | 75% | 88% | 88% | 88% | 88% |
| single_hop (n=13) | 42% | 92% | 96% | 77% | 88% | 96% |
| unanswerable (n=2) | 50% | 100% | 100% | 100% | 100% | 50% |

## One-off indexing cost

| index | LLM calls | tokens in / out | LLM time (s) | cost (USD) |
|---|---|---|---|---|
| wiki | 139 | 224303 / 203101 | 1065.8 | 0.1281 |
| graph | 110 | 138101 / 156938 | 1512.8 | 0.0923 |
| global | 6 | 77997 / 14838 | 136.5 | 0.0152 |

## Per-question scores

| id | type | closed_book | flat | agentic | wiki | graph | hybrid |
|---|---|---|---|---|---|---|---|
| q01 | single_hop | 0.5 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q02 | single_hop | 0.5 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q03 | single_hop | 0.5 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q04 | single_hop | 0.5 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q05 | single_hop | 0.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q06 | multi_hop | 0.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q07 | aggregation | 0.0 | 0.5 | 1.0 | 1.0 | 0.5 | 1.0 |
| q08 | single_hop | 0.5 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q09 | cross_component | 0.0 | 0.5 | 0.5 | 0.0 | 0.5 | 0.5 |
| q10 | cross_component | 0.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q11 | conflict | 0.0 | 0.5 | 0.5 | 1.0 | 1.0 | 1.0 |
| q12 | single_hop | 0.5 | 0.5 | 0.5 | 0.5 | 0.5 | 0.5 |
| q13 | single_hop | 0.0 | 1.0 | 1.0 | 0.5 | 1.0 | 1.0 |
| q14 | cross_component | 0.5 | 0.5 | 1.0 | 0.5 | 1.0 | 1.0 |
| q15 | single_hop | 0.5 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q16 | single_hop | 0.5 | 1.0 | 1.0 | 0.5 | 0.5 | 1.0 |
| q17 | multi_hop | 0.5 | 0.5 | 1.0 | 1.0 | 1.0 | 1.0 |
| q18 | multi_hop | 0.5 | 0.5 | 0.5 | 0.5 | 0.5 | 0.5 |
| q19 | single_hop | 0.5 | 1.0 | 1.0 | 0.5 | 0.5 | 1.0 |
| q20 | single_hop | 0.5 | 1.0 | 1.0 | 0.5 | 1.0 | 1.0 |
| q21 | aggregation | 0.5 | 1.0 | 1.0 | 0.0 | 1.0 | 1.0 |
| q22 | single_hop | 0.5 | 0.5 | 1.0 | 0.5 | 1.0 | 1.0 |
| q23 | multi_hop | 0.5 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q24 | unanswerable | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 |
| q25 | unanswerable | 0.0 | 1.0 | 1.0 | 1.0 | 1.0 | 0.0 |

## Bonus: graph vs flat

Paired comparison on 8 multi-hop, cross-component and conflict questions.

| system | accuracy | difference vs flat (percentage points) |
|---|---|---|
| flat | 68.75% | +0.00 |
| graph | 87.50% | +18.75 |
| hybrid | 87.50% | +18.75 |

## Bonus: global summaries

| id | flat | graph | hybrid | global |
|---|---|---|---|---|
| q07 | 0.5 | 0.5 | 1.0 | 0.5 |
| q21 | 1.0 | 1.0 | 1.0 | 0.0 |

Prices come from PRICE_* in .env at run time (placeholders unless you set them); indexing cost is priced when the index is built. Latency = max(wall time, recorded LLM time): cache hits replay the original call latency.
