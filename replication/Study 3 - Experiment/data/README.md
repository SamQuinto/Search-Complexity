# Study 3 data

Start with the [replication notebook](../03_experiment_replication.ipynb). [Part 2](../03_experiment_replication.ipynb#data-preparation) shows how to combine the Empirica tables. [Part 3](../03_experiment_replication.ipynb#outcomes) shows the results.

| File | What's in it |
| --- | --- |
| [Dated Empirica exports](raw/) | One folder per original export. The CSVs include groups, participants, offers, votes and stages, including rows left out of the analysis. |
| [Export list](empirica_exports.json) | The order of the downloads, their role in the merge, and the start of the experiment on the de-identified timeline. |
| [Eligibility and activity checks](analysis_evidence.json) | Earlier exposure, documented interruptions, and activity confirmed separately from saved offers and votes. |
| [Vote event times](vote_timing_evidence.json) | De-identified event times for offers with saved unanimous acceptance. |
| [Saved votes for review](agreement_review_evidence.json) | Votes and timing used to check recording errors. The [participant reports](agreement_case_notes.md) give the messages and their times. |
| [Group checks](../outputs/group_checks.csv) | One row per group in the Empirica data with the eligibility and activity checks. |
| [Scored groups](processed/trials.csv) | One row per group considered for analysis, with its offer history, eligibility checks, and outcomes. `vote_agreement` is the agreement outcome used in the notebook. |
| [Results](../outputs/comparisons.csv) | Counts, rates, differences, intervals, and tests. |
| [Agreement cross-check](../outputs/agreement_vote_checks.csv) | Group-level vote and app outcomes, and the evidence for the vote decision. [Overall rates](../outputs/agreement_vote_rate_comparison.csv) |

## Combine the original exports

The folder dates are the UTC export times. We keep each export's rows in its own folder. The [de-identification script](../scripts/deidentify_empirica.py) replaces IDs, removes fields with personal text, media links and private server data, and shifts saved times by the same amount. Time intervals are preserved.

The [merge script](../scripts/empirica_exports.py) uses the latest saved row for each ID. One backup is marked as excluded during collection. Its groups only enter the merge if they also appear in an included backup. The script then selects the two experimental treatments from the start of Study 3. The notebook applies the group eligibility rules and writes the group CSV after this step.

The [saved vote evidence](agreement_review_evidence.json) gives vote updates from the Empirica event log used to check agreement. The [participant reports](agreement_case_notes.md) describe the technical problems.

## Earlier sessions

The earlier-exposure file marks a group for exclusion when any member opened role materials in an earlier session of the experiment, made an offer or voted in an earlier session, or opened pilot role materials and checked in during live negotiation. Matching alone, or opening pilot role materials with no live check-in, offer, or vote, still allows a participant's later group to qualify. `analysis_evidence.json` contains the resulting flags.
