# CMS benchmark model tournament

Retrospective research on revised public CMS files. This is not independent prospective or clinic-margin validation.

Selection: 2024 chronological forecasts. Evaluation: 2025-2026 chronological forecasts. The selected model is chosen using only the selection period. Candidate families were specified after earlier dataset exploration.

| Model | 2024 selection MAPE | 2025-2026 evaluation MAPE | Drop >=5% recall |
| --- | ---: | ---: | ---: |
| half_median_return_4 | 3.4611% | 7.3149% | 0.04545454545454545454545454545 |
| theil_sen_damped_4 | 3.4956% | 7.1530% | 0.1818181818181818181818181818 |
| no_change | 4.0033% | 7.6381% | 0 |
| half_last_return | 4.0278% | 8.0642% | 0.1363636363636363636363636364 |
| median_return_8 | 4.0935% | 7.7310% | 0.1818181818181818181818181818 |
| median_return_4 | 4.1009% | 7.5528% | 0.1818181818181818181818181818 |
| linear_level_4 | 4.4612% | 6.2284% | 0.5 |
| last_return | 4.9057% | 9.6365% | 0.2272727272727272727272727273 |
| mean_level_3 | 6.9137% | 9.9675% | 0.1818181818181818181818181818 |
| ewma_03 | 13.7925% | 12.6918% | 0.04545454545454545454545454545 |

Selected model: half_median_return_4. Evaluation beats no change: True.

The operational decision engine continues to use known published rates whenever available. Forecast results do not automatically set a practice contract or clinical decision.
