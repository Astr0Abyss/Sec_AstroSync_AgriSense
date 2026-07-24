"use client";

import Link from "next/link";
import { useState } from "react";

import { crops } from "@/lib/mock-fixtures";

export function CropComparison() {
  const [selectedCrop, setSelectedCrop] = useState<string | null>(null);

  return (
    <>
      <div className="comparison-summary">
        <div>
          <span className="summary-icon" aria-hidden="true">
            ☼
          </span>
          <div>
            <span>Weather used</span>
            <strong>18.4–27.1 °C · 4.8 mm rain</strong>
          </div>
        </div>
        <div>
          <span className="summary-icon" aria-hidden="true">
            ◫
          </span>
          <div>
            <span>Farm inputs</span>
            <strong>1 acre · loam · Rabi season</strong>
          </div>
        </div>
        <p>Weather data by Open-Meteo.com · fixture snapshot</p>
      </div>

      <div className="crop-grid">
        {crops.map((crop) => {
          const isSelected = selectedCrop === crop.id;

          return (
            <article
              className={`crop-card${crop.rank === 1 ? " crop-card--best" : ""}${
                isSelected ? " crop-card--selected" : ""
              }`}
              key={crop.id}
            >
              <div className="crop-card__topline">
                <span className="rank">#{crop.rank}</span>
                {crop.rank === 1 ? (
                  <span className="recommended-pill">Best fit</span>
                ) : null}
              </div>

              <div className="crop-card__identity">
                <div>
                  <p>{crop.localName}</p>
                  <h2>{crop.name}</h2>
                </div>
                <div
                  className="score"
                  aria-label={`${crop.score} percent suitability`}
                >
                  <strong>{crop.score}</strong>
                  <span>/ 100</span>
                </div>
              </div>

              <div className="crop-metrics">
                <div>
                  <span>Water need</span>
                  <strong>{crop.waterNeed}</strong>
                </div>
                <div>
                  <span>Risk</span>
                  <strong className={`risk risk--${crop.risk.toLowerCase()}`}>
                    {crop.risk}
                  </strong>
                </div>
                <div>
                  <span>Yield range</span>
                  <strong>{crop.yieldRange}</strong>
                </div>
                <div>
                  <span>Rough cost</span>
                  <strong>{crop.roughCost}</strong>
                </div>
                <div className="crop-metrics__profit">
                  <span>Rough net profit</span>
                  <strong>{crop.roughProfit}</strong>
                </div>
              </div>

              <details className="explanation" open={crop.rank === 1}>
                <summary>Why this score?</summary>
                <ul>
                  {crop.reasons.map((reason) => (
                    <li key={reason}>{reason}</li>
                  ))}
                </ul>
                <div className="score-breakdown">
                  {crop.scoreBreakdown.map((component) => (
                    <div key={component.label}>
                      <span>{component.label}</span>
                      <span>{component.score}</span>
                      <span>
                        <i style={{ width: `${component.score * 4}%` }} />
                      </span>
                    </div>
                  ))}
                </div>
              </details>

              <div className="crop-card__sources">
                <span aria-hidden="true">⌑</span>
                {crop.sourceCount} fixture sources · calculation visible in
                trace
              </div>

              <button
                className={isSelected ? "selected-button" : "primary-button"}
                onClick={() => setSelectedCrop(crop.id)}
                type="button"
              >
                {isSelected ? "Selected in this preview" : `Choose ${crop.name}`}
              </button>
            </article>
          );
        })}
      </div>

      {selectedCrop ? (
        <div className="selection-banner" role="status">
          <div>
            <span aria-hidden="true">✓</span>
            <p>
              <strong>
                {crops.find((crop) => crop.id === selectedCrop)?.name} selected
              </strong>
              The live action will resume the graph. This preview changes only
              local UI state.
            </p>
          </div>
          <Link className="primary-button" href="/plans/demo-plan">
            Preview season plan
            <span aria-hidden="true">→</span>
          </Link>
        </div>
      ) : null}
    </>
  );
}
