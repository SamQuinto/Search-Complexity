# Beyond the Bargaining Zone

Replication data and Python code for *Beyond the Bargaining Zone: Search Complexity and the Path to Agreement*.

A **bargaining zone** (ZOPA) contains the offers the negotiation’s approval rule would accept. **Search complexity** measures how many starting offers have no route to that zone through successive one-issue improvements. The three studies ask whether the availability of those routes predicts agreement beyond the number of acceptable offers.

| Study | Open the executed notebook | Main inputs |
| --- | --- | --- |
| 1. Agent-based model | [Search complexity and agreement](notebooks/01_simulation.ipynb) | [100,000 payoff configurations](study1_agent_based_model/data/scenario_grid.csv), [simulation counts](study1_agent_based_model/data/paper_generated_counts.csv) and [canonical payoffs](study1_agent_based_model/data/paper_canonical_payoffs.json) |
| 2. Archival analysis | [Agreement in prior human negotiations](notebooks/02_archival.ipynb) | [Coded sources and payoff catalogue](data/README.md) and [analysis CSV](data/regression_data.csv) |
| 3. Randomized experiment | [Agreement in three-person office sharing](notebooks/03_experiment.ipynb) | [De-identified Empirica data](study3_experiment/data/empirica_deidentified.json), [payoff inputs](study3_experiment/data/payoff_inputs.json) and [trial-level CSV](study3_experiment/data/trials.csv) |

The saved notebooks show the results, definitions and checks next to the code that produces them. Study 3 data collection is complete. Its primary result uses the role-opening intention-to-treat rule. The notebook also reproduces the dashboard’s broader exposure rule and shows the effect of using app outcomes alone.

## Run the analyses

Clone this repository or [download the ZIP](https://github.com/SamQuinto/Search-Complexity/archive/refs/heads/main.zip). From the repository root, use Python 3.12 and run:

```bash
python -m pip install -r requirements.txt
python -m study1_agent_based_model.grid_figures
python -m study1_agent_based_model.paper
python -m scripts.paper
python -m study3_experiment.run
```

Or open the three notebooks in Jupyter with the same Python environment and select **Run All**. The first run writes results under `.replication/`. Later runs reuse data and estimates when the inputs, software, code and outputs match. Use `--force` with any analysis command to rebuild. Everything runs locally after installation.

### Study 1

**Search complexity.** Generate 1,000 matched payoff tables at every combination of 2–11 parties and 2–11 issues. The [grid script](study1_agent_based_model/grid.py) computes bargaining-zone size and search complexity for all 100,000 configurations. The [grid summary](study1_agent_based_model/data/grid_summary.csv) gives the mean and zero count for each cell.

| Distributions | Party-by-issue heatmaps |
| --- | --- |
| [Full grid and zero-complexity breakdown](study1_agent_based_model/results/search_complexity_distribution.pdf) | [Mean search complexity](study1_agent_based_model/results/search_complexity_heatmap.pdf) |
| [Two-party and five-party comparison at eight issues](study1_agent_based_model/results/search_complexity_by_party_count.pdf) | [Count at zero search complexity](study1_agent_based_model/results/zero_search_complexity_heatmap.pdf) |

**Simulated agreement.** The [paper script](study1_agent_based_model/paper.py) checks the structure metrics against the agreement archive and estimates the relationship with agreement. The current archive contains 17 party-by-issue combinations under the same one-issue search rule, with 1,000 runs per configuration, plus 100 runs per canonical configuration. Replay one example with `python -m study1_agent_based_model.paper --replay random_01_M=10_N=6`. Pass `all` to replay the 17 million generated runs and 400 canonical runs. The [Study 1 data guide](study1_agent_based_model/README.md) explains how the samples relate.

### Study 2

The [paper script](scripts/paper.py) rebuilds the observation files from coded sources, checks the payoffs, reruns the two main tests and their resampling and leave-one-out checks, and reproduces the original-registration and viable-zone comparisons. See the [archival tables](results/tables/README.md), [statistical checks](results/checks/) and [data guide](data/README.md). The [archival runner](scripts/run.py) also regenerates the source tables, figure and reservation-value checks. [Archival preregistration](https://osf.io/wtgxc)

### Study 3

One row of [the released CSV](study3_experiment/data/trials.csv) represents one group. Read package codes as strings to keep leading zeros. The three stages convert the de-identified export to a trial CSV, reconstruct the joint payoff space and bargaining-zone discovery, and run the statistical comparisons. The [experiment data guide](study3_experiment/README.md) explains the export, reviewed outcomes and inclusion rules. The release contains numerical group records. Participant identities, transcripts, comments and participant-level logs stay in the restricted source archive.
