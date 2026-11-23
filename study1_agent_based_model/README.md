# Study 1 · Agent-based model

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

## How search works

Agents open with one of their three best personally acceptable offers. On each counteroffer they look at their own or the group's previous offers, with equal probability. They select the offer that the most parties would accept. If votes tie, they choose the offer with more issues set to a best option for all parties. If both counts tie, they use the most recent offer. They propose their highest-paying, personally acceptable offer within the allowed number of changes that is new to the history they searched. The three conditions allow one, up to two, or up to three simultaneous changes.

A party accepts a payoff at or above its reservation value. A structure's search complexity is the share of offers with no strictly improving one-issue path to a package accepted by everyone. An improvement gains an acceptance or breaks a tie in votes by increasing the number of unanimously best issue choices. Bargaining-zone offers count as reachable.

There are 100 runs per structure and search width with matched seeds across widths. The [votes-only condition results for two parties](data/simulation_conditions_two_party.csv) and [for six parties](data/simulation_conditions.csv) preserve the earlier model using votes and recency as the reference rule. Replay them with `--votes-only`.

## Votes-only local peak check

A local peak is an offer outside the bargaining zone for which no change to one issue would increase the number of parties whose reservation values are met. We counted these offers and compared the count with the agreement rates and the gains from wider search in the same saved runs. With one-issue search, peak counts were negatively associated with agreement among six-party and two-party negotiations (Spearman correlations of −.413 and −.446, respectively). The benefit of allowing up to three changes was larger for negotiations with more peaks (correlations of .362 and .405). [Correlations](results/local_peak_correlations.csv) · [Agreement rates by peak count](results/local_peak_agreement_rates.csv) · [Counts by negotiation](results/local_peak_counts.csv)
