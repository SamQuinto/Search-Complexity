# Study 3 payoff tables and study materials

The two versions have the same three roles and nine issues, with two options per issue. The payoffs differ between versions. Each table has four offers that give all three roles positive points.

- [Low search complexity role files](study3_low_search_complexity.json) and [high search complexity role files](study3_high_search_complexity.json) contain the instructions and points participants saw.
- The [payoff inputs](payoff_inputs.json) list each role's points for both options on each issue, in the order used to score offers. The [scaling record](payoff_scaling.md) explains how the points were converted to payments.
- The [post-task survey](post_task_survey.yaml) contains two ratings and an open feedback field.

To check the task files, run `python -m scripts.validate_materials` from the study folder using the replication Python environment. [Run instructions](../README.md)

## Rebuild the payoff design

The [template](design_preference_template.csv) fixes which roles gain or lose points for the second option on each issue. The first option is worth zero. The generation code draws the size of each gain or loss independently from a uniform distribution between 0 and 1 and applies the sign from the template.

The original design kept tables with 1–10 mutually beneficial offers, with some batches using narrower limits. None of those offers can use the second option on more than five issues. At least one of the mutually beneficial offers with the highest total payoff must use it on exactly five. The lowest role average across mutually beneficial offers must be at least 70% of the highest role average, and every party must receive at least 5% of the total payoff of each mutually beneficial offer. The code also checks three limits on payoff inequality: the mean and maximum normalized Gini across mutually beneficial offers (0.55 and 0.75), and the mean Atkinson index (0.45).

The [generation record](design_generation.csv.gz) gives the seed and the numbered position in the random sequence for each negotiation structure kept in the design, along with its batch's bargaining zone limits. A seed restarts the same random sequence. Code block 1.1.2 uses those positions to regenerate the 10,000 retained tables, verifies the constraints, and compares the values with the [archived unscaled payoffs](design_pool_draws.csv.gz). It then scales each table so the highest individual payoff in its bargaining zone is 9 points, and checks the [archived scaled payoffs and scores](design_pool.csv.gz).

The [design inputs](design_inputs.json) record the six saved pairs, the pair used, and the bonus multipliers. The [simulation inputs](design_simulation_counts.csv) retain the settings, seeds, and agreement counts for the six shortlisted payoff tables.

The [notebook](../03_experiment_replication.ipynb#design) loads the saved design outputs by default. To reproduce them, uncomment `rebuild_design(materials, output)` in code block 1.1.2. Allow a few minutes. The code saves the regenerated payoff tables and the scores for each structure, reruns the shortlisted simulations, and repeats the checks on bonus scaling.

## Replay the dashboard ranking

The [dashboard export](design_pair_candidates.csv) includes every indexed pair with four mutually beneficial offers in each structure in the saved design database. The notebook applies the rule below to the export, selects the top pair, and checks it against the pair used in the study.

The [ranking code](../scripts/design.py) keeps pairs with different search complexity, an agreement difference in the expected direction under all three simulation summaries, and an absolute difference of at most 0.15 on each of the dashboard's two payoff summaries. The first summary compares how strongly roles' interests conflict. The second compares the gains possible from trading across issues. Both structures must pass the dashboard's payoff-balance screens. These check how similarly the roles fare on average and how uneven the payoffs can be within mutually beneficial offers. The thresholds are written in the code.

The automatic choice maximizes the smallest predicted agreement gap across the three summaries. The dashboard breaks ties by preferring a larger gap across all settings, lower projected recruitment cost, then greater separation in complexity percentiles. The [saved shortlist comparison](../outputs/design_shortlist.csv) remains available for context.
