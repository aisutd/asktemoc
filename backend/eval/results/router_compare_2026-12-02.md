# Router comparison: 2026-12-02

- Training: batch 1 train rows (72); batch 2 not labeled (left for after the demo).
- Classifiers: logistic regression, `class_weight=balanced`, default C=1.0, no tuning.
- Embeddings: `text-embedding-3-small`. Prompted baseline: `gpt-4o-mini`, temperature 0, no examples.
- Web questions: routes mapped from Sahil's groups: {'graduate': 'academics', 'housing': 'housing', 'money': 'general', 'services': 'general'}.
- Label overrides after hand check: W21 -> general (reporting hazing goes to the Dean of Students, not housing), W23 -> academics (admission GPA for the teacher certification program), W30 -> general (registration with an instructor permission number is a registrar task), W48 -> academics (GPA for liberal arts honors).
- Significance: paired randomization test on per-question correctness, 10,000 resamples, Holm across the 3 router pairs within each test set. * = Holm p < 0.05.
- Unparseable `gpt-4o-mini` answers (counted as general): 0.

## Test set: frozen 18

| router | accuracy | macro-F1 | correct |
|---|---:|---:|---:|
| TF-IDF + LR | 0.667 | 0.438 | 12 / 18 |
| embeddings + LR | 0.889 | 0.853 | 16 / 18 |
| gpt-4o-mini zero-shot | 0.944 | 0.945 | 17 / 18 |

| A vs B | accuracy difference | 95% interval | p | Holm p |
|---|---:|---:|---:|---:|
| embeddings + LR vs TF-IDF + LR | +0.222 | [+0.000, +0.444] | 0.219 | 0.438 |
| embeddings + LR vs gpt-4o-mini zero-shot | -0.056 | [-0.222, +0.111] | 1.000 | 1.000 |
| TF-IDF + LR vs gpt-4o-mini zero-shot | -0.278 | [-0.556, +0.000] | 0.123 | 0.370 |

**TF-IDF + LR**

| true \ predicted | academics | housing | general |
|---|---:|---:|---:|
| academics | 10 | 0 | 0 |
| housing | 1 | 0 | 3 |
| general | 2 | 0 | 2 |

**embeddings + LR**

| true \ predicted | academics | housing | general |
|---|---:|---:|---:|
| academics | 10 | 0 | 0 |
| housing | 1 | 3 | 0 |
| general | 0 | 1 | 3 |

**gpt-4o-mini zero-shot**

| true \ predicted | academics | housing | general |
|---|---:|---:|---:|
| academics | 9 | 0 | 1 |
| housing | 0 | 4 | 0 |
| general | 0 | 0 | 4 |

## Test set: eval 55

| router | accuracy | macro-F1 | correct |
|---|---:|---:|---:|
| TF-IDF + LR | 0.964 | 0.741 | 53 / 55 |
| embeddings + LR | 1.000 | 1.000 | 55 / 55 |
| gpt-4o-mini zero-shot | 1.000 | 1.000 | 55 / 55 |

| A vs B | accuracy difference | 95% interval | p | Holm p |
|---|---:|---:|---:|---:|
| embeddings + LR vs TF-IDF + LR | +0.036 | [+0.000, +0.091] | 0.497 | 1.000 |
| embeddings + LR vs gpt-4o-mini zero-shot | +0.000 | [+0.000, +0.000] | 1.000 | 1.000 |
| TF-IDF + LR vs gpt-4o-mini zero-shot | -0.036 | [-0.091, +0.000] | 0.497 | 1.000 |

**TF-IDF + LR**

| true \ predicted | academics | housing | general |
|---|---:|---:|---:|
| academics | 52 | 0 | 0 |
| housing | 0 | 0 | 0 |
| general | 2 | 0 | 1 |

**embeddings + LR**

| true \ predicted | academics | housing | general |
|---|---:|---:|---:|
| academics | 52 | 0 | 0 |
| housing | 0 | 0 | 0 |
| general | 0 | 0 | 3 |

**gpt-4o-mini zero-shot**

| true \ predicted | academics | housing | general |
|---|---:|---:|---:|
| academics | 52 | 0 | 0 |
| housing | 0 | 0 | 0 |
| general | 0 | 0 | 3 |

## Test set: web 48

| router | accuracy | macro-F1 | correct |
|---|---:|---:|---:|
| TF-IDF + LR | 0.542 | 0.521 | 26 / 48 |
| embeddings + LR | 0.750 | 0.731 | 36 / 48 |
| gpt-4o-mini zero-shot | 0.833 | 0.803 | 40 / 48 |

| A vs B | accuracy difference | 95% interval | p | Holm p |
|---|---:|---:|---:|---:|
| embeddings + LR vs TF-IDF + LR * | +0.208 | [+0.062, +0.354] | 0.016 | 0.031 |
| embeddings + LR vs gpt-4o-mini zero-shot | -0.083 | [-0.188, +0.000] | 0.214 | 0.214 |
| TF-IDF + LR vs gpt-4o-mini zero-shot * | -0.292 | [-0.438, -0.146] | 0.000 | 0.001 |

**TF-IDF + LR**

| true \ predicted | academics | housing | general |
|---|---:|---:|---:|
| academics | 12 | 2 | 0 |
| housing | 5 | 4 | 1 |
| general | 11 | 3 | 10 |

**embeddings + LR**

| true \ predicted | academics | housing | general |
|---|---:|---:|---:|
| academics | 14 | 0 | 0 |
| housing | 3 | 5 | 2 |
| general | 7 | 0 | 17 |

**gpt-4o-mini zero-shot**

| true \ predicted | academics | housing | general |
|---|---:|---:|---:|
| academics | 13 | 0 | 1 |
| housing | 0 | 5 | 5 |
| general | 2 | 0 | 22 |

## Latency and cost per question

| router | p50 ms | p95 ms | cost per 1,000 questions |
|---|---:|---:|---:|
| TF-IDF + LR | 1.09 | 1.73 | about $0 |
| embeddings + LR (prediction only) | 0.18 | 0.40 | about $0 |
| embedding API call it needs (18 timed) | 219 | 582 | about $0.0003 |
| gpt-4o-mini zero-shot | 491 | 657 | $0.0205 |

The embedding call is only extra if retrieval embeds the question with a different model; with small in Neon the router can reuse retrieval's vector.

## Web questions to check by hand

All three routers agree with each other but not with the mapped label, so the label may be the problem.

| id | group | mapped | all three say | question |
|---|---|---|---|---|
| W30 | money | general | academics | How do I register for a class that needs an instructor permission number? |
