# Deterministic Financial Engine Specification

## Purpose

Financial math is a normal backend module, not an LLM task.

## Inputs

- farm area and unit
- crop ID
- seed quantity and unit price
- fertilizer quantities and unit prices
- labor operations, counts, and rates
- irrigation events/hours and cost
- pesticide/management items
- land preparation/machinery
- transport/packaging
- contingency rate or amount
- expected yield range
- expected selling price

Every default input must include source ID, source date, and whether it is live, sourced default, or mock/demo.

## Unit normalization

Internally normalize:

- area: acres and hectares
- mass: kg
- money: BDT decimal
- yield: kg per acre and total kg
- precipitation: mm
- temperature: Celsius

Never use binary float for BDT totals.

## Formulas

```text
line_cost = quantity * unit_price
subtotal = sum(line_cost)
contingency = subtotal * contingency_rate
total_cost = subtotal + contingency
expected_production = normalized_area * expected_yield_per_area
expected_revenue = expected_production * expected_selling_price
net_profit = expected_revenue - total_cost
roi_percent = (net_profit / total_cost) * 100, when total_cost > 0
break_even_price = total_cost / expected_production, when expected_production > 0
break_even_yield = total_cost / expected_selling_price, when selling_price > 0
```

## Output

- line items
- subtotal by category
- total cost
- low/base/high yield scenario
- low/base/high revenue
- net profit
- ROI
- break-even price
- break-even yield
- formulas/version
- warnings

## Editable inputs

The farmer/judge may edit source-backed defaults. Recalculation must happen in deterministic code without another LLM call.

When an authoritative record supplies only a complete production-cost total,
the deterministic engine allocates that total across seed, fertilizer, labor,
irrigation, crop protection, machinery/land preparation, transport, and
contingency using versioned configurable default shares that sum to 100%.
Those defaults are labeled as assumptions rather than source observations.

Farmer edits to the eight per-acre categories, expected yield, or selling price
are submitted to `POST /api/v1/finance/recalculate`. The backend validates the
values, reloads the crop's structured records, and recalculates every output.
The browser only renders returned values.

## Required tests

- area scaling
- price change
- zero/negative validation
- decimal precision
- low/base/high scenario consistency
- ROI and break-even formulas
- missing input handling
- unit conversions
