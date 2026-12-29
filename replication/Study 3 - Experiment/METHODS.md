# Study 3 · Recalculate the measures and tests

[Notebook](03_experiment_replication.ipynb) · [Data guide](data/README.md) · [Commented Python](scripts/replicate.py)

## Bargaining zone and search complexity

An offer has nine binary choices. There are 2⁹ = 512 possible offers. Each party’s payoff is the sum of the nine amounts for its selected options. An offer is in the bargaining zone if **all three sums exceed zero**. Both payoff tables have four such offers.

To calculate search complexity, give each offer a score from zero to three equal to the number of parties earning positive points. Mark the four offers scoring three. Next, mark an offer if changing one issue can lead to a marked offer with a higher score. Repeat until no new offer can be marked. The share of unmarked offers is the search complexity. The low-complexity condition has 421/512 unmarked offers and the high-complexity condition has 444/512. [Payoffs for all offers](data/processed/joint_payoffs.csv) · [Summary](data/processed/geometry.csv)

We use the same search-complexity measure for the 10,000 generated structures. For each eligible pair we calculate the simulated agreement rate difference, low minus high, in three comparisons. We rank pairs by their smallest difference, largest first. The [design guide](materials/README.md) and [bonus scaling calculations](materials/payoff_scaling.md) give the full procedure.

## Eligibility and outcomes

The [data guide](data/README.md) gives the checks for each group, including previous visits, vote timing, and identical terms submitted by different participants. The [calculation script](scripts/data_corrections.py) implements the two decisions that require particular care. It checks earlier participation at the individual level and uses the votes to decide agreement before checking the app flag.

## From four counts to the reported result

In a spreadsheet, put low-complexity successes and total groups in A2 and B2. Put high-complexity successes and total groups in C2 and D2. For the main comparison, enter **60, 179, 41, 175**.

| Location | Formula | Interpretation |
| --- | --- | --- |
| E2 | `=A2/B2` | Low-complexity rate |
| F2 | `=C2/D2` | High-complexity rate |
| G2 | `=E2-F2` | Difference in proportions |
| H2 | `=(A2+C2)/(B2+D2)` | Common rate under the null hypothesis |
| I2 | `=SQRT(H2*(1-H2)*(1/B2+1/D2))` | Standard error for the test |
| J2 | `=2*NORM.S.DIST(-ABS(G2/I2),TRUE)` | Two-sided p value |
| K2 | `=NORM.S.INV(0.975)` | Normal quantile for the 95% interval |

The reported difference in percentage points is `100*G2`. To calculate the 95% Newcombe interval, first calculate a Wilson interval separately for each rate.

| Location | Formula | Meaning |
| --- | --- | --- |
| L2 | `=(E2+K2^2/(2*B2))/(1+K2^2/B2)` | Low centre |
| M2 | `=K2*SQRT(E2*(1-E2)/B2+K2^2/(4*B2^2))/(1+K2^2/B2)` | Low half-width |
| N2 | `=(F2+K2^2/(2*D2))/(1+K2^2/D2)` | High centre |
| O2 | `=K2*SQRT(F2*(1-F2)/D2+K2^2/(4*D2^2))/(1+K2^2/D2)` | High half-width |
| P2 | `=100*(G2-SQRT((E2-L2+M2)^2+(N2+O2-F2)^2))` | Lower bound in percentage points |
| Q2 | `=100*(G2+SQRT((L2+M2-E2)^2+(F2-N2+O2)^2))` | Upper bound in percentage points |

Keep full precision until the end. Use the same calculations for the other three rows of [Table 1](outputs/results_table.csv). The [unrounded results](outputs/comparisons.csv) also include a two-sided Fisher exact test in `p_fisher`. Table 1 uses the two-sided proportions test, with no continuity correction or adjustment for multiple tests. The secondary comparisons reuse some of the same groups.
