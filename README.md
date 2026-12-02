# stream-drift-detector

Watches a stream of events and alerts when the data drifts: a column's distribution shifts, its mean moves, nulls spike, or the schema changes.

First 2,000 events = baseline. After that:
- **schema check** on every event (missing field, new field, type change)
- **CUSUM** on every numeric column (catches mean shifts fast)
- every 250 events, the last 1,000 events vs the baseline: **PSI + KS** (numeric), **PSI + chi-square** (categorical), **null-rate z-test**

Alerts go to sqlite + a jsonl file.

## results

30 seeds I didn't tune on, 20k events each, drift starts at 10k:

| scenario | detected | median delay | false alarms |
|---|---|---|---|
| none | - | - | 0 |
| mean shift | 30/30 | 150 events | 0 |
| variance shift | 30/30 | 750 | 0 |
| category shift | 30/30 | 500 | 0 |
| null spike | 30/30 | 250 | 0 |
| schema change | 30/30 | 1 | 0 |

~21k events/sec on my laptop. Full table in `results/evaluation.md`.

## things that went wrong
- CUSUM on raw values kept false alarming on `distance_km` (it's skewed). Running it on means of 25 values fixed that.
- After that it still false alarmed on new seeds, because the baseline mean is only an estimate from 2k events. Bumped `k` from 0.5 to 0.75, then evaluated on seeds I hadn't touched.

## run

```
pip install -r requirements.txt
python -m drift_detector --scenario category_shift
python scripts/evaluate.py
python -m unittest discover tests
```

Kafka (optional, not really tested): `docker compose up -d`, `pip install -r requirements-kafka.txt`, then `scripts/produce_to_kafka.py` in one terminal and `python -m drift_detector --source kafka` in another.

TODO: rolling baseline for seasonal data, FDR correction when there are lots of columns.

## paper

wrote up the method and results as a short paper: [docs/paper.pdf](docs/paper.pdf)
