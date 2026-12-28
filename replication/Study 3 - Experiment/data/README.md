# Study 3 data

Start with the [replication notebook](../03_experiment_replication.ipynb). [Part 2](../03_experiment_replication.ipynb#data-preparation) shows how to combine the Empirica tables. [Part 3](../03_experiment_replication.ipynb#outcomes) shows the results.

| File | What's in it |
| --- | --- |
| [Dated Empirica exports](raw/) | One folder per original export. The CSVs include groups, participants, offers, votes and stages, including rows left out of the analysis. |
| [Export list](empirica_exports.json) | The order of the downloads, their role in the merge, and the start of the experiment on the de-identified timeline. |
| [Earlier participation](prior_exposure.csv) | One row for each group with a returning participant. The last column shows whether excluding that group changes the sample. |
| [Eligibility and activity checks](analysis_evidence.json) | Earlier exposure, documented interruptions, and activity confirmed separately from saved offers and votes. |
| [Vote event times](vote_timing_evidence.json) | De-identified event times for offers with saved unanimous acceptance. |
| [Saved votes for review](agreement_review_evidence.json) | Votes and timing used to check recording errors. The [participant reports](participant_reports.csv) give the messages and their times. |
| [Group checks](../outputs/group_checks.csv) | One row per group in the Empirica data with the eligibility and activity checks. |
| [Scored groups](processed/trials.csv) | One row per group considered for analysis, with its offer history, eligibility checks, and outcomes. `vote_agreement` is the agreement outcome used in the notebook. |
| [Results](../outputs/comparisons.csv) | Counts, rates, differences, intervals, and tests. |
| [Agreement cross-check](../outputs/agreement_vote_checks.csv) | Group-level vote and app outcomes, and the evidence for the vote decision. [Overall rates](../outputs/agreement_vote_rate_comparison.csv) |

## Combine the original exports

The folder dates are the UTC export times. We keep each export's rows in its own folder. The [de-identification script](../scripts/deidentify_empirica.py) replaces IDs, removes fields with personal text, media links and private server data, and shifts saved times by the same amount. Time intervals are preserved.

The [merge script](../scripts/empirica_exports.py) uses the latest saved row for each ID. The script then selects the two experimental treatments from the start of Study 3. The notebook applies the group eligibility rules and writes the group CSV after this step.

The [saved vote evidence](agreement_review_evidence.json) gives vote updates from the Empirica event log used to check agreement. The [participant reports](participant_reports.csv) describe the technical problems.

## How to check earlier participation

We matched Prolific IDs across sessions before removing the IDs. The [earlier participation CSV](prior_exposure.csv) lets you apply those matches without running Python. Repeating the identity match itself requires the private source files.

1. Open [group_checks.csv](../outputs/group_checks.csv). Keep groups with three distinct study participants, a closed session and `opened_instructions = 3`. This last field counts participants with evidence of role access, including the alternative evidence described in Section 2.2 of the notebook.
2. Match the `group` column to [prior_exposure.csv](prior_exposure.csv). Each match should have `prior_exposure = True` in the group checks. Exclude the later group. A participant’s first group stays eligible if it meets the other requirements.
3. Compare the matches with the column `exclusion_changes_sample` in the earlier participation CSV. A group already excluded for lack of role access cannot reduce the sample again.

### How to read the earlier participation CSV

In a yes or no column, 1 means yes and 0 means no evidence was found. Each row describes one later group. We omit individual identifiers.

- **Where did the earlier exposure occur?** `earlier_study` identifies the pilot or main experiment. `earlier_main_group` links to the first group when both sessions were in the main experiment. Pilot groups have no main experiment ID.
- **What did the returning participant do?** The three earlier activity columns show whether they opened their role materials, checked in during negotiation, or made an offer or voted. An offer or vote qualifies in any session. An earlier role opening qualifies in the main experiment. In a pilot, a role opening also needs a live check-in if there was no offer or vote. Waiting for a match alone never qualifies.
- **Does this change the sample?** `members_with_role_access_now` counts members of the later group with evidence of role access. `exclusion_changes_sample = 1` identifies groups that met the other requirements. Five of the twelve groups had fewer than three members with role access. The remaining seven are the only exclusions that change the sample.

For example, X0898 includes someone who had already opened their materials and participated in T155. We keep T155 and exclude X0898. The preregistration rules out earlier pilot participants. Keeping the first appearance in the main experiment is a separate decision to avoid counting the same person twice.
