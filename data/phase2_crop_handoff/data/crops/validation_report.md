# AgriSense Crop Data Validation Report

Generated: 2026-07-24
Scope: seven crops — Aman rice, Aus rice, Boro rice, Maize, Mustard, Potato, and Wheat.

## Executive result

**Final verdict: DATA HANDOFF READY.**

All seven crops have a complete structured production-cost record, expected-yield record, and market-price record with compatible units. Profit, ROI, revenue, and break-even values are generated only from those structured records. RAG chunks remain explanatory and are not calculator inputs.

The readiness gate now requires:

- total cost in `BDT_per_acre`;
- expected yield in `kg_per_acre`;
- market price in `BDT_per_kg`;
- positive, non-missing values for all three inputs; and
- projection inputs that exactly match the selected structured records.

If any requirement fails, profit, ROI, and break-even are blocked rather than calculated from zero or incompatible values.

## Yield and price repair

| Crop | Yield record | Price record | Planning status |
|---|---|---|---|
| Boro rice | 1,748.0 kg/acre, calculated from BBS 2023-24 national area and production | 27.34 BDT/kg Boro coarse paddy; DAM historical national wholesale fallback | READY |
| Maize | 3,833.0 kg/acre, calculated from BBS 2023-24 national area and production | 33.31 BDT/kg maize grain; DAM historical national wholesale fallback | READY |
| Potato | 9,356.7 kg/acre, calculated from BBS 2023-24 national area and production | 19.00 BDT/kg; median daily midpoint from 17 DAM reports in 2026-07-01 to 2026-07-23 | READY |
| Aman rice | Existing source-traceable structured record retained | Existing source-traceable structured record retained | READY |
| Aus rice | Existing source-traceable structured record retained | Existing source-traceable structured record retained | READY |
| Mustard | Existing source-traceable structured record retained | Existing source-traceable structured record retained | READY |
| Wheat | Existing source-traceable structured record retained | Existing source-traceable structured record retained | READY |

The Boro price is for paddy, matching the BBS paddy-yield basis. Recent DAM Dhaka reports list milled rice rather than paddy, so those rice prices were not combined with paddy yield. The older compatible DAM paddy series is explicitly labelled as a historical national fallback.

## Deterministic financial output

| Crop | Revenue (BDT/acre) | Net profit (BDT/acre) | ROI | Break-even price (BDT/kg) |
|---|---:|---:|---:|---:|
| Aman rice | 42,102.20 | -18,389.54 | -30.40% | 48.85 |
| Aus rice | 39,419.60 | 15,138.46 | 62.35% | 20.94 |
| Boro rice | 47,790.32 | -38,779.78 | -44.80% | 49.53 |
| Maize | 127,677.23 | 55,331.12 | 76.48% | 18.87 |
| Mustard | 52,725.54 | -11,581.10 | -18.01% | 104.55 |
| Potato | 177,777.30 | 34,985.10 | 24.50% | 15.26 |
| Wheat | 55,069.20 | -17,974.32 | -24.61% | 47.75 |

Negative projections are retained when the sourced/default inputs imply a loss. Values were not altered merely to force positive profit. Changing cost, yield, or price changes all dependent outputs according to:

- `revenue = yield × price`
- `net_profit = revenue − total_cost`
- `ROI = net_profit ÷ total_cost × 100`
- `break_even_price = total_cost ÷ yield`
- `break_even_yield = total_cost ÷ price`

## Data-quality and source notes

- BBS yield values are national averages, not Sylhet-, variety-, or farm-specific predictions.
- The Boro and maize DAM wholesale values are historical national fallbacks because a compatible complete recent 7–30 day series was unavailable.
- The potato price is a Dhaka metropolitan wholesale benchmark, not a farm-gate or Sylhet-specific price.
- Old, proxy, and fallback records remain clearly labelled in `data_status`, `price_basis`, location, date/year, and notes.
- Missing values remain null/empty and never become zero.
- No absolute local paths remain.
- All composite source IDs resolve to the source manifest.
- No RAG data was changed by this finance-readiness repair.

## Files changed

- `expected_yields.csv`
- `market_price_assumptions.csv`
- `financial_projections.csv`
- `source_manifest.csv`
- `normalized_crop_data.json`
- `validation_report.md`
- `AgriSense_Crop_Data_Handoff.xlsx`
- `scripts/validate_crop_data.mjs`
- `tests/crop_data_validation.test.mjs`

## Tests run

- `node scripts/validate_crop_data.mjs` — PASS: `ok=true`, `handoff_ready=true`, seven cost-complete crops, seven compatible financial-input crops, seven ROI-eligible crops, zero errors, zero warnings, and zero blockers.
- `node --test tests/crop_data_validation.test.mjs` — PASS: 14/14 tests.

The added tests prove:

- complete compatible inputs allow calculation;
- missing yield blocks calculation;
- missing price blocks calculation; and
- incompatible units block calculation.

## Final readiness

**DATA HANDOFF READY — all seven crops are calculator-runnable under the explicit structured assumptions above.**
