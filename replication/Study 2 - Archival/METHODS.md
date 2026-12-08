# Study 2 methods and formulas

[Back to the notebook](02_archival_replication.ipynb)

## Score and combine study conditions

Let `Ω` be the offers allowed by an exercise, and let `Iᵢ(x)` indicate whether party `i` would accept offer `x`. For numerical payoffs, the main analysis defines `Iᵢ(x) = 1{uᵢ(x) > rᵢ}`, with `rᵢ` the payoff from ending without agreement. When the source specifies an acceptance rule directly, the code uses that rule.

- **Bargaining zone.** `A(x) = Σᵢ Iᵢ(x)`. With required vote count `q` and a list of parties whose approval is required, `x` is in the zone `Z` if `A(x) ≥ q` and those parties all approve. The analysis uses `B = |Z| / |Ω|`. The manuscript calls this proportional measure bargaining zone size.
- **Search complexity.** Let `S(x)` count the issues for which all roles get their best available option when the other choices are held fixed. A one-issue change improves an offer when it increases `A(x)`, or when `A(x)` ties and it increases `S(x)`. If a share `r` of the relevant starting offers can reach `Z` through those changes, search complexity is `C = 1 − r`. The code uses the start set, scoring rules, and grids recorded for each source. The votes-only check drops the shared-preference tie-break. The inclusive check uses `uᵢ(x) ≥ rᵢ` for numeric payoffs.

The *'unanimous_paths.py'* script ([`scripts/supporting/unanimous_paths.py`](scripts/supporting/unanimous_paths.py)) scores the paths. The *'prepare_data.py'* script ([`scripts/supporting/prepare_data.py`](scripts/supporting/prepare_data.py)) combines conditions into one row per experiment or independently recruited sample. If every condition has a positive negotiation count `n_c`, its weight is `w_c = n_c / Σ_c n_c`. Otherwise each condition gets equal weight. The combined agreement rate is `Σ_c w_c a_c`, with `a_c` the recorded agreement rate in condition `c`. When the exact counts are available, this equals total agreements divided by total negotiations. The same weights combine the structural measures and controls.

## Estimate the agreement models

For observation `i`, let `yᵢ` be its agreement rate, `Cᵢ` its search complexity, and `Bᵢ` its bargaining zone share. A continuous predictor is standardized as `xᵢ* = (xᵢ − mean(x)) / sd(x)`, using the standard deviation in the fitted sample. The full model is `yᵢ = α + β_C Cᵢ* + β_B Bᵢ* + θᵀXᵢ + εᵢ`. `Xᵢ` includes issue count, party count, compatible issue count, an automated counterpart, and an agreement rule allowing less than unanimity. The count controls are standardized. The last two controls keep their original scales.

The *'analysis.py'* script ([`scripts/supporting/analysis.py`](scripts/supporting/analysis.py)) fits ordinary least squares in **statsmodels**, reports HC3 standard errors, and calculates two-sided t tests and 95% confidence intervals. Other models omit one measure or the controls. The weighted check uses negotiation counts as weights across observations. The bootstrap samples entire observations with replacement and uses the 2.5th and 97.5th percentiles of the resulting estimates. The code also reruns the analysis omitting one observation at a time.

The *'paper.py'* script ([`scripts/paper.py`](scripts/paper.py)) calls these steps and writes the manuscript tables. The *'reservation_sensitivity.py'* script ([`scripts/supporting/reservation_sensitivity.py`](scripts/supporting/reservation_sensitivity.py)) varies documented thresholds and writes Table C5.
