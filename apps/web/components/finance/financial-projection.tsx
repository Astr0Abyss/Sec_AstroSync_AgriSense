"use client";

import { useMemo, useState } from "react";

import { financeItems, financeScenarios } from "@/lib/mock-fixtures";

type Scenario = keyof typeof financeScenarios;

export function FinancialProjection() {
  const initialValues = useMemo(
    () =>
      Object.fromEntries(
        financeItems.map((item) => [item.id, String(item.unitCost)]),
      ),
    [],
  );
  const [unitCosts, setUnitCosts] =
    useState<Record<string, string>>(initialValues);
  const [scenario, setScenario] = useState<Scenario>("Base");
  const isEdited = financeItems.some(
    (item) => unitCosts[item.id] !== String(item.unitCost),
  );
  const projection = financeScenarios[scenario];

  return (
    <section className="section-card finance-section" aria-labelledby="finance-heading">
      <div className="section-card__heading">
        <div>
          <p className="eyebrow">Deterministic projection boundary</p>
          <h2 id="finance-heading">Itemized financial projection</h2>
        </div>
        {isEdited ? (
          <span className="unsaved-pill">Fixture input edited</span>
        ) : (
          <span className="calculation-pill">Mock calculation complete</span>
        )}
      </div>

      <div className="finance-layout">
        <div className="finance-table-wrap">
          <table className="finance-table">
            <caption>
              Editable input preview. Displayed totals remain the original mock
              fixture until the backend calculation endpoint is connected.
            </caption>
            <thead>
              <tr>
                <th scope="col">Cost item</th>
                <th scope="col">Quantity</th>
                <th scope="col">Editable unit cost</th>
                <th scope="col">Fixture total</th>
              </tr>
            </thead>
            <tbody>
              {financeItems.map((item) => (
                <tr key={item.id}>
                  <th scope="row">
                    {item.label}
                    <span>{item.source}</span>
                  </th>
                  <td>{item.quantity}</td>
                  <td>
                    <label className="cost-input">
                      <span>৳</span>
                      <input
                        aria-label={`${item.label} unit cost`}
                        inputMode="decimal"
                        onChange={(event) =>
                          setUnitCosts((current) => ({
                            ...current,
                            [item.id]: event.target.value,
                          }))
                        }
                        value={unitCosts[item.id]}
                      />
                    </label>
                  </td>
                  <td>
                    <strong>{item.total}</strong>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {isEdited ? (
            <div className="recalculation-note" role="status">
              <span aria-hidden="true">i</span>
              <p>
                Input changed. The browser intentionally does not recalculate
                totals; the future PATCH request will use deterministic backend
                code.
              </p>
              <button
                className="text-button"
                onClick={() => setUnitCosts(initialValues)}
                type="button"
              >
                Reset fixture
              </button>
            </div>
          ) : null}
        </div>

        <aside className="projection-summary">
          <div className="scenario-switch" aria-label="Projection scenario">
            {(Object.keys(financeScenarios) as Scenario[]).map((option) => (
              <button
                aria-pressed={scenario === option}
                className={scenario === option ? "active" : undefined}
                key={option}
                onClick={() => setScenario(option)}
                type="button"
              >
                {option}
              </button>
            ))}
          </div>
          <dl>
            <div>
              <dt>Total cost</dt>
              <dd>{projection.totalCost}</dd>
            </div>
            <div>
              <dt>Expected yield</dt>
              <dd>{projection.yield}</dd>
            </div>
            <div>
              <dt>Revenue</dt>
              <dd>{projection.revenue}</dd>
            </div>
            <div className="projection-summary__primary">
              <dt>Net profit</dt>
              <dd>{projection.profit}</dd>
            </div>
            <div>
              <dt>ROI</dt>
              <dd>{projection.roi}</dd>
            </div>
            <div>
              <dt>Break-even</dt>
              <dd>{projection.breakEven}</dd>
            </div>
          </dl>
          <details className="formula-details">
            <summary>Calculation preview</summary>
            <code>net profit = revenue − total cost</code>
            <code>ROI = net profit ÷ total cost × 100</code>
            <p>Fixture outputs only. No browser arithmetic is authoritative.</p>
          </details>
        </aside>
      </div>
    </section>
  );
}
