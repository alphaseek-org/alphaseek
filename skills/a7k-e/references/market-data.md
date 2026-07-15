# Enterprise and market data

Collect enterprise facts from authoritative public sources through the host's web-reading capabilities.

## Identity and financial data

- Resolve legal name, parent/subsidiary relationship, registry or LEI when available, exchange ticker and venue for listed securities, security class, reporting currency, and fiscal calendar. If a private entity has no usable public registry identifier or LEI, use a disclosed composite fallback of normalized legal name and jurisdiction of formation plus every available cited disambiguator needed for the task, such as official domain, formation date, registered-office locality, or parent entity. Label it as a fallback and disclose unresolved ambiguity. When the available elements do not establish uniqueness, continue only with an explicitly ambiguity-scoped narrative profile: never invent an identifier, treat a brand name as a stable identity, aggregate observations across possible entities, or include the unresolved entity in a comparison, screen, score, or ranking. Establish uniqueness before any such comparative use.
- For a product or brand, create a separate unit-specific identity from its normalized official label, cited owner or controlling legal entity, and enough category, edition, geography, platform, or other scope disambiguators to establish uniqueness. Record ownership/control and effective dates at `as_of`, including predecessor or successor ownership when relevant. Keep product/brand observations separate from owner-level financial, governance, security, and valuation observations; link the layers explicitly and never use the product or brand label as a legal-entity identifier.
- Prefer regulatory filings, exchange announcements, audited statements, issuer materials, registries, and official transaction disclosures.
- Distinguish reported, restated, adjusted, consensus, forecast, and analyst-derived values. Reconcile fiscal periods, accounting standards, continuing operations, and units.
- For private entities, label estimates and funding or transaction values with source, date, range, and method. Missing disclosure remains unavailable.
- Verify business or industry exposure from operating disclosures rather than concept labels.

## Prices, valuation, and comparisons

- Record instrument, venue, currency, price field, adjustment method, timestamp, timezone, frequency, session, and delayed/live status.
- Define enterprise value, market capitalization, net debt, share count, valuation multiples, and earnings basis. Apply one comparable basis within a cohort.
- Record corporate actions and use identical endpoints and trading-calendar rules for return comparisons. State price return versus total return.
- For historical work, use listing status, security class, financial release, classification, and universe membership valid at `as_of`. Disclose delisting and survivorship limits.
- For cross-currency work, state the FX pair, rate type, source, timestamp, and conversion formula.

## Ranking record

Publish eligible universe/date, stable subject identifiers and owner/control identities, formula and weights, component definitions and directions, peer cohort, periods/windows, currency conversion, session rule, missing/suspension/corporate-action treatment, evidence coverage, and deterministic tie rule. Link every material public input to a verified evidence ID; permitted non-public inputs link to visibly `user-provided` evidence rows and follow the non-delegation and non-persistence contract. Rank only comparable eligible observations and explain shorter lists.
