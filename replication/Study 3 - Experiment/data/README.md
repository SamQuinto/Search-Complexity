# Study 3 data · A guide to checking the analysis

[Notebook](../03_experiment_replication.ipynb) · [Study guide](../README.md) · [Results](../outputs/results_table.csv)

## 1. Reconstruct the sample

Start with [eligibility.csv](eligibility.csv). The 1,580 entries are unique Empirica game IDs, including unfilled places and test sessions. They do not represent 1,580 completed negotiations. Apply these checks in order.

| Check | Groups remaining |
| --- | ---: |
| Three distinct study participants, excluding developer links | 585 |
| A session end or a documented interruption | 563 |
| Evidence of role access for all three members | 358 |
| No one who participated on an earlier visit | 354 |

A participant counts as having opened the materials when `hasSeenReadRoleModal` is true. In seven cases the opening was missing. We inferred access from the combination of a **Let’s Go** click during negotiation, the assigned role and payoff table being available, and a proposal or response. Filter [participant_checks.csv](../outputs/participant_checks.csv) to `role_opening = inferred` to identify those people.

### How to check earlier participation

We matched Prolific IDs across the available pilot and main downloads before replacing the IDs with study codes. [prior_exposure.csv](prior_exposure.csv) lists earlier visits with evidence of a role opening, a check-in during negotiation, a proposal, a response or attributable speech among otherwise eligible groups. Only evidence about the returning person counts. Each row identifies the **later** trial. Two people in T082 had earlier visits, so count distinct trial IDs.

- Mark a row if `offer_or_response` or `verified_sentence` equals 1. Exclude its later trial. The four IDs are **X0025, X0271, X0776 and X0898**. X0025 made one earlier offer. X0271 rejected one earlier proposal and X0776 rejected three. X0898 made one proposal and rejected two in T155. Keep T155 and exclude the later trial. The last column gives the time in seconds from the start of the earlier negotiation to the first proposal the returning person made or answered.
- Keep T082, T200 and T321. Four people had accessed pilot role materials without verified participation in a negotiation. Some made preparation notes. T193 had an earlier browser check-in without a verified action.
- Keep X0204, X0989 and X1172. We previously excluded these groups using role access and a live check-in. The earlier offers and responses do not establish participation by the returning people. No sentence was attributed to either returning participant in the first two pilots. The available audio for X1172’s earlier pilot could not be linked to a particular speaker.

A zero for speech means we could not verify a sentence by that participant. It does not establish silence. The leading letter of a trial ID carries no inclusion rule. The [main guide](../README.md) explains when and why we chose this interpretation.

**Interruptions.** [interruptions.csv](interruptions.csv) lists 11 groups affected by the same interruption. Ten have no negotiation start. T255 has all three submissions and votes. In the JSON, a timestamp beside a false flag may reflect when the flag was first created. Use the flag itself before interpreting the timestamp.

## 2. Read the source data

[empirica.json](raw/empirica.json) contains one copy of each eligible game and the linked Empirica tables. The [preparation script](../scripts/deidentify_empirica.py) shows the privacy edits and how the rows were combined. Identifiers were replaced, dates shifted together, and free text, media links, credentials and private fields removed. Nested lists such as `proposalHistory` are expanded for reading. The shifted calendar dates have no substantive meaning.

| Table | What to look for |
| --- | --- |
| `game` | `id` is the trial. `3-party-easy` means low complexity and `3-party-hard` means high complexity. |
| `playerGame` and `player` | Join `gameID` to the trial and `playerID` to the player's `id`. A P code identifies a visit. An S code identifies a participant. |
| `round` | Each group's final `proposalHistory`, with choices, proposer and `initialVotes`. The app's separate outcome is `agreementReached`. |
| `stage` and `playerStage` | Start, end and individual submission times. Use the stage named `Time To Negotiate`. |
| `batch` and `playerRound` | The collection batch and links between people and rounds. |

[Speech checks](speech_checks.csv) supply times for 22 people whose participation was established from speech. We checked the speaker and the negotiation interval before including a sentence. Personal transcripts and the private ID key are withheld. These annotations and earlier participation checks are supplied inputs. The public data allow a reader to reproduce the decisions but cannot independently identify a speaker in private footage.

## 3. Check offers and votes

Import `terms`, `proposal` in the payoff table and `agreement_offer` as **text** to preserve leading zeroes. A blank vote means no vote was available in that save.

1. Open [proposals.csv](processed/proposals.csv). This is the final proposal list, with one row per proposal. A, B and C are the three roles. Match the trial to its condition using [trials.csv](processed/trials.csv).
2. Read the choices in the order in [payoff_inputs.json](../materials/payoff_inputs.json). A zero includes a feature, a one leaves it out, and omitted features are excluded. Add the nine values separately for each party. Alternatively, match both condition and the nine digits in [joint_payoffs.csv](processed/joint_payoffs.csv). All three amounts must be positive.
3. Find proposals made during the negotiation with `accept` from all three parties. This gives **99 groups**. The proposer counts once. The additional evidence below explains why the final count is **101**.
4. For discovery, count any group with a positive offer for all three in the final list or one verified through agreement. Two other groups, T078 and T188, had beneficial proposals in earlier saves only, without three acceptances. The final-list rule omits these from the discovery count. This limitation affects discovery and leaves the agreement coding unchanged.

### Where the earlier votes come from

[`raw/tajriba.json`](raw/tajriba.json) contains the de-identified `proposalHistory` updates from the Empirica server logs for the main study. We removed duplicate copies of each save across backups. We kept each ordered list, including proposals that disappeared, proposals that gave someone zero or negative points, and votes to reject. There are 12,119 lists across 340 of the 354 groups. The other 14 have no saved lists. The private server logs contain identifying information, so only the relevant fields are shared.

The file uses the same anonymous player labels and date shift as `empirica.json`. Each group has a round ID (`nodeID`), a list of `updates` in time order and a set of `versions`. Each update gives the save time and the ordered `proposalHistory`. To keep the download small, we store each distinct version of a proposal once and refer to it by a V label each time it appears. The proposal ID stays the same when its votes change. O labels match the final list. H labels identify proposals absent from that list. All labels for proposals and versions are local to the group.

**Check T242 by hand.** In `raw/tajriba.json`, find `"T242":`. The next-to-last update ends in `V57`. Look up `V57` under this group’s `versions`. It shows proposal `H0008` with three `accept` entries in `initialVotes`. In the last update, position 12 points to `V56`, a different proposal. For a table of those changes, run the second command below or open Section 2.3.2 of the notebook.

From the Study 3 folder, the first command verifies the supplied CSV without changing it. The second also prints every save that reached position 12 in T242. The third rebuilds the CSV even if it is missing.

```sh
python scripts/rebuild_votes.py --check
python scripts/rebuild_votes.py --check --trial T242 --position 12
python scripts/rebuild_votes.py
```

The [rebuilding script](../scripts/rebuild_votes.py) checks that the last saved list for every group matches `empirica.json`, uses the points assigned to each person and reads the issue order from [payoff_inputs.json](../materials/payoff_inputs.json). It does not use any group’s agreement outcome.

### How to read vote_events.csv

[Vote events](vote_events.csv) come from the server's earlier saves of the proposal history. We retained changes in votes on mutually beneficial terms, keeping the earliest save of each distinct vote pattern per proposal. Times are seconds since negotiation began. The `J` labels identify proposals within the event file. The `O` labels identify proposals in the final list. Match across files by trial, terms, proposer and proposal time. Do not count repeated versions as additional votes.

| Trial | Evidence to inspect | How we count it |
| --- | --- | --- |
| T242 | J2 at 1,488.58 seconds, before the session ended at 1,508.61 seconds | A, B and C accepted together. The final list lost this proposal. |
| T258 | J2 from C and J3 from B. The saves at 1,771.58 and 1,772.97 seconds concern the same terms. | C accepted one copy. A and B accepted the other. The final list retained B’s copy. |

For a split vote we look for two different proposers, identical choices and votes saved within 60 seconds of one another. Each proposer must accept their own proposal, the two saves must cover all three roles, and the final list must retain one matching set of votes. T064 illustrates why simply adding votes across saves would be misleading. The same person made both proposals there.

The [vote checks](../outputs/agreement_vote_checks.csv) compare each decision with the app flag. The [five discrepancies](../outputs/agreement_review.csv) include two late saves and one missing app flag. [Participant reports](participant_reports.csv) are quoted as supplied, with masked identifiers. Neither participant claims nor payment information determine agreement.

[Evidence for all five groups](agreement_evidence.pdf) gives the sequence of votes, how the three payoffs matched and the participant messages where available. Verbatim automatic transcripts remain in the restricted study folder.

## 4. Recalculate the table

Use the [spreadsheet steps](../README.md#reproduce-the-table-without-python) and the [formulas](../METHODS.md). The [scored trial file](processed/trials.csv) has the six essential fields first. `itt` and `negotiation_active` indicate which sample includes the group. `agreement` and `bargaining_zone_reached` are the two binary outcomes. For each, 1 means yes and 0 means no.

## 5. Reconstruct the pooled data

The pilot waves ran on 29 May, 12 June, 16 June, 19 June, 30 June and 18 November 2026. Pilot 1 includes the eligible groups from the revised May payoff pair. The initial May groups used developer links. A later pilot on 23 November falls outside the registered period.

- We combined the original downloads and follow-up exports by Empirica ID. The [pilot eligibility file](pilots/pilot_eligibility.csv) lists 243 started three-person games on these dates. Forty-one included a developer link. For the 202 groups with three distinct participant IDs, no ID appeared twice. All 202 sessions ended. Among these, 180 groups had all three direct role openings and another three met the rule using inferred access. This gives 183 pilot groups. A zero after a failed identity check means the game stopped at that step.
- The [pilot group file](pilots/pilot_groups.csv) specifies the assigned table, wave and negotiation duration for those groups. The [pilot payoffs](../materials/pilot_payoffs.json) come from the three participants’ actual score sheets in the issue order used for the main study. Compute search complexity for all 512 offers per table and compare within each pair. The app label *Easy* denoted higher complexity in Pilots 1–4. [Payoff ordering](../outputs/payoff_order.csv)
- The [pilot offers](pilots/pilot_offers.csv) retain the proposer, terms, time in seconds and A, B and C responses. The [November vote history](pilots/pilot_vote_events.csv) supplies earlier versions of votes on beneficial terms. Earlier versions were unavailable for the other pilots. The same vote checks apply to every group. [Decisions](../outputs/pilot_vote_checks.csv)
- The [pooled data](processed/pooled_groups.csv) contain one row per eligible negotiation, including groups without offers. Use the wave as a categorical variable in both the agreement comparison and the two regressions per offer measure.

## 6. Recalculate offer measures

Sort each group’s final submitted offers by timestamp, preserving row order for ties. Never append vote versions as new proposals. Keep the nine choices as text, including leading zeroes. A difference of one means one feature changed. We use the final proposal history for these sequence measures, including when a device timestamp falls beyond a stage boundary. For agreement, the proposal itself must fall within the stage.

| Measure | How to calculate it |
| --- | --- |
| Opening payoff rank | Rank the opening proposal by its proposer’s points among the 512 offers, lowest first. Use the mean rank for ties. Subtract 1 and multiply by 100/511. |
| First counteroffer distance | Count changed choices between proposals 1 and 2, only if different members submitted them. |
| Group search distance | Average the distances between all consecutive proposals. |
| Own search distance | Compare each proposal with the same person’s previous proposal when one exists. Average those distances over all such comparisons in the group. |
| Repeated offers | Divide the number of proposals that repeat earlier terms by all proposals, then multiply by 100. |
| Exploration rate | Divide the number of distinct proposals by 512, then multiply by 100. |

A group needs at least one proposal to enter the offer analyses. For a group with one proposal the repeat share is zero. Distances are missing where no comparison exists. Use [offer measures](processed/offer_measures.csv) to check the group calculations and [path estimates](../outputs/mediation.csv) to check the two regressions.
