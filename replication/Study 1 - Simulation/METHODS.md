# Study 1 methods and formulas

[Back to the notebook](01_simulation_replication.ipynb)

## Score the payoff tables

An offer `x = (x₁,…,xₘ)` picks one option on each of `m` issues. Let `Ω` be all possible offers. In the binary grid, `|Ω| = 2ᵐ`. The payoff to party `i` is `uᵢ(x) = Σⱼ wᵢⱼ(xⱼ)`, adding the points for that party across issues. The payoff from ending without agreement is `rᵢ`.

- **Bargaining zone.** A party's approval indicator is `Iᵢ(x) = 1{uᵢ(x) ≥ rᵢ}`. Let `A(x) = Σᵢ Iᵢ(x)`. In the generated grid, an offer is in the bargaining zone `Z` when every party approves. The named cases follow the approval rules in their payoff files. Size is `|Z|` and share is `|Z| / |Ω|`.
- **Search complexity.** Let `S(x)` count the issues on which the selected option gives every party their best payoff on that issue. A change on one issue improves an offer if it raises `A(x)`, or if approvals are tied and it raises `S(x)`. The code starts from all offers in `Z`, works backwards along these changes, and records the set `R` that can reach `Z`. Search complexity is `1 − |R| / |Ω|`.

The *'grid.py'* script ([`scripts/grid.py`](scripts/grid.py)) uses 1,000 base tables and takes the relevant parties and issues from each one for every combination. The added parties and issues beyond the original ten are generated from a separate recorded random sequence. The code saves the grids, scores, and a check using integer cents for the payoffs.

## Compare agreement rates

For structure `i`, the run counts give `yᵢ = 100 × agreementsᵢ / runsᵢ`. The *'paper.py'* script ([`scripts/paper.py`](scripts/paper.py)) links those counts to the payoff tables and fits two ordinary least squares comparisons with **statsmodels**.

- **Pooled model.** Within each combination of parties and issues `g`, standardize complexity as `Cᵢ* = (Cᵢ − mean_g(C)) / sd_g(C)`. With bargaining zone share `Bᵢ`, the model is `yᵢ = α_g + β_g Bᵢ + γ Cᵢ* + εᵢ`. Each combination has its own intercept and slope for bargaining zone share. The same base table can appear more than once, so uncertainty is clustered by base table.
- **Fixed bargaining zone size.** In the six-party, ten-issue subset with two acceptable offers, the model is `yᵢ = α + γ Cᵢ* + εᵢ`. Complexity is standardized within that subset. This fit uses HC3 standard errors to allow for unequal outcome variance.

The estimate `γ` is the change in agreement rate, in percentage points, per standard deviation of search complexity. The p values and 95% intervals use the t distribution with the standard errors for each fit.

## Rerun an original simulation

The *'negotiation_search_engine.py'* script ([`scripts/supporting/negotiation_search_engine.py`](scripts/supporting/negotiation_search_engine.py)) generates payoff tables and simulates offer sequences. The analysis normally reads the saved run totals. From this study's folder, run `python -m scripts.paper --replay STRUCTURE_ID` to regenerate the runs for an ID from the count files and check the saved agreement total. Use `--replay all` to replay every structure. That full replay takes substantially longer than the notebook.
