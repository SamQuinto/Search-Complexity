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

## 2. Match a group to the original experiment

1. Search [trials.csv](processed/trials.csv) for the Empirica `gameID`, `roundID` or the short label in `trial`.
2. Find that group in [empirica.json](raw/empirica.json). The `game` table uses `id` for the original game ID. Other tables use `gameID`. A group assigned to `3-party-easy` had low complexity and one assigned to `3-party-hard` had high complexity.
3. Use `playerGame.playerID` to find each person in `player.id`. The same IDs identify the proposer and voters in `round.proposalHistory`. `roleName` tells you who was A, B or C.
4. In [tajriba.json](raw/tajriba.json), find the short label. Check that `gameID` matches the game and `nodeID` matches the round. The `updates` list shows how the proposals changed.

The [preparation script](../scripts/deidentify_empirica.py) keeps the original Empirica IDs and times. It substitutes S codes for Prolific IDs and leaves out names, private text, devices and access links. We use UTC for times. For the negotiation window, look for the stage named `Time To Negotiate`. The [interruption times](interruptions.csv) use milliseconds since 1 January 1970 UTC.

[Speech checks](speech_checks.csv) supply times for 22 people whose participation was established from speech. We checked the speaker and the negotiation interval before including a sentence. Personal transcripts and the private ID key are withheld. These annotations and earlier participation checks are supplied inputs. The public data allow a reader to reproduce the decisions but cannot independently identify a speaker in private footage.

## 3. Check offers and votes

Import `terms`, `proposal` in the payoff table and `agreement_offer` as **text** to preserve leading zeroes. A blank vote means no vote was available in that save.

1. Open [proposals.csv](processed/proposals.csv). This is the final proposal list, with one row per proposal. A, B and C are the three roles. Match the trial to its condition using [trials.csv](processed/trials.csv).
2. Read the choices in the order in [payoff_inputs.json](../materials/payoff_inputs.json). A zero includes a feature, a one leaves it out, and omitted features are excluded. Add the nine values separately for each party. Alternatively, match both condition and the nine digits in [joint_payoffs.csv](processed/joint_payoffs.csv). All three amounts must be positive.
3. Find proposals made during the negotiation with `accept` from all three parties. This gives **99 groups**. The proposer counts once. The additional evidence below explains why the final count is **101**.
4. For discovery, count any group with a positive offer for all three in the final list or one verified through agreement. Two other groups, T078 and T188, had beneficial proposals in earlier saves only, without three acceptances. The final-list rule omits these from the discovery count. This limitation affects discovery and leaves the agreement coding unchanged.

### Check one proposal from start to finish

Each time the server stored a group’s proposals and votes, it saved the entire list. We number the **list updates** from 1 within each group. A proposal can appear in many updates as people vote.

For **T242**, open [tajriba.json](raw/tajriba.json) and search for `"T242"`. The group has 59 entries in `updates`.

1. Open the **58th update**, at 20:43:37.509 UTC. It contains 12 proposals. In Python, the last of these is `updates[57]["proposalHistory"][11]` because Python counts from zero.
2. That entry points to `V57` in `versions`. It identifies B’s proposal and the votes at that time. All three entries in `initialVotes` say `accept`.
3. Open the **59th and final update**, at 20:43:56.940 UTC. A different proposal from A now occupies position 12. Compare the proposal IDs to see why we keep the votes separate.

The [vote script](../scripts/rebuild_votes.py) keeps the first save of each distinct vote pattern on each mutually beneficial proposal. A proposal keeps its original ID, even when it disappears from the final list. Run these commands from the study folder to verify [vote_events.csv](vote_events.csv) and inspect T242.

```bash
python scripts/rebuild_votes.py --check
python scripts/rebuild_votes.py --check --trial T242 --position 12
```

### Check the conversation against the votes

In Section 2.3.3, expand **Conversation and votes** under any of the five groups. Or run this command from the study folder, replacing T258 with the group you want to check.

```bash
python scripts/rebuild_votes.py --check --trial T258
```

The [script](../scripts/rebuild_votes.py) reads each change in [Tajriba](raw/tajriba.json). The output gives the proposal ID and the location of each change. For example, `updates[116] / V109` means the 117th list for T258 contains the offer and votes in `versions["V109"]`. Compare the group’s last list with `proposalHistory` in [Empirica](raw/empirica.json).

The [closing exchanges](closing_exchanges.csv) include consecutive captions through the last available line in each group. We kept the wording, including transcription errors, and replaced possible names with `[name]`. The participant codes match the ones in the [messages](participant_reports.csv) and [participant checks](../outputs/participant_checks.csv).

- **Speech** uses the time Daily created the transcript plus each caption’s start offset. These times are approximate. A gap in captions does not establish silence.
- **Offer** and **App** show the proposal and agreement times from the participant’s browser. **Votes** show when the app stored each combination of votes. Neither tells us the exact moment someone clicked.

### How the count reaches 101

- **99 groups** have three yes votes on one mutually beneficial proposal in the final list. These include T239, T255 and T268.
- **T242** brings the count to 100. All three votes appear together in an earlier save.
- **T258** brings the count to 101. Two people submitted identical terms. We count the three acceptances across both copies when each proposer accepted their own copy, the saves were within a minute and one copy matches the final list by proposer, terms, time and votes. Neither copy alone received all three votes.

The [numbered cases](agreement_evidence.pdf) show the votes and messages. Open [agreement_review.csv](../outputs/agreement_review.csv) for their original game, round and proposal IDs. In [agreement_vote_checks.csv](../outputs/agreement_vote_checks.csv), `discrepancy` compares the vote decision with whether Empirica explicitly marked agreement. A blank outcome and a false outcome remain distinguishable in `app_flag`.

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
