# Study 3 · Search complexity and agreement

[Open the notebook](03_experiment_replication.ipynb) · [Read the HTML preview](03_experiment_preview.html) · [Read the commented Python script](scripts/replicate.py) · [Open the results table](outputs/results_table.csv)

We compare two negotiations with the same bargaining zone size and different search complexity. A group reached agreement if all three participants accepted the same terms proposed during the negotiation and those terms gave everyone more than zero points.

**Main result.** Of the 179 eligible groups assigned to low complexity, 60 reached agreement (33.5%). Of the 175 assigned to high complexity, 41 reached agreement (23.4%). The difference was 10.09 percentage points (95% CI 0.68 to 19.25, two-sided *p* = .0355).

## Reproduce the table without Python

Open [trials.csv](data/processed/trials.csv) in a spreadsheet. Each row represents one negotiation. You can use a pivot table or filter the columns directly.

1. Put `condition` in the rows. Count `trial` to get the denominators. All 354 groups enter the intention-to-treat (ITT) analysis.
2. Sum `agreement` for the numerators. Its average is the agreement rate. Repeat with `bargaining_zone_reached` for the second outcome.
3. Filter to `negotiation_active = 1` for **All Negotiation Active**. In these ITT groups, each member uttered a sentence, made a proposal or responded to one during negotiation. Our recruitment target was 130 such groups per condition.
4. Subtract the high-complexity rate from the low-complexity rate. Multiply by 100 for percentage points. The [calculation guide](METHODS.md) gives the formulas for the confidence interval and p value.

To check the results from the source data, follow the [data guide](data/README.md). It walks through the group counts, the nine choices in each offer, the payoff calculation and the three votes.

## Who enters the analysis?

[Empirica data](data/raw/empirica.json) contains the 354 eligible groups. We kept the original Empirica IDs and timestamps. We replaced Prolific IDs with participant codes and kept names, access links and credentials out of the study files. We combined repeated downloads using the latest copy of each row. The [eligibility file](data/eligibility.csv) also covers the groups left out. It lets you reconstruct the sample without opening the JSON.

**Earlier participation.** Our preregistration states that anyone who took part in an earlier pilot was ineligible. We applied the same exclusion to previous waves of the main experiment. Since this exclusion concerns our recruitment criteria, we define participation in the same terms we used to decide whether a group counted towards our recruitment target. For an individual, this means evidence that they **uttered a sentence, responded to a proposal or made a proposal themselves during the negotiation**.

We chose this interpretation after reviewing the data. The preregistration specifies these behaviours for the recruitment target and leaves “took part” undefined for earlier pilots. We matched Prolific IDs across visits before removing them. If any member met the criterion on an earlier visit, we exclude the later group. Opening the materials, taking notes or having a browser check-in alone is insufficient.

The [earlier participation file](data/prior_exposure.csv) shows which visits met that definition. Of 358 otherwise eligible groups, we excluded four. Ten groups experienced an interruption after everyone had access to their roles but before negotiations began. They stay in ITT as impasses. Another interrupted group, T255, had already agreed.

## Find a group by its Empirica ID

Search [trials.csv](data/processed/trials.csv) for the original `gameID` or `roundID`. The `trial` column gives the short label we use throughout, such as **T268**. The [five cases](outputs/agreement_review.csv) also list the proposal IDs.

## Five agreements without a positive app outcome

We compared the result reported by the app with the votes it recorded. In four groups, all three participants accepted a single offer. In T258, they accepted the same terms across two offers.

| Group | App result | Votes in the app’s final list | Why we counted agreement |
| --- | --- | --- | --- |
| T239, T268 | No agreement | 3 yes in each group | Everyone accepted an offer made in time. The three votes first appeared together just after time ran out. |
| T255 | No result shown | 3 yes on one offer | All three accepted before the interruption. A reported a problem during submission. |
| T242 | No agreement | B’s offer was absent from the final list | The earlier votes show three yeses. On Prolific, C reported seeing 3/3 and the exact payoff of 10.02. |
| T258 | No agreement | 2 yes on B’s offer | C reported a verbal agreement. A and B accepted B’s offer, and C accepted the same terms on a separate offer. |

[Read the two-page evidence guide](data/agreement_evidence.pdf) · [Check the votes](data/vote_events.csv) · [Read the participant messages](data/participant_reports.csv)

Section 2.3 of the notebook checks the votes before looking at the app outcome. Under each group, expand **Conversation and votes** to read the [closing captions](data/closing_exchanges.csv) alongside the app’s proposal history. The captions and messages help explain what happened. Neither enters the agreement calculation.

## Supplementary analyses indicated in pre-registration

We pooled the 354 eligible groups in the main experiment with 183 groups from the six pilots specified in the registration. The code identifies which payoff table had lower complexity in each wave. It then compares agreement rates, allowing for differences between waves. The [pooled estimate](outputs/pooled_agreement.csv) and [rates by wave](outputs/agreement_by_wave.csv) accompany Table 2.

We tested six features of offer behaviour separately in the main experiment and the pooled data. Table 3 gives the indirect associations and 95% intervals from 5,000 resamples per measure. The [group measures](data/processed/offer_measures.csv) and [path estimates](outputs/mediation.csv) allow independent checks. The ITT agreement comparison in Table 1 is the only confirmatory test.

## Run the analysis

Extract the full download. In this study’s folder, use a Python 3.12 environment and run `python -m pip install -r requirements.txt` once. Then choose either route.

- **Script.** Run `python scripts/replicate.py`. It prints Table 1 and saves the main and supplementary estimates as CSVs.
- **Notebook.** Run `python scripts/run_notebook.py` to save the executed notebook and HTML preview, or open the notebook in Jupyter with the same environment and choose **Run All**. This route also draws Figure 1 and displays the supporting tables.

Both routes load saved scores for 10,000 negotiation structures, select the pair, rebuild the payoff tables and analyse the experiment. To repeat the generation and simulations as well, run `python scripts/replicate.py --rebuild-design` or uncomment the last line of block 1.1.2 in the notebook. Allow a few minutes.

[Code guide](scripts/README.md) · [Payoff tables and study materials](materials/README.md) · [Full estimates](outputs/comparisons.csv) · [Figure](outputs/agreement_and_discovery.png)
