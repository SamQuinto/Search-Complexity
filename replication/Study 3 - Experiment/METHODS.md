# Study 3 methods and formulas

[Back to the notebook](03_experiment_replication.ipynb)

## Calculate the bargaining zone and search complexity

Let `x = (x₁,…,x₉)` be an offer with one choice per issue. The set `Ω` contains `2⁹ = 512` offers. Party `i` gets `uᵢ(x) = Σⱼ wᵢⱼ(xⱼ)`, the sum of that party's payoff values for the chosen options. Ending without agreement gives zero.

- **Bargaining zone.** The approval count is `A(x) = Σᵢ 1{uᵢ(x) > 0}`. The bargaining zone is `Z = {x ∈ Ω : A(x) = 3}`. Its size is `|Z|`.
- **Search complexity.** A one-issue change `x → y` improves an offer when `A(y) > A(x)`. Start with all offers in `Z` and repeatedly add any offer that can reach a marked offer by one improving change. If the resulting set is `R`, search complexity is `1 − |R| / |Ω|`.

The *'design.py'* script ([`scripts/design.py`](scripts/design.py)) scores the generated payoff tables and ranks pairs. In each of the three simulation summaries `k`, compute `d_k = rate_low,k − rate_high,k`. Of the eligible pairs, choose the pair maximizing `min_k d_k`. The *'negotiation_as_search_model.py'* script ([`scripts/negotiation_as_search_model.py`](scripts/negotiation_as_search_model.py)) produces the simulated runs. See the [matching requirements](materials/README.md#replay-the-dashboard-ranking) and [bonus checks](materials/payoff_scaling.md).

## Score the experimental outcomes

We score each submitted offer using the payoff table assigned to its group. Bargaining zone discovery is 1 if any submitted offer lies in the bargaining zone, including an offer verified in the saved vote events. The agreement outcome uses the rule in Section 2.3 of the notebook. Three participants must have accepted the same offer proposed during their negotiation, and that offer must give every participant positive points. The code assigns the outcome from the offer and vote history and compares it with the result saved by Empirica afterward.

## Compare rates and calculate uncertainty

For version `g`, let `a_g` be the number of groups with the outcome and `n_g` the number of groups in the analysis sample. The rate is `p_g = a_g / n_g`. The effect is `Δ = p_L − p_H`, with `L` denoting low complexity and `H` high complexity. The table reports `100Δ` in percentage points.

For the two-sided proportion z-test, pool the rates under equal proportions as `p₀ = (a_L + a_H) / (n_L + n_H)`. The test statistic is `z = Δ / √[p₀(1 − p₀)(1/n_L + 1/n_H)]`. The p value is `2 × Pr(Z ≥ |z|)` for a standard normal variable `Z`.

For the 95% interval, first calculate the Wilson interval `[l_g,u_g]` for each rate. With `c = 1.96` to two decimal places, the Wilson center is `(p_g + c²/(2n_g)) / (1 + c²/n_g)`. The half-width is `c√[p_g(1−p_g)/n_g + c²/(4n_g²)] / (1 + c²/n_g)`. Then combine the Wilson bounds using Newcombe's method.

- Lower bound `Δ − √[(p_L − l_L)² + (u_H − p_H)²]`.
- Upper bound `Δ + √[(u_L − p_L)² + (p_H − l_H)²]`.

The *'run.py'* script ([`scripts/run.py`](scripts/run.py)) uses the full-precision normal quantile from **SciPy**. It repeats these calculations for agreement and bargaining zone discovery in each group sample.
