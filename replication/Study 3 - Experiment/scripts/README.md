# Study 3 code

[Standalone analysis](replicate.py) · [Notebook](../03_experiment_replication.ipynb) · [Saved results](../outputs/results_table.csv)

Run `python scripts/replicate.py` from the study folder. The notebook and script each include the same analytical functions. Either can run without the other. The comments in [replicate.py](replicate.py) follow the three parts of the notebook.

| Step | Where to look |
| --- | --- |
| Generate the 10,000 structures and rank the pairs | [design.py](design.py) and [negotiation_as_search_model.py](negotiation_as_search_model.py) |
| Enumerate the payoffs, find the bargaining zone and calculate search complexity | [score_offers.py](score_offers.py) |
| Recreate `vote_events.csv` from the final export and earlier server saves | [rebuild_votes.py](rebuild_votes.py), called by both routes. Use `python scripts/rebuild_votes.py --check` for a comparison without writing files. |
| Check earlier participation, role access and votes on the same terms | Part 2 of the [notebook](../03_experiment_replication.ipynb) or [script](replicate.py) |
| Produce Table 1, pool the seven waves and estimate six indirect associations in both samples | Part 3 of either version |
| Draw Figure 1 and display the supplementary tables | [Notebook](../03_experiment_replication.ipynb) |
| Execute the notebook and save the HTML preview | [run_notebook.py](run_notebook.py) |

The two other scripts support preparation and verification. [deidentify_empirica.py](deidentify_empirica.py) documents the steps that require the private downloads. They have already been applied. [validate_materials.py](validate_materials.py) checks the participant materials against the payoff calculations. Run `python -m scripts.validate_materials` from the study folder to repeat that check.
