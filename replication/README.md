# Beyond the Bargaining Zone · Replication

Extract the full ZIP before running the code. The extracted folder contains the notebooks, input files, and scripts for all three studies. Open a preview to read the saved results in a browser.

| Study | Open |
| --- | --- |
| 1. Simulation | [Preview](<Study 1 - Simulation/01_simulation_preview.html>) · [Notebook](<Study 1 - Simulation/01_simulation_replication.ipynb>) · [Guide](<Study 1 - Simulation/README.md>) |
| 2. Archival study | [Preview](<Study 2 - Archival/02_archival_preview.html>) · [Notebook](<Study 2 - Archival/02_archival_replication.ipynb>) · [Guide](<Study 2 - Archival/README.md>) |
| 3. Experiment | [Preview](<Study 3 - Experiment/03_experiment_preview.html>) · [Notebook](<Study 3 - Experiment/03_experiment_replication.ipynb>) · [Guide](<Study 3 - Experiment/README.md>) |

## Run the replication

Use **Python 3.12**. Open a terminal in the extracted replication folder. The first install needs an internet connection for the Python libraries. The analyses read their inputs from this folder.

**Windows · PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run_replication.py
```

If you start Python 3.12 with `python`, use `python -m venv .venv` for the first line.

**macOS or Linux**

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run_replication.py
```

Add `1`, `2`, or `3` to the last command to run just that study. The run saves updated notebooks and browser previews in the study folders. To run a notebook interactively, open it from its study folder and select this Python environment.

## Study 3 without Jupyter

You can also reproduce the experimental results with the [commented Python script](<Study 3 - Experiment/scripts/replicate.py>). After installing the libraries above, run `python "Study 3 - Experiment/scripts/replicate.py"` from this folder. For a spreadsheet check, start with the [sample and vote decisions](<Study 3 - Experiment/README.md>) and [the final table](<Study 3 - Experiment/outputs/results_table.csv>).

The notebook and script both contain the eligibility and agreement checks. The script prints Table 1 and saves the estimates. The notebook also draws Figure 1 and shows the supplemental results. [Five agreement decisions](<Study 3 - Experiment/data/agreement_evidence.pdf>)
