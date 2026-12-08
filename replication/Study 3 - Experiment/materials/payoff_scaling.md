# Payoff scaling

## Put the candidate payoff tables on a common scale

For each retained table, we found the largest payoff any participant could receive among the offers that gave everyone positive points. We divided 9 by that payoff and multiplied every entry in the table by the result. A positive multiplier preserves every participant's ordering of offers and which offers beat the zero payoff from no agreement.

The [design rebuild](../03_experiment_replication.ipynb#design) regenerates the original tables from the recorded random seeds and retained positions. It checks the scaled values against the archived tables and verifies bargaining zone size and search complexity for all 10,000 negotiation structures.

## Set comparable bonus stakes for the chosen pair

The targets reflected the study budget and the time participants would spend. In each version, the largest possible individual bonus was £11.25. Each role could earn at least £1 under any mutually beneficial offer.

We first expressed the selected payoff tables to two decimal places. We then multiplied each role's points by its own positive factor and rounded each option's points to the nearest penny. The payoff from no agreement stayed at zero. The multiplier for Role B in the high-complexity version was adjusted slightly to meet the £1 minimum and £11.25 maximum after rounding.

| Condition | Role | Multiplier | Lowest agreement payoff | Highest agreement payoff |
| --- | --- | ---: | ---: | ---: |
| Low complexity | A | 1.24861265260821 | £1.17 | £11.25 |
| Low complexity | B | 1.32979642720005 | £1.15 | £10.41 |
| Low complexity | C | 1.70940759179676 | £1.67 | £10.02 |
| High complexity | A | 1.31895375497592 | £3.90 | £5.05 |
| High complexity | B | 1.428954129606 | £1.00 | £11.25 |
| High complexity | C | 0.991227031609748 | £1.14 | £8.92 |

## Check the rounded payoffs

We considered a different adjustment that brought the bonuses closer together. It kept the same mutually beneficial offers but changed some simulated outcomes. We used the role multipliers above and tested the payoffs as displayed to participants.

The rebuild checks who would accept each of the 512 offers in each version. The rounded bonus values preserve those acceptances, the bargaining zone, and search complexity. It also reruns the same 2,700 simulations per version before and after the bonus conversion, using the same settings, seeds, and order of issues. Every run in the check reproduces the same proposer and offer sequence, including whether it ends in agreement.

[Before-and-after results](../outputs/bonus_scaling_checks.csv) · [Results by simulation setting](../outputs/bonus_scaling_simulations.csv) · [Code](../scripts/design.py)
