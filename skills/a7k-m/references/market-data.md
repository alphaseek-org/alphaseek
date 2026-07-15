# Macroeconomic and market data

Collect data from authoritative public sources through the host's web-reading capabilities.

## Data contract

- Record definition, unit, seasonal adjustment, frequency, observation period, publication timestamp, release calendar, and vintage.
- Prefer official statistical agencies, central banks, finance ministries, debt offices, exchanges, and regulators.
- Match definitions and periods before comparing regions. Explain breaks in methodology.
- For a point-in-time report, use the release available by `as_of`; keep later revisions out of the main conclusion.
- For rates, FX, yields, spreads, or indices, record instrument, venue/provider, currency, field, timestamp, timezone, session, frequency, and delayed/live status.
- Use identical windows and endpoint conventions for comparisons. If an endpoint is not an observation or trading day, use the last eligible value on or before it and disclose the rule.
- For return calculations, declare whether each series is price return, total return, or another precisely defined return type. Record the split/dividend adjustment method and the treatment of every relevant corporate action.
- Compare returns only when all series use the same return type, adjustment method, corporate-action treatment, window, and endpoint convention. If no common convention is available, do not rank the series; present the non-comparable observations and limitation instead.
- Never infer a missing value silently. Mark it unavailable or clearly label a transparent estimate and method.

## Typical coverage

- Activity: GDP, production, PMIs, consumption, investment, housing, trade, and inventories.
- Prices and labor: CPI/PCE, producer prices, wages, payrolls, employment, unemployment, and participation.
- Policy and liquidity: policy rates, reserve rules, central-bank assets, open-market operations, money, credit, budgets, and issuance.
- Conditions and transmission: sovereign curves, credit spreads, lending surveys, FX, flows, broad equity/sector indices, and commodity benchmarks.

For every derived change, contribution, spread, or ranking, publish the exact formula, inputs, observation window, transformations, and source evidence IDs.
