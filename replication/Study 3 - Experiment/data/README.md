# Study 3 data

Start with the [replication notebook](../03_experiment_replication.ipynb). [Part 2](../03_experiment_replication.ipynb#data-preparation) shows how we combined the study records. [Part 3](../03_experiment_replication.ipynb#outcomes) shows the results.

| File | What's in it |
| --- | --- |
| [De-identified Empirica tables](raw/empirica_tables.json) | Experiment records for groups, participants, offers, and the timing of preparation and negotiation. Test links, incomplete groups, and other groups screened out by the analysis are still represented. |
| [Evidence from the archive](analysis_evidence.json) | Earlier exposure, documented interruptions, and activity confirmed separately from saved offers and votes. |
| [Saved votes for review](agreement_review_evidence.json) | The vote records and timing used to check recording errors. [Participant reports](agreement_case_notes.md) gives the messages and their times. |
| [Group checks](../outputs/group_checks.csv) | One row per exported group record with the eligibility and activity checks. |
| [Scored groups](processed/trials.csv) | One row per group that enters a comparison, with its offer history and outcomes. |
| [Results](../outputs/comparisons.csv) | Counts, rates, differences, intervals, and tests. |

## How the source tables were shared

We scoped the export to the two versions used in this experiment, kept the fields needed for analysis, replaced identifiers consistently across tables, and shifted saved times by the same amount. We removed names, URLs, session identifiers and free text. The [de-identification code](../scripts/deidentify_empirica.py) does not pick the analysis groups, judge votes or score offers.

The notebook uses the [saved vote evidence](agreement_review_evidence.json) to check whether the app recorded agreements. The [participant reports](agreement_case_notes.md) document technical problems in the three restored agreements. Original exports and transcripts are held in the restricted archive.


## Earlier sessions

The earlier-exposure file marks a group for exclusion when any member opened role materials in an earlier session of the experiment, made an offer or voted in an earlier session, or opened pilot role materials and checked in during live negotiation. Matching alone, or opening pilot role materials with no live check-in, offer, or vote, still allows a participant's later group to qualify. The shared file contains the resulting flags. The links to earlier participant records are held in the restricted archive.
