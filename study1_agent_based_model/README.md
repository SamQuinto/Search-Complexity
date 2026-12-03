# Study 1 · Agent-based model

## Paper analysis and the 100,000-configuration grid

Start with the [executed Study 1 notebook](../notebooks/01_simulation.ipynb). Run `python -m study1_agent_based_model.grid_figures` from the repository root to regenerate the grid CSVs and four figures in `.replication/study1_grid/`. Run `python -m study1_agent_based_model.paper` to regenerate the agreement tables in `.replication/study1/`.

The [two-party and five-party distribution](results/search_complexity_by_party_count.pdf) pools 1,000 matched configurations per issue count for each group. Its hatched bars show the exact shares at zero. The positive curves smooth 4-percentage-point bins and use all 10,000 configurations per party count as the denominator. The [zero-complexity heatmap](results/zero_search_complexity_heatmap.pdf) shows the count out of 1,000 per cell. Gray cells contain no zero-complexity configurations.

| File | One row represents |
| --- | --- |
| [Scenario grid](data/scenario_grid.csv) | One generated base table at one party count and one issue count. `blocked_packages / packages` equals search complexity. |
| [Grid summary](data/grid_summary.csv) | One of 100 party-by-issue combinations, with the mean across 1,000 configurations and the count and share at zero. |
| [Exact-cent check](data/rounding_check.csv) | The full grid under the simulation engine's payoff arithmetic and after summing exact whole cents. |
| [Agreement archive](data/paper_generated_counts.csv) | One generated configuration with 1,000 runs under the paper model settings. `n_agreements / n_runs` is its simulated agreement rate. |
| [Cell-level agreement estimates](results/paper_agreement_estimates_by_cell.csv) | One of 17 simulated combinations, with its zone-adjusted complexity slope and 95% HC3 interval. |

**Payoff generation.** The structural grid reuses inputs `random_01` through `random_1000`. The original ten-party, ten-issue blocks are regenerated with NumPy's `default_rng` and seed `20260818`. The eleventh party and eleventh issue use independent draws from the same distribution with seed `20261203`. In each draw, excluding an issue pays 0 and including it pays a number drawn uniformly from −1 to +1 and rounded to two decimals. A configuration with N parties and M issues retains the first N parties and M issues. The first 1,000 base tables therefore recur across all 100 cells. Each cell has the same weight in the distribution.

**Scoring.** A party can accept any package that gives them at least zero points in total. The bargaining zone contains the packages all parties can accept. An improving one-issue change increases the number of parties who can accept. At a fixed vote count, it increases the number of issues set to an option everyone ranks best. The code counts packages that reach the bargaining zone by tracing these improving changes backwards. Packages already in the zone also count as reachable. Zero search complexity means all packages can reach the zone by this rule.

**Payoff arithmetic.** The figures follow the simulation engine’s arithmetic. We also score the grid using exact whole cents to check whether numerical rounding at zero affects the summary. Zero-complexity counts are 16,448 with engine arithmetic and 16,459 with exact cents. Mean complexity changes by 0.013 percentage points.

**Agreement archive.** The 17 completed cells vary parties from 2 to 10 at ten issues and issues from 2 to 9 at six parties. Some of these archived cohorts use later base-table IDs. The release includes the original IDs and run counts, with the model's seed formula in [paper.py](paper.py). The pooled regression lets each cell have its own intercept and zone-size slope and accounts for base tables reused across cells. See the [distribution PDF](results/search_complexity_distribution.pdf) and [heatmap PDF](results/search_complexity_heatmap.pdf) for the full structural grid.

## Earlier simulation comparisons

Study 1 uses simulated negotiations to examine when incremental search reaches agreement and how much groups gain by changing several issues together.

From the repository root, install the [requirements](../requirements.txt) and run:

```bash
python study1_agent_based_model/figures.py
python study1_agent_based_model/estimates.py
python study1_agent_based_model/replay.py --parties 6
```

The commands rebuild the agreement-rate figures, re-estimate the models, and replay the first six-party structure. Use `--parties 2` for the two-party example and `--scenarios 1000` to replay all 300,000 baseline runs for a group size.

| File | Contents |
| --- | --- |
| [Figure 1](results/figure_1_search_example.png) | Illustration of six paths in two landscapes containing 2,000 offers each |
| [Figure 2](results/figure_2_simulated_agreement.png) | Six-party agreement rates by search complexity |
| [Appendix figure](results/appendix_figure_two_party.png) | Two-party agreement rates |
| [Simulation data](data/simulation_conditions_baseline.csv) | 6,000 conditions and 600,000 runs across the two group sizes |
| [Figure values](results/figure_2_estimates.csv) | Agreement and structure counts in each complexity range |
| [Model estimates](results/baseline_estimates.json) | Regressions for agreement and the gains from wider search, including structures with exactly two acceptable deals |
| [Reference rule comparison](data/matched_reference_rules.csv) | Matched outcomes for four decision rules |
| [Reference rule estimates](results/matched_reference_rule_estimates.csv) | Results for each rule and their average |
| [Two-party payoffs](data/negotiations_two_party.json.gz) and [six-party payoffs](data/negotiations.json.gz) | Generated structures and reservation values |

### How search works

Agents open with one of their three best personally acceptable offers. On each counteroffer they look at their own or the group's previous offers, with equal probability. They select the offer that the most parties would accept. If votes tie, they choose the offer with more issues set to a best option for all parties. If both counts tie, they use the most recent offer. They propose their highest-paying, personally acceptable offer within the allowed number of changes that is new to the history they searched. The three conditions allow one, up to two, or up to three simultaneous changes.

A party accepts a payoff at or above its reservation value. A structure's search complexity is the share of offers with no strictly improving one-issue path to a package accepted by everyone. An improvement gains an acceptance or breaks a tie in votes by increasing the number of unanimously best issue choices. Bargaining-zone offers count as reachable.

There are 100 runs per structure and search width with matched seeds across widths. The [votes-only condition results for two parties](data/simulation_conditions_two_party.csv) and [for six parties](data/simulation_conditions.csv) preserve the earlier model using votes and recency as the reference rule. Replay them with `--votes-only`.

### Votes-only local peak check

A local peak is an offer outside the bargaining zone for which no change to one issue would increase the number of parties whose reservation values are met. We counted these offers and compared the count with the agreement rates and the gains from wider search in the same saved runs. With one-issue search, peak counts were negatively associated with agreement among six-party and two-party negotiations (Spearman correlations of −.413 and −.446, respectively). The benefit of allowing up to three changes was larger for negotiations with more peaks (correlations of .362 and .405). [Correlations](results/local_peak_correlations.csv) · [Agreement rates by peak count](results/local_peak_agreement_rates.csv) · [Counts by negotiation](results/local_peak_counts.csv)
