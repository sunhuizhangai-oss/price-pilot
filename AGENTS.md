# PricePilot Codex Instructions

## Product and model rules
- Read README.md and the relevant docs before changing code.
- Distinguish cold-start assumptions from empirical estimates.
- Never fabricate competitor sales, willingness-to-pay samples, price elasticity, or model accuracy.
- Every model input must preserve provenance: user input, imported sales, public market data, survey, comparable product, model estimate, or simulation.
- Deterministic calculations belong in tested Python functions, not free-form LLM arithmetic.
- Default objective is contribution profit, not revenue.
- Treat stockout sales as right-censored demand, not exact demand.
- Bayesian updating does not solve price endogeneity.
- Never claim causal price elasticity without a credible identification design.
- Actual merchant price changes require human approval.

## Engineering rules
- Keep the MVP dependency-light; the pricing engine currently uses only the Python standard library.
- Add unit tests for every new formula, boundary, and error path.
- Keep demand estimation, deterministic economics, optimization, and LLM orchestration separate.
- Preserve data source, observation time, scenario assumptions, and model version in outputs.
- Do not silently fill missing data with fabricated values.
- Do not add complex frameworks or infrastructure without a concrete MVP need.
- Never commit API keys, credentials, populated .env files, or private merchant data.

## Git workflow
- Keep main stable.
- Use focused feature branches and pull requests for team work.
- Do not force-push or rewrite shared history.
- Run `python -m unittest discover -s tests -v` before proposing a merge.
- Summarize changes, tests, limitations, and remaining work.
