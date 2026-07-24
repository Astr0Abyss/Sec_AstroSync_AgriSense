import test from "node:test";
import assert from "node:assert/strict";
import path from "node:path";
import { fileURLToPath } from "node:url";
import fs from "node:fs/promises";
import { assessFinancialReadiness, validateCropData } from "../scripts/validate_crop_data.mjs";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const DATA = path.join(ROOT, "data", "crops");
const EXPECTED = new Set(["aman-rice", "aus-rice", "boro-rice", "maize", "mustard", "potato", "wheat"]);

async function readNormalized() {
  return JSON.parse(await fs.readFile(path.join(DATA, "normalized_crop_data.json"), "utf8"));
}

async function readChunks() {
  return (await fs.readFile(path.join(DATA, "rag_ready_chunks.jsonl"), "utf8"))
    .trim().split(/\r?\n/).filter(Boolean).map((line) => JSON.parse(line));
}

test("seven-crop package is structurally valid and handoff-ready", async () => {
  const result = await validateCropData(DATA);
  assert.equal(result.ok, true, JSON.stringify(result.issues, null, 2));
  assert.equal(result.handoff_ready, true, JSON.stringify(result.readiness_blockers, null, 2));
  assert.equal(result.stats.crops, 7);
  assert.deepEqual(new Set(result.stats.cost_complete_crops), EXPECTED);
  assert.deepEqual(new Set(result.stats.roi_eligible_crops), EXPECTED);
});

test("unsupported Tomato data is absent", async () => {
  const normalized = await readNormalized();
  assert.equal(normalized.crops.some((crop) => crop.crop_id === "tomato"), false);
  assert.equal((await readChunks()).some((chunk) => chunk.crop_id === "tomato"), false);
});

test("SPAS humidity correction remains traceable", async () => {
  const normalized = await readNormalized();
  const humidityRows = normalized.crops.flatMap((crop) => crop.requirements)
    .filter((row) => row.parameter === "relative_humidity");
  assert.ok(humidityRows.length >= 7);
  for (const row of humidityRows) {
    assert.ok(row.value_min <= row.value_max);
    assert.match(row.notes, /reversed|Normalized/i);
    assert.equal(row.data_status, "calculated");
  }
});

test("mustard season conflict is resolved to Rabi", async () => {
  const normalized = await readNormalized();
  const mustard = normalized.crops.find((crop) => crop.crop_id === "mustard");
  assert.equal(mustard.primary_season, "Rabi");
  assert.ok(mustard.calendar.every((row) => row.season === "Rabi"));
  assert.ok(mustard.expected_yields.every((row) => row.season === "Rabi"));
});

test("all composite source IDs resolve and local source files are bundled", async () => {
  const normalized = await readNormalized();
  const sourceIds = new Set(normalized.source_manifest.map((source) => source.source_id));
  for (const chunk of await readChunks()) {
    for (const sourceId of chunk.source.split(/\s*\+\s*/)) {
      assert.ok(sourceIds.has(sourceId), `Missing source ${sourceId}`);
    }
  }
  const result = await validateCropData(DATA);
  assert.deepEqual(result.stats.unresolved_composite_source_components, []);
  assert.deepEqual(result.stats.referenced_source_files_not_included, []);
});

test("VAL-011 Wheat fields are aligned and project-owner resolved", async () => {
  const normalized = await readNormalized();
  const issue = normalized.validation_issues.find((row) => row.issue_id === "VAL-011");
  assert.deepEqual(
    {
      crop: issue.crop,
      crop_id: issue.crop_id,
      file: issue.file,
      row_or_record_id: issue.row_or_record_id,
      field_name: issue.field_name,
      issue_type: issue.issue_type,
      severity: issue.severity,
      source: issue.source,
      assigned_to: issue.assigned_to,
      status: issue.status,
    },
    {
      crop: "Wheat",
      crop_id: "wheat",
      file: "fertilizer_schedule.csv",
      row_or_record_id: "fert-031",
      field_name: "value/value_min/value_max",
      issue_type: "contradictory_interpretation",
      severity: "high",
      source: "src-calendar-wheat",
      assigned_to: "project_owner",
      status: "resolved_by_project_owner",
    },
  );
});

test("RAG chunks are explanatory and never calculator sources", async () => {
  const normalized = await readNormalized();
  assert.equal(normalized.calculator_policy.rag_chunks_are_calculator_inputs, false);
  assert.equal(normalized.calculator_policy.missing_numeric_values_must_remain_null, true);
  for (const chunk of await readChunks()) {
    assert.equal(chunk.calculator_source, false);
    assert.match(chunk.notes, /Calculators must read normalized structured records/i);
  }
});

test("portable manifest paths resolve under sources", async () => {
  const normalized = await readNormalized();
  const localPaths = normalized.source_manifest.map((source) => source.local_filename).filter(Boolean);
  assert.equal(localPaths.length, 9);
  for (const localPath of localPaths) {
    assert.doesNotMatch(localPath, /^[A-Za-z]:[\\/]|^\\\\|^\//);
    assert.doesNotMatch(localPath, /\\/);
    assert.match(localPath, /^sources\//);
    await fs.access(path.join(ROOT, localPath));
  }
});

test("validator checks exact CSV shape and CSV/JSON consistency", async () => {
  const result = await validateCropData(DATA);
  assert.equal(result.ok, true, JSON.stringify(result.issues, null, 2));
  assert.equal(result.stats.csv_files_shape_checked, 12);
  assert.equal(result.stats.csv_json_pairs_checked, 12);
});

test("financial projections are complete and internally consistent", async () => {
  const normalized = await readNormalized();
  for (const crop of normalized.crops) {
    assert.equal(crop.financial_readiness.complete_current_cost_available, true);
    assert.equal(crop.financial_readiness.complete_expected_yield_available, true);
    assert.equal(crop.financial_readiness.complete_market_price_available, true);
    assert.equal(crop.financial_readiness.compatible_financial_units, true);
    assert.equal(crop.financial_readiness.roi_profit_allowed, true);
    const projection = crop.financial_projection;
    assert.ok(projection);
    assert.ok(Math.abs(projection.revenue_bdt_per_acre - projection.expected_yield_kg_per_acre * projection.market_price_bdt_per_kg) <= 0.02);
    assert.ok(Math.abs(projection.net_profit_bdt_per_acre - (projection.revenue_bdt_per_acre - projection.total_cost_bdt_per_acre)) <= 0.02);
    assert.ok(Math.abs(projection.roi_percent - projection.net_profit_bdt_per_acre / projection.total_cost_bdt_per_acre * 100) <= 0.02);
  }
});

function financeFixture() {
  return {
    costs: [{
      cost_category: "current_total_production_cost",
      value: 50000,
      unit: "BDT_per_acre",
      data_status: "real",
      validation_status: "validated",
    }],
    expected_yields: [{
      value: 2000,
      unit: "kg_per_acre",
      data_status: "real",
      validation_status: "validated",
    }],
    market_price_assumptions: [{
      value: 40,
      unit: "BDT_per_kg",
      data_status: "real",
      validation_status: "validated",
    }],
  };
}

test("complete compatible inputs allow profit, ROI, and break-even calculation", () => {
  assert.equal(assessFinancialReadiness(financeFixture()).roi_profit_allowed, true);
});

test("missing yield blocks profit, ROI, and break-even calculation", () => {
  const crop = financeFixture();
  crop.expected_yields = [];
  const readiness = assessFinancialReadiness(crop);
  assert.equal(readiness.complete_expected_yield_available, false);
  assert.equal(readiness.roi_profit_allowed, false);
});

test("missing price blocks profit, ROI, and break-even calculation", () => {
  const crop = financeFixture();
  crop.market_price_assumptions[0].value = null;
  crop.market_price_assumptions[0].data_status = "missing";
  const readiness = assessFinancialReadiness(crop);
  assert.equal(readiness.complete_market_price_available, false);
  assert.equal(readiness.roi_profit_allowed, false);
});

test("incompatible financial units block profit, ROI, and break-even calculation", () => {
  const crop = financeFixture();
  crop.expected_yields[0].unit = "kg_per_hectare";
  const readiness = assessFinancialReadiness(crop);
  assert.equal(readiness.compatible_financial_units, false);
  assert.equal(readiness.roi_profit_allowed, false);
});
