# Study 3 · Prolific experiment

Study 3 compares two versions of a three-person office-sharing negotiation. Each version has three roles and nine Include/Exclude decisions. The conditions use identical role narratives, the same bargaining-zone share, and different payoff tables.

## Replicate the completed experiment

Start with the [executed notebook](../notebooks/03_experiment.ipynb) and the [scored trial CSV](data/trials.csv). The [released Empirica projection](data/empirica_deidentified.json) retains the submitted option packages in order and the evidence counts needed to form the analysis samples. It was built from the saved 1 December 2026 closeout capture. Recruitment closed on 29 November at 13:05 UK time. Groups already underway could finish. The final sample includes 136 Low and 134 High groups meeting the recruitment criterion of negotiation activity by all three members.

The saved [joint payoff table](data/joint_payoffs.csv), [complexity calculation](data/geometry.csv) and [statistical results](data/comparisons.csv) are ready to inspect or import.

The projection contains 347 groups in the broader dashboard cohort and 10 otherwise role-opening-eligible groups affected by a verified interruption. Trial numbers are assigned after shuffling and have no link in the release to a participant, date, wave or Empirica game ID. The archive retains the private evidence used to verify eligibility and adjudicate outcomes. The public data carry those decisions and de-identified offer packages. Every released group’s saved numerical role cards were checked against the released condition payoff input.

### Run the three stages

From the repository root, run `python -m study3_experiment.run`. It returns `.replication/study3/` after running these steps in order.

| Code | Output | What it does |
| --- | --- | --- |
| [prepare_trials.py](prepare_trials.py) | `trials_unscored.csv` | Checks the released projection and puts the comma-separated proposal history in one cell per trial. |
| [score_offers.py](score_offers.py) | `trials.csv`, `joint_payoffs.csv`, `geometry.csv` | Uses [payoff_inputs.json](data/payoff_inputs.json) to enumerate and score all 512 packages per condition, calculate the bargaining zone and search complexity, and determine whether each group reached the zone. |
| [run.py](run.py) | `comparisons.csv` | Selects each analysis sample and compares Low and High rates. The primary test is the two-sided pooled z-test for proportions, with a Newcombe 95% confidence interval for the difference. Fisher’s exact p value is also saved. |

The bit at each position follows the `issues` order in the payoff inputs. `0` means Include and `1` means Exclude. Missing choices in the retained Empirica history use the app’s Exclude convention. Duplicate packages stay in order. A blank proposal history means no valid proposal was retained. `joint_payoffs.csv` reports each role’s points, their sum, the number of strictly positive payoffs, whether the package is in the zone and whether a locally improving path reaches it.

### Trial columns and analysis samples

| Fields | Meaning |
| --- | --- |
| `trial`, `condition` | Release-only trial label and assigned condition (`low` or `high`). |
| `assigned_three`, `distinct_participants`, `prior_exposure`, `finished` | Group-level indicators verified against the private capture. Prior exposure applies the study’s eligibility decisions across waves. |
| `role_materials_opened`, `prep_checkin_only` | Counts of members with role-opening evidence and additional members supported by a saved preparation check-in only. Role opening includes a saved live “Let’s Go” click corroborated by a formal proposal or vote when the preparation flag is missing. |
| `negotiating_members` | Count of members who showed signs of activity during negotiation through verified speech, a proposal or a response to a proposal. Presence and check-ins alone do not count. |
| `interrupted` | A verified technical interruption with no recoverable outcome. These trials enter the interruption-as-impasse sensitivity check. |
| `app_agreement` | Whether an agreement was recorded by Empirica. Blank means an interrupted closure left no usable app outcome. |
| `outcome_review`, `agreement_offer`, `recovered_offer` | Evidence code for a reviewed agreement, settlement package when retained or recovered, and a separately verified package where the original offer history was overwritten. A blank `outcome_review` means the trial needed no agreement correction. |
| `proposal_history`, `offer_count`, `distinct_offers` | Bitstrings in submission order, number of retained submissions and number of unique packages. |
| `bargaining_zone_reached_in_log`, `bargaining_zone_reached` | At least one retained offer is strictly positive for all three roles. The latter also counts a verified qualifying package missing from the retained history. |

Role-opening **intention-to-treat** (ITT) includes finished, eligible groups where all three members opened their private materials. A group can meet that rule and end in impasse after an early departure. **Negotiation active** restricts that sample to groups with activity from all three members. **Dashboard ITT** expands exposure to include documented preparation check-ins. Only agreement under role-opening ITT is the confirmatory test.

The reviewed result counts three Low agreements that the app did not record correctly. One overwritten proposal was corroborated by the archived package and unanimous acceptance before the deadline. A second had unanimous acceptance and all three stage submissions before the deadline, with a failed session closure. A third had three timely acceptances split across two identical packages. The app-only comparison leaves the overwritten and split-vote cases coded as impasses and omits the closure case with no usable app outcome. Any third acceptance saved after the deadline remains an impasse. Source accounts and event times remain in the restricted archive.

## Experimental materials

| File | Empirica setting |
| --- | --- |
| [Easy · low search complexity](study3_low_search_complexity.json) | `roleDataURL` for the low condition |
| [Hard · high search complexity](study3_high_search_complexity.json) | `roleDataURL` for the high condition |
| [Post-task survey](post_task_survey.yaml) | `surveyURL` for both conditions |

Use the raw file links for the two treatments. The JSONs follow the [three-person Empirica example](https://raw.githubusercontent.com/SamQuinto/Describing-Search-in-Negotiations/refs/heads/main/shared_office_3p_easy.json), with a `roles` list, a `scoresheet` for each role, and shared `tips`. Easy uses the selected payoff table `4a93c0a77674` (82.23% search complexity) and Hard uses `61024eb53d22` (86.72%). Both give four mutually acceptable offers out of 512.

The JSON scores are rounded to two decimal places. The largest individual agreement payoff is £11.25 in both conditions. Every agreement gives everyone at least £1. The [payoff scaling record](payoff_scaling.md) gives the multipliers and rounding procedure. We checked all 512 offers and verified each party's acceptance decisions and routes to agreement. The same starting offers can reach agreement with the votes-only rule and with the unanimous-issue tie-break.

For each role, interest groups appear in descending order of their highest Include score. Within each interest group, features also appear in descending order of their Include score. The ranking uses signed scores: for example, −10 comes before −20. This ordering is calculated separately for each role and condition, so the display order can differ between Easy and Hard. Payoffs and the Include/Exclude option order are unchanged.

Set the app to assign one person to each of the three roles and show each person their own payoff table. The study uses five minutes of preparation. Agreement requires all three participants to accept the same offer and receive more than zero points from it.

The survey has one page with two five-point ratings and optional task feedback. Run `python study3_experiment/validate_materials.py` to check both payoff files and recalculate the structural measures. A three-person walkthrough can check the survey and agreement rules in Empirica.
