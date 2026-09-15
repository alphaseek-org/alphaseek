# Market data

Stage 1. Collect identity, financial vintages, and market observations. Fetch every fact through research-and-sourcing.md and record it in the ledger. The enterprise stage consumes this packet; do not leave identity, vintages, or prices for enterprise to invent.

## Identity

- [ ] Resolve legal name, parent/subsidiary, registry or LEI when available, ticker and venue, security class, reporting currency, fiscal vs calendar, and fiscal calendar
- [ ] Record public/private status, listing venue, and requested scope
- [ ] If a private entity has no usable registry ID or LEI, use a disclosed fallback: normalized legal name + jurisdiction of formation + cited disambiguators (official domain, formation date, registered-office locality, parent); label it and disclose unresolved ambiguity
- [ ] If uniqueness is not established, continue only as an explicitly ambiguity-scoped narrative profile
- [ ] For a product or brand, build a separate unit identity from official label, cited owner/controller, and enough category/edition/geography/platform scope to be unique
- [ ] Record ownership/control and effective dates at `as_of`, including predecessor/successor when relevant
- [ ] Keep product/brand observations separate from owner-level financial, governance, security, and valuation observations; link the layers explicitly

Do not invent an identifier, treat a brand name as a legal-entity ID, aggregate observations across possible entities, or admit an unresolved entity to a comparison, screen, score, or ranking.

## Financials

- [ ] Prefer filings, exchange announcements, audited statements, issuer materials, registries, and official transaction disclosures
- [ ] Distinguish reported, restated, adjusted, consensus, forecast, and analyst-derived values
- [ ] Reconcile fiscal periods, accounting standards, continuing operations, and units
- [ ] Verify business or industry exposure from operating disclosures, not concept labels
- [ ] For private entities: do not imply public quotes or public-market valuation; label estimates and funding/transaction values with source, date, range, and method; leave missing disclosure unavailable

## Prices and FX

- [ ] Record instrument, venue, currency, price field, adjustment method, timestamp, timezone, frequency, session, and delayed/live status
- [ ] Define EV, market cap, net debt, share count, valuation multiples, and earnings basis
- [ ] Use the cohort's declared comparable basis
- [ ] Record corporate actions; use identical endpoints and trading-calendar rules for return comparisons; state price return vs total return
- [ ] For historical work, use listing status, security class, financial release, classification, and universe membership valid at `as_of`; disclose delisting and survivorship limits
- [ ] For cross-currency work, state FX pair, rate type, source, timestamp, and conversion formula

## Packet for enterprise

Hand the enterprise stage the resolved subjects plus the ledger rows for identity, financials, and prices. Mark gaps explicitly. Do not pass unverified public rows.
