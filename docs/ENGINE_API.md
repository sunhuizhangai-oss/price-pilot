# PricePilot Pricing Engine API Contract

## 1. Implementation status

This contract defines the first deterministic engine interface. The reference implementation is pure Python standard library and deliberately avoids an LLM dependency.

## 2. Main functions

| Function | Input | Output |
|---|---|---|
| unit_economics | price, cost structure, expected sales/unsold | gross margin, contribution margin, fees, revenue, contribution profit |
| derive_price_floor | cost structure, constraints | feasible minimum price |
| break_even_units | price, cost structure | break-even units or null if contribution <= 0 |
| break_even_price_for_target_units | target units, cost structure | price required to cover allocated fixed costs |
| constant_elasticity_demand | price, reference price, reference units, elasticity | demand mean |
| logistic_wtp_demand | price, reachable market size, median WTP, log scale | demand mean |
| expected_poisson_sales | demand mean, optional inventory | expected sales, unsold units, stockout probability |
| evaluate_price | price, costs, demand scenario, optional inventory | one candidate's metrics |
| optimize_prices | costs, scenarios, price grid, constraints, objective and selection rule | recommendation and full candidate comparison |
| bayesian_update_demand_grid | price observations, reference price, q0 grid, elasticity grid | posterior parameter grid and credible intervals |
| predict_from_posterior | posterior, candidate price, exposure, optional inventory | posterior predictive demand and sales |
| dynamic_price_action | current price, proposed price, costs, constraints | raise/lower/hold classification with mandatory human approval |

## 3. Data classes

### CostStructure

- unit_cogs: float
- other_variable_cost_per_unit: float = 0
- percentage_fee_rate: float = 0
- fixed_period_cost: float = 0
- unsold_unit_loss: float = 0

### DemandScenario

- name
- reference_price
- reference_units
- elasticity (MVP requires <= 0)
- probability (optional; only use expected-value optimization if all scenario probabilities sum to 1)
- evidence_label
- notes

### WTPDemandScenario

- name
- market_size (reachable buyers during the chosen period)
- median_wtp
- log_scale
- probability (optional)
- evidence_label
- notes

### PriceConstraints

- user_min_price
- max_price
- current_price
- max_change_pct
- min_unit_contribution
- min_gross_margin

### PriceObservation

- price
- units_sold
- exposure
- inventory_units (optional)
- stockout
- randomized_price_assignment

A stockout observation must report sold units equal to available inventory. It contributes a censored likelihood, not an exact-demand likelihood.

## 4. Optimizer options

### Selection rule

- base_case: optimize the scenario named base (default).
- expected_value: requires every scenario probability and a sum of 1.
- maximin: maximize the worst-case objective across supplied scenarios.

### Objective

- contribution_profit (default)
- revenue
- units_sold

Contribution profit remains the recommended default. Revenue or units sold may be selected only when that matches the merchant's declared goal and the configured price floor is enforced.

## 5. Bayesian model limitations

The MVP posterior uses a discrete grid over reference demand and constant price elasticity with Poisson sales counts. For a stockout at inventory I, the likelihood is P(D >= I). For a non-stockout exact count y, it is the Poisson probability mass P(D = y).

This model:
- does not solve price endogeneity;
- assumes Poisson count variation;
- assumes constant elasticity over the modeled price range;
- requires sensible q0 and elasticity grids;
- should be upgraded if overdispersion, strong seasonality, or context heterogeneity is present.

The output uses observational_association_only unless randomized price assignment is explicitly reported for every observation. Even then, the experiment protocol must be verified before causal claims are made.

## 6. Run tests

From the repository root:

\`\`\`bash
python -m unittest discover -s tests -v
\`\`\`

No third-party package is required for the reference implementation.
