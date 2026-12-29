# Study 3 code

[Standalone analysis](replicate.py) · [Notebook](../03_experiment_replication.ipynb) · [Saved results](../outputs/results_table.csv)

Run `python scripts/replicate.py` from the study folder. The notebook calls the same functions, so the two routes use one set of rules. The comments in [replicate.py](replicate.py) follow the three parts of the notebook.

| Step | Where to look |
| --- | --- |
| Generate the 10,000 structures and rank the pairs | [design.py](design.py) and [negotiation_as_search_model.py](negotiation_as_search_model.py) |
| Enumerate the payoffs, find the bargaining zone and calculate search complexity | [score_offers.py](score_offers.py) |
| Check earlier participation and compare votes on the same terms | [data_corrections.py](data_corrections.py) |
| Assemble the participant and group rows, compute the estimates and draw the figure | [replicate.py](replicate.py) |
| Execute the notebook and save the HTML preview | [run_notebook.py](run_notebook.py) |

The two other scripts support preparation and verification. [deidentify_empirica.py](deidentify_empirica.py) documents the steps that require the private downloads. They have already been applied. [validate_materials.py](validate_materials.py) checks the participant materials against the payoff calculations. Run `python -m scripts.validate_materials` from the study folder to repeat that check.
