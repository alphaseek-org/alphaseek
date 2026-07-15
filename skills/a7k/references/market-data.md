# Market and economic data

Collect data directly from authoritative public sources through the host agent's available web or browser capabilities. Do not install packages, run scripts, or generate scraping code.

## Coverage

- China macro: GDP, CPI/PPI, PMI, industrial production, retail sales, investment, trade, unemployment, LPR, MLF, RRR, Shibor and other interbank rates, liquidity operations, money supply, and aggregate financing.
- US macro: GDP, PCE, CPI/PPI, payrolls, unemployment, Fed rates and balance sheet, PMI, Treasury yields, and credit conditions.
- Global macro: growth, inflation, labor, central-bank policy, FX, yields, and cross-country forecasts.
- Equities: price, market capitalization, volume, valuation multiples, listing venue, historical performance, financial statements, and corporate actions.
- Industries and AI sectors: formal classifications, sector performance, historical constituents, supply-chain position, revenue exposure, market share, capex, margins, funding, and concentration.
- Flows: exchange disclosures, eligible cross-border flows, fund-flow indicators, and positioning when publicly verifiable.

## Collection rules

1. Apply the time and evidence contracts in `references/research-and-sourcing.md`.
2. Match definitions, vintages, and periods before comparing regions or companies.
3. Prefer reported filings to third-party financial tables. State whether values are trailing, forward, adjusted, restated, or as reported.
4. Treat concept-board membership and vendor classification as analytical judgments; support them with disclosed business exposure.
5. Do not claim live quotes unless the source supplies a current timestamp and session state.
6. When a required number cannot be publicly verified, mark it unavailable rather than estimating it silently.

## Historical series and performance

- Specify instrument identifier, venue, currency, price field, adjustment method, observation timezone, frequency, start/end timestamps, and source.
- Prefer adjusted close for split/dividend-comparable equity performance when a reliable adjustment series exists. State explicitly whether the result is price return or total return.
- Use the same window and endpoint convention for every ranked item. If a requested endpoint is not a trading day, use the last eligible close on or before it and disclose that rule.
- Never backfill a historical universe with today's constituents. Use membership, listing status, and classification valid at `as_of`; disclose survivorship and delisting limitations.
- Distinguish observation date from release date for economic series and preserve the vintage available at the cutoff. Label later revisions and keep them out of point-in-time conclusions.

## Ranking reproducibility

For every ranking record:

- eligible universe and eligibility date;
- exact metric and formula;
- observation window, timezone, and market-session rule;
- currency and conversion source/date;
- missing-value, suspension, corporate-action, and tie treatment;
- source URL and verified evidence ID for each material input.

Rank only comparable verified observations. If verification leaves too few eligible candidates, publish the shorter list and explain the gap.
