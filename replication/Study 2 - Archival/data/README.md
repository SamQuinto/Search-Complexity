# Study 2 data

The [notebook](../02_archival_replication.ipynb) combines reported outcomes with the payoff tables used in earlier studies. One analysis row represents an experiment or an independently recruited sample.

| File | What it contains |
| --- | --- |
| [`raw/study_outcomes.csv`](raw/study_outcomes.csv) | Reported agreement rates, counts where available, and source citations. |
| [`raw/component_decisions.csv`](raw/component_decisions.csv) | Which conditions have enough evidence to include. |
| [`processed/regression_data.csv`](processed/regression_data.csv) | The main analysis data, with a `payoff_json` column giving the payoff rules and weights. |
| [`processed/strict_regression_data.csv`](processed/strict_regression_data.csv) | The analysis data under stricter evidence requirements. |

The [payoff materials](../materials/README.md) and [source checks](raw/inventory/payoff_input_issues.csv) record how offers were scored and where the original sources left values uncertain.

[Methods and formulas](../METHODS.md) · [Results](../outputs)
