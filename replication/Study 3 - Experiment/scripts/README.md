# Study 3 code

The [notebook](../03_experiment_replication.ipynb) calls these scripts in the order below. The tables and code can also be opened in the [browser preview](../03_experiment_preview.html).

| Notebook step | Script | What it does |
| --- | --- | --- |
| 1.1–1.2 | [design.py](design.py) | Recreates the original payoff tables, checks the design rules, calculates the two structural measures, ranks the pairs, and scales the selected payoffs for bonuses. |
| 1.1–1.2 | [archived_search_model.py](archived_search_model.py) | Runs simulated negotiations. Start at `prepare_scenario` for offer payoffs and `simulate_once` for the offers and outcome of one run. |
| 2.1 | [deidentify_empirica.py](deidentify_empirica.py) | Replaces IDs, removes personal details, and shifts timestamps while preserving intervals. The notebook loads the export this code produced. |
| 2.2 | [prepare_experiment.py](prepare_experiment.py) and [prepare_trials.py](prepare_trials.py) | Join group members, offers, and timing, apply the sample rules, and write the group CSV. |
| 2.3 | [score_offers.py](score_offers.py) and [review_agreements.py](review_agreements.py) | Calculate payoffs for all possible offers, identify those in the bargaining zone, score each group's outcomes, and check records for recording errors. |
| 3.1 | [run.py](run.py) | Computes rates, differences, confidence intervals, and p values for the two group samples. |

## How search complexity is scored

For every possible offer, the code adds each party's points and counts how many parties would receive more than zero. Offers that give everyone positive points form the bargaining zone. The path check starts from those offers and works backwards. It marks a starting offer as reachable if changing one issue increases the number of parties who would accept and leads to an offer already marked. Search complexity is the share of starting offers left unmarked.

The model uses these same payoff tables. On each turn it chooses an earlier offer according to the saved settings, considers changes within the allowed number of issues, and tries the eligible change that gives the proposer the highest payoff. A run for this study stops at the first mutually beneficial offer or on exhaustion of eligible changes. The [simulation settings and results](../materials/design_simulation_counts.csv) include the random starting values for the runs.
