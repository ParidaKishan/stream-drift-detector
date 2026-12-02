# evaluation

30 seeds per scenario (not used for tuning), 20,000 events each, drift starts at 10,000. ~23,212 events/s.

| scenario | detected | median delay | worst delay | first test to fire | false alarms |
|---|---|---|---|---|---|
| none | - | - | - | - | 0 |
| mean_shift | 30/30 | 150 | 225 | cusum | 0 |
| variance_shift | 30/30 | 750 | 750 | psi_ks | 0 |
| category_shift | 30/30 | 500 | 500 | psi_chi2 | 0 |
| null_spike | 30/30 | 250 | 250 | null_rate | 0 |
| schema_change | 30/30 | 1 | 1 | schema_type_change | 0 |
