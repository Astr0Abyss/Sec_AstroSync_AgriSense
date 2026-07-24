import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const EXPECTED_CROPS = new Set([
  "aman-rice", "aus-rice", "boro-rice", "maize",
  "mustard", "potato", "wheat",
]);
const ALLOWED_STATUS = new Set(["real", "sourced_default", "calculated", "mock", "missing"]);
const CSV_SCHEMAS = {
  "crop_master.csv": ["crop_id", "crop", "crop_name_bn", "scientific_name", "crop_category", "is_active", "primary_season", "value", "value_max", "unit", "metric", "source", "source_location", "source_year", "data_status", "validation_status", "risk_level", "notes"],
  "crop_requirements.csv": ["requirement_id", "crop", "crop_id", "season", "requirement_type", "growth_stage", "parameter", "value", "value_min", "value_max", "unit", "source", "source_location", "source_year", "data_status", "validation_status", "notes"],
  "crop_calendar.csv": ["calendar_id", "crop", "crop_id", "season", "activity_type", "activity", "start_month_day", "end_month_day", "value", "value_max", "unit", "source", "source_location", "source_year", "data_status", "validation_status", "notes"],
  "fertilizer_schedule.csv": ["fertilizer_id", "crop", "crop_id", "season", "growth_stage", "fertilizer_name", "value", "value_min", "value_max", "unit", "original_value_min", "original_value_max", "original_unit", "application_method", "source", "source_location", "source_year", "data_status", "validation_status", "notes"],
  "irrigation_schedule.csv": ["irrigation_id", "crop", "crop_id", "season", "growth_stage", "irrigation_event_no", "value", "value_max", "unit", "water_depth_mm", "method", "source", "source_location", "source_year", "data_status", "validation_status", "notes"],
  "crop_costs.csv": ["cost_id", "crop", "crop_id", "season", "cost_category", "item_name", "quantity_per_acre", "quantity_unit", "unit_cost_bdt", "value", "unit", "price_date", "location_scope", "calculation_rule", "source", "source_location", "source_year", "data_status", "validation_status", "notes"],
  "expected_yields.csv": ["yield_id", "crop", "crop_id", "season", "value", "value_min", "value_max", "unit", "source", "source_location", "source_year", "data_status", "validation_status", "notes"],
  "market_price_assumptions.csv": ["price_id", "crop", "crop_id", "commodity", "value", "value_min", "value_max", "unit", "price_date", "market_or_location", "price_basis", "source", "source_location", "source_year", "data_status", "validation_status", "notes"],
  "financial_projections.csv": ["projection_id", "crop", "crop_id", "season", "expected_yield_kg_per_acre", "market_price_bdt_per_kg", "total_cost_bdt_per_acre", "revenue_bdt_per_acre", "net_profit_bdt_per_acre", "roi_percent", "break_even_price_bdt_per_kg", "break_even_yield_kg_per_acre", "unit", "source", "source_location", "source_year", "data_status", "validation_status", "notes"],
  "source_manifest.csv": ["source_id", "title", "organization", "source_type", "source_quality", "language", "publication_year", "source_url", "local_filename", "accessed_date", "license_or_terms", "redistribution_status", "pages_or_sheets_used", "relevant_crops", "relevant_topics", "checksum_sha256", "review_status", "data_status", "notes"],
  "validation_issues.csv": ["issue_id", "crop", "crop_id", "file", "row_or_record_id", "field_name", "issue_type", "severity", "description", "suggested_action", "source", "assigned_to", "status", "value", "unit", "source_location", "source_year", "data_status", "validation_status", "notes"],
  "rag_ready_chunks.csv": ["chunk_id", "crop", "crop_id", "topic", "season", "language", "content", "keywords", "source", "source_title", "organization", "source_url", "source_location", "source_year", "data_status", "validation_status", "calculator_source", "notes"],
};
const REQUIRED_FILES = [
  ...Object.keys(CSV_SCHEMAS),
  "normalized_crop_data.json",
  "rag_ready_chunks.jsonl",
  "validation_report.md",
  "AgriSense_Crop_Data_Handoff.xlsx",
];
const PROVENANCE_FILES = [
  "crop_master.csv", "crop_requirements.csv", "crop_calendar.csv",
  "fertilizer_schedule.csv", "irrigation_schedule.csv", "crop_costs.csv",
  "expected_yields.csv", "market_price_assumptions.csv", "financial_projections.csv",
];
const MISSING_SENSITIVE_NUMERIC_FIELDS = new Set([
  "value", "value_min", "value_max", "quantity_per_acre",
  "unit_cost_bdt", "water_depth_mm", "original_value_min", "original_value_max",
]);

function parseCsvDetailed(text) {
  const records = [];
  let row = [];
  let value = "";
  let quoted = false;
  let line = 1;
  let rowStartLine = 1;
  for (let i = 0; i < text.length; i += 1) {
    const char = text[i];
    if (quoted) {
      if (char === '"' && text[i + 1] === '"') {
        value += '"';
        i += 1;
      } else if (char === '"') {
        quoted = false;
      } else {
        value += char;
        if (char === "\n") line += 1;
      }
    } else if (char === '"') {
      quoted = true;
    } else if (char === ",") {
      row.push(value);
      value = "";
    } else if (char === "\n") {
      row.push(value.replace(/\r$/, ""));
      records.push({ cells: row, line: rowStartLine });
      row = [];
      value = "";
      line += 1;
      rowStartLine = line;
    } else {
      value += char;
    }
  }
  if (quoted) throw new Error("CSV ends inside a quoted field.");
  if (value.length || row.length) {
    row.push(value.replace(/\r$/, ""));
    records.push({ cells: row, line: rowStartLine });
  }
  const nonBlank = records.filter((record) => record.cells.some((cell) => cell !== ""));
  const [headerRecord, ...dataRecords] = nonBlank;
  const headers = headerRecord?.cells ?? [];
  return {
    headers,
    rawRows: dataRecords,
    rows: dataRecords.map((record) => Object.fromEntries(headers.map((header, index) => [header, record.cells[index] ?? ""]))),
  };
}

function numberOrNull(value) {
  if (value === "" || value === null || value === undefined) return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : NaN;
}

function addIssue(issues, severity, file, row, message) {
  issues.push({ severity, file, row, message });
}

function splitSourceIds(value) {
  return String(value ?? "").split(/\s*\+\s*/).map((item) => item.trim()).filter(Boolean);
}

function isAbsoluteFilePath(value) {
  return /^[A-Za-z]:[\\/]/.test(value) || /^\\\\/.test(value) || /^\/(?!\/)/.test(value);
}

function toComparable(value) {
  if (value === null || value === undefined) return "";
  if (typeof value === "boolean") return value ? "true" : "false";
  return String(value);
}

function compareRowsById({ issues, file, csvRows, jsonRows, idField, fields }) {
  const csvMap = new Map(csvRows.map((row) => [row[idField], row]));
  const jsonMap = new Map(jsonRows.map((row) => [row[idField], row]));
  const csvIds = [...csvMap.keys()].sort();
  const jsonIds = [...jsonMap.keys()].sort();
  if (JSON.stringify(csvIds) !== JSON.stringify(jsonIds)) {
    addIssue(issues, "error", file, null, `CSV/JSON ${idField} sets differ.`);
    return;
  }
  for (const id of csvIds) {
    const csv = csvMap.get(id);
    const json = jsonMap.get(id);
    for (const field of fields) {
      if (toComparable(csv[field]) !== toComparable(json[field])) {
        addIssue(issues, "error", file, null, `CSV/JSON mismatch for ${id}.${field}: CSV=${JSON.stringify(csv[field])}, JSON=${JSON.stringify(json[field])}.`);
      }
    }
  }
}

function flattenNormalized(normalized, field) {
  return normalized.crops.flatMap((crop) => crop[field] ?? []);
}

function numericProjectionFields(value, prefix = "") {
  const found = [];
  if (!value || typeof value !== "object") return found;
  for (const [key, child] of Object.entries(value)) {
    const keyPath = prefix ? `${prefix}.${key}` : key;
    if (typeof child === "number" && /(^|_)(roi|profit|net_profit|break_even)($|_)/i.test(key)) {
      found.push(keyPath);
    } else if (child && typeof child === "object") {
      found.push(...numericProjectionFields(child, keyPath));
    }
  }
  return found;
}

function isCompletePositiveRecord(row) {
  return Boolean(
    row
    && row.data_status !== "missing"
    && row.validation_status !== "missing"
    && Number.isFinite(Number(row.value))
    && Number(row.value) > 0,
  );
}

export function assessFinancialReadiness(crop) {
  const cost = (crop.costs ?? []).find((row) => row.cost_category === "current_total_production_cost");
  const expectedYield = (crop.expected_yields ?? [])[0];
  const marketPrice = (crop.market_price_assumptions ?? [])[0];
  const completeCurrentCost = isCompletePositiveRecord(cost);
  const completeExpectedYield = isCompletePositiveRecord(expectedYield);
  const completeMarketPrice = isCompletePositiveRecord(marketPrice);
  const compatibleUnits = Boolean(
    cost?.unit === "BDT_per_acre"
    && expectedYield?.unit === "kg_per_acre"
    && marketPrice?.unit === "BDT_per_kg",
  );
  return {
    complete_current_cost_available: completeCurrentCost,
    complete_expected_yield_available: completeExpectedYield,
    complete_market_price_available: completeMarketPrice,
    compatible_financial_units: compatibleUnits,
    roi_profit_allowed: completeCurrentCost && completeExpectedYield && completeMarketPrice && compatibleUnits,
    cost,
    expected_yield: expectedYield,
    market_price: marketPrice,
  };
}

export async function validateCropData(dataDir) {
  const issues = [];
  const warnings = [];
  const parsed = {};
  const loaded = {};
  for (const filename of REQUIRED_FILES) {
    try {
      await fs.access(path.join(dataDir, filename));
    } catch {
      addIssue(issues, "error", filename, null, "Required file is missing.");
    }
  }
  if (issues.some((issue) => issue.severity === "error")) {
    return { ok: false, handoff_ready: false, issues, warnings, readiness_blockers: ["Required files are missing."], stats: {} };
  }

  for (const [filename, expectedHeaders] of Object.entries(CSV_SCHEMAS)) {
    try {
      parsed[filename] = parseCsvDetailed(await fs.readFile(path.join(dataDir, filename), "utf8"));
    } catch (error) {
      addIssue(issues, "error", filename, null, error.message);
      continue;
    }
    loaded[filename] = parsed[filename].rows;
    const actualHeaders = parsed[filename].headers;
    if (actualHeaders.length !== expectedHeaders.length || actualHeaders.some((header, index) => header !== expectedHeaders[index])) {
      addIssue(issues, "error", filename, 1, `CSV schema mismatch. Expected ${expectedHeaders.length} ordered columns; found ${actualHeaders.length}.`);
    }
    for (const rawRow of parsed[filename].rawRows) {
      if (rawRow.cells.length !== expectedHeaders.length) {
        addIssue(issues, "error", filename, rawRow.line, `Exact column-count failure: expected ${expectedHeaders.length}, found ${rawRow.cells.length}.`);
      }
    }
  }

  const master = loaded["crop_master.csv"] ?? [];
  const masterIds = new Set(master.map((row) => row.crop_id));
  for (const cropId of EXPECTED_CROPS) {
    if (!masterIds.has(cropId)) addIssue(issues, "error", "crop_master.csv", null, `Missing canonical crop ${cropId}.`);
  }
  for (const cropId of masterIds) {
    if (!EXPECTED_CROPS.has(cropId)) addIssue(issues, "error", "crop_master.csv", null, `Unexpected crop_id ${cropId}.`);
  }
  if (masterIds.size !== master.length) addIssue(issues, "error", "crop_master.csv", null, "Duplicate crop_id detected.");
  for (const [filename, rows] of Object.entries(loaded)) {
    if (rows.some((row) => row.crop_id === "tomato" || String(row.crop ?? "").toLowerCase() === "tomato")) {
      addIssue(issues, "error", filename, null, "Unsupported Tomato record remains after the seven-crop scope change.");
    }
  }

  const sources = loaded["source_manifest.csv"] ?? [];
  const sourceIds = new Set(sources.map((row) => row.source_id));
  const duplicateSourceIds = sources.map((row) => row.source_id).filter((id, index, all) => all.indexOf(id) !== index);
  if (duplicateSourceIds.length) addIssue(issues, "error", "source_manifest.csv", null, `Duplicate source IDs: ${[...new Set(duplicateSourceIds)].join(", ")}.`);

  const unresolvedCompositeSources = [];
  const validateSourceExpression = (value, file, row) => {
    const ids = splitSourceIds(value);
    if (!ids.length) {
      addIssue(issues, "error", file, row, "Source expression is empty.");
      return;
    }
    for (const sourceId of ids) {
      if (!sourceIds.has(sourceId)) {
        unresolvedCompositeSources.push(sourceId);
        addIssue(issues, "error", file, row, `Composite source component ${sourceId} does not resolve in source_manifest.csv.`);
      }
    }
  };

  for (const filename of PROVENANCE_FILES) {
    const rows = loaded[filename] ?? [];
    const idFields = Object.keys(rows[0] ?? {}).filter((field) => field.endsWith("_id") && field !== "crop_id");
    for (const [index, row] of rows.entries()) {
      const line = parsed[filename].rawRows[index]?.line ?? index + 2;
      if (!EXPECTED_CROPS.has(row.crop_id)) addIssue(issues, "error", filename, line, `Non-canonical crop_id ${row.crop_id}.`);
      for (const field of ["crop", "unit", "source", "source_location", "data_status", "validation_status", "notes"]) {
        if (!row[field] && !(row.data_status === "missing" && field === "unit")) {
          addIssue(issues, "error", filename, line, `Required provenance field ${field} is empty.`);
        }
      }
      if (!ALLOWED_STATUS.has(row.data_status)) addIssue(issues, "error", filename, line, `Invalid data_status ${row.data_status}.`);
      const value = numberOrNull(row.value);
      const min = numberOrNull(row.value_min);
      const max = numberOrNull(row.value_max);
      if (Number.isNaN(value) || Number.isNaN(min) || Number.isNaN(max)) addIssue(issues, "error", filename, line, "Numeric field contains a non-numeric value.");
      for (const [field, numeric] of [["value", value], ["value_min", min], ["value_max", max]]) {
        if (numeric !== null && numeric < 0) addIssue(issues, "error", filename, line, `${field} is impossibly negative.`);
      }
      if (min !== null && max !== null && min > max) addIssue(issues, "error", filename, line, "Range minimum is greater than maximum.");
      if (row.data_status === "missing" || row.validation_status === "missing") {
        for (const field of MISSING_SENSITIVE_NUMERIC_FIELDS) {
          if (Object.hasOwn(row, field) && numberOrNull(row[field]) === 0) {
            addIssue(issues, "error", filename, line, `Missing-to-zero error: ${field} is 0 while the record is missing.`);
          }
        }
      }
      validateSourceExpression(row.source, filename, line);
    }
    for (const idField of idFields) {
      const ids = rows.map((row) => row[idField]).filter(Boolean);
      if (new Set(ids).size !== ids.length) addIssue(issues, "error", filename, null, `Duplicate ${idField} detected.`);
    }
  }

  for (const [index, row] of (loaded["validation_issues.csv"] ?? []).entries()) {
    validateSourceExpression(row.source, "validation_issues.csv", parsed["validation_issues.csv"].rawRows[index]?.line ?? index + 2);
  }

  const val011 = (loaded["validation_issues.csv"] ?? []).find((row) => row.issue_id === "VAL-011");
  const expectedVal011 = {
    crop: "Wheat", crop_id: "wheat", file: "fertilizer_schedule.csv",
    row_or_record_id: "fert-031", field_name: "value/value_min/value_max",
    issue_type: "contradictory_interpretation", severity: "high",
    source: "src-calendar-wheat", assigned_to: "project_owner",
    status: "resolved_by_project_owner", data_status: "calculated", validation_status: "resolved_by_project_owner",
  };
  if (!val011) {
    addIssue(issues, "error", "validation_issues.csv", null, "VAL-011 is missing.");
  } else {
    for (const [field, expected] of Object.entries(expectedVal011)) {
      if (val011[field] !== expected) addIssue(issues, "error", "validation_issues.csv", null, `VAL-011 column alignment failure for ${field}: expected ${expected}, found ${val011[field]}.`);
    }
  }

  const packageRoot = path.resolve(dataDir, "..", "..");
  const referencedSourceFilesNotIncluded = [];
  for (const [index, source] of sources.entries()) {
    const localPath = source.local_filename;
    if (!localPath) continue;
    const line = parsed["source_manifest.csv"].rawRows[index]?.line ?? index + 2;
    if (isAbsoluteFilePath(localPath)) {
      addIssue(issues, "error", "source_manifest.csv", line, `Absolute local source path is not portable: ${localPath}.`);
      continue;
    }
    if (localPath.includes("\\")) addIssue(issues, "error", "source_manifest.csv", line, `Portable local source path must use forward slashes: ${localPath}.`);
    const resolved = path.resolve(packageRoot, localPath);
    if (!resolved.startsWith(packageRoot + path.sep)) {
      addIssue(issues, "error", "source_manifest.csv", line, `Local source path escapes the handoff root: ${localPath}.`);
      continue;
    }
    try {
      await fs.access(resolved);
    } catch {
      referencedSourceFilesNotIncluded.push({ source_id: source.source_id, relative_path: localPath });
    }
  }
  if (referencedSourceFilesNotIncluded.length) {
    warnings.push({
      severity: "medium",
      file: "source_manifest.csv",
      message: `${referencedSourceFilesNotIncluded.length} referenced source files are not included in the handoff package.`,
      files: referencedSourceFilesNotIncluded,
    });
  }

  const calendar = loaded["crop_calendar.csv"] ?? [];
  const calendarKeys = calendar.map((row) => [row.crop_id, row.season, row.activity_type, row.activity, row.start_month_day, row.value].join("|"));
  if (new Set(calendarKeys).size !== calendarKeys.length) addIssue(issues, "error", "crop_calendar.csv", null, "Duplicated calendar activity detected.");

  const fertilizer = (loaded["fertilizer_schedule.csv"] ?? []).filter((row) => row.fertilizer_name);
  const groupedFertilizer = new Map();
  for (const row of fertilizer) {
    const key = [row.crop_id, row.season, row.growth_stage, row.fertilizer_name].join("|");
    const signature = [row.value_min, row.value_max, row.unit].join("|");
    if (!groupedFertilizer.has(key)) groupedFertilizer.set(key, new Set());
    groupedFertilizer.get(key).add(signature);
  }
  for (const [key, signatures] of groupedFertilizer.entries()) {
    if (signatures.size > 1) addIssue(issues, "error", "fertilizer_schedule.csv", null, `Contradictory duplicate fertilizer values for ${key}.`);
  }

  const normalized = JSON.parse(await fs.readFile(path.join(dataDir, "normalized_crop_data.json"), "utf8"));
  const jsonCropIds = new Set(normalized.crops.map((crop) => crop.crop_id));
  if (jsonCropIds.size !== EXPECTED_CROPS.size || [...EXPECTED_CROPS].some((id) => !jsonCropIds.has(id))) {
    addIssue(issues, "error", "normalized_crop_data.json", null, "JSON crop set does not match the canonical seven crops.");
  }
  if (normalized.calculator_policy?.rag_chunks_are_calculator_inputs !== false
      || normalized.calculator_policy?.missing_numeric_values_must_remain_null !== true
      || normalized.calculator_policy?.roi_profit_requires_complete_current_cost !== true
      || normalized.calculator_policy?.roi_profit_requires_complete_expected_yield !== true
      || normalized.calculator_policy?.roi_profit_requires_complete_market_price !== true
      || normalized.calculator_policy?.financial_inputs_must_use_compatible_units !== true
      || normalized.calculator_policy?.projection_inputs_must_match_structured_records !== true) {
    addIssue(issues, "error", "normalized_crop_data.json", null, "Calculator policy is missing or unsafe.");
  }

  const jsonMaster = normalized.crops.map((crop) => ({
    crop_id: crop.crop_id,
    crop: crop.crop,
    crop_name_bn: crop.crop_name_bn,
    scientific_name: crop.scientific_name,
    crop_category: crop.category,
    is_active: "true",
    primary_season: crop.primary_season,
    value: crop.growth_duration?.value,
    value_max: crop.growth_duration?.value_max,
    unit: crop.growth_duration?.unit,
    metric: "growth_duration",
    source: crop.growth_duration?.source,
    source_location: crop.growth_duration?.source_location,
    source_year: crop.growth_duration?.source_year,
    data_status: crop.growth_duration?.data_status,
    validation_status: crop.growth_duration?.validation_status,
    risk_level: master.find((row) => row.crop_id === crop.crop_id)?.risk_level,
    notes: crop.growth_duration?.notes,
  }));
  const consistencyPairs = [
    ["crop_master.csv", master, jsonMaster, "crop_id"],
    ["crop_requirements.csv", loaded["crop_requirements.csv"], flattenNormalized(normalized, "requirements"), "requirement_id"],
    ["crop_calendar.csv", loaded["crop_calendar.csv"], flattenNormalized(normalized, "calendar"), "calendar_id"],
    ["fertilizer_schedule.csv", loaded["fertilizer_schedule.csv"], flattenNormalized(normalized, "fertilizer_schedule"), "fertilizer_id"],
    ["irrigation_schedule.csv", loaded["irrigation_schedule.csv"], flattenNormalized(normalized, "irrigation_schedule"), "irrigation_id"],
    ["crop_costs.csv", loaded["crop_costs.csv"], flattenNormalized(normalized, "costs"), "cost_id"],
    ["expected_yields.csv", loaded["expected_yields.csv"], flattenNormalized(normalized, "expected_yields"), "yield_id"],
    ["market_price_assumptions.csv", loaded["market_price_assumptions.csv"], flattenNormalized(normalized, "market_price_assumptions"), "price_id"],
    ["financial_projections.csv", loaded["financial_projections.csv"], normalized.crops.map((crop) => crop.financial_projection), "projection_id"],
    ["source_manifest.csv", loaded["source_manifest.csv"], normalized.source_manifest, "source_id"],
    ["validation_issues.csv", loaded["validation_issues.csv"], normalized.validation_issues, "issue_id"],
  ];
  for (const [file, csvRows, jsonRows, idField] of consistencyPairs) {
    compareRowsById({
      issues, file, csvRows: csvRows ?? [], jsonRows: jsonRows ?? [], idField,
      fields: CSV_SCHEMAS[file],
    });
  }

  const jsonlText = await fs.readFile(path.join(dataDir, "rag_ready_chunks.jsonl"), "utf8");
  const jsonlLines = jsonlText.trim() ? jsonlText.trim().split(/\r?\n/) : [];
  const chunks = jsonlLines.map((line, index) => {
    try {
      return JSON.parse(line);
    } catch {
      addIssue(issues, "error", "rag_ready_chunks.jsonl", index + 1, "Invalid JSONL record.");
      return null;
    }
  }).filter(Boolean);
  compareRowsById({
    issues,
    file: "rag_ready_chunks.csv",
    csvRows: loaded["rag_ready_chunks.csv"] ?? [],
    jsonRows: chunks,
    idField: "chunk_id",
    fields: CSV_SCHEMAS["rag_ready_chunks.csv"],
  });
  const chunkIds = chunks.map((chunk) => chunk.chunk_id);
  if (new Set(chunkIds).size !== chunkIds.length) addIssue(issues, "error", "rag_ready_chunks.jsonl", null, "Duplicate chunk_id detected.");
  for (const [index, chunk] of chunks.entries()) {
    if (!EXPECTED_CROPS.has(chunk.crop_id)) addIssue(issues, "error", "rag_ready_chunks.jsonl", index + 1, `Unknown crop_id ${chunk.crop_id}.`);
    validateSourceExpression(chunk.source, "rag_ready_chunks.jsonl", index + 1);
    if (!chunk.content || chunk.content.length < 40) addIssue(issues, "error", "rag_ready_chunks.jsonl", index + 1, "Chunk content is too short for useful retrieval.");
    if (chunk.calculator_source !== false) addIssue(issues, "error", "rag_ready_chunks.jsonl", index + 1, "RAG chunk is not explicitly excluded as calculator source.");
    if (chunk.data_status === "missing" && /\b0+(?:\.0+)?\s*BDT\b/i.test(chunk.content)) {
      addIssue(issues, "error", "rag_ready_chunks.jsonl", index + 1, "Missing-to-zero error in RAG text.");
    }
  }

  const costCompleteCrops = [];
  const financialInputCompleteCrops = [];
  const roiEligibleCrops = [];
  for (const crop of normalized.crops) {
    const assessed = assessFinancialReadiness(crop);
    if (assessed.complete_current_cost_available) costCompleteCrops.push(crop.crop_id);
    if (assessed.complete_current_cost_available
        && assessed.complete_expected_yield_available
        && assessed.complete_market_price_available
        && assessed.compatible_financial_units) {
      financialInputCompleteCrops.push(crop.crop_id);
    }
    const readiness = crop.financial_readiness;
    if (!readiness) {
      addIssue(issues, "error", "normalized_crop_data.json", null, `${crop.crop_id} is missing financial_readiness.`);
      continue;
    }
    for (const field of [
      "complete_current_cost_available",
      "complete_expected_yield_available",
      "complete_market_price_available",
      "compatible_financial_units",
      "roi_profit_allowed",
    ]) {
      if (readiness[field] !== assessed[field]) {
        addIssue(issues, "error", "normalized_crop_data.json", null, `${crop.crop_id} ${field} does not match structured financial inputs.`);
      }
    }
    if (readiness.roi_profit_allowed === true) roiEligibleCrops.push(crop.crop_id);
    const numericProjectionKeys = numericProjectionFields(crop);
    if (!assessed.roi_profit_allowed && numericProjectionKeys.length) {
      addIssue(issues, "error", "normalized_crop_data.json", null, `${crop.crop_id} contains numeric ROI/profit/break-even fields without complete compatible cost, yield, and price inputs: ${numericProjectionKeys.join(", ")}.`);
    }
    if (assessed.roi_profit_allowed) {
      const projection = crop.financial_projection;
      if (!projection) {
        addIssue(issues, "error", "normalized_crop_data.json", null, `${crop.crop_id} is finance-ready but has no projection.`);
      } else {
        const close = (actual, expected, tolerance = 0.02) => Math.abs(Number(actual) - Number(expected)) <= tolerance;
        if (!close(projection.total_cost_bdt_per_acre, assessed.cost.value)) {
          addIssue(issues, "error", "normalized_crop_data.json", null, `${crop.crop_id} projection cost does not match current_total_production_cost.`);
        }
        if (!close(projection.expected_yield_kg_per_acre, assessed.expected_yield.value)) {
          addIssue(issues, "error", "normalized_crop_data.json", null, `${crop.crop_id} projection yield does not match expected_yields.`);
        }
        if (!close(projection.market_price_bdt_per_kg, assessed.market_price.value)) {
          addIssue(issues, "error", "normalized_crop_data.json", null, `${crop.crop_id} projection price does not match market_price_assumptions.`);
        }
      }
    }
  }

  const projections = loaded["financial_projections.csv"] ?? [];
  for (const [index, row] of projections.entries()) {
    const line = parsed["financial_projections.csv"].rawRows[index]?.line ?? index + 2;
    const yieldValue = Number(row.expected_yield_kg_per_acre);
    const price = Number(row.market_price_bdt_per_kg);
    const cost = Number(row.total_cost_bdt_per_acre);
    const revenue = Number(row.revenue_bdt_per_acre);
    const profit = Number(row.net_profit_bdt_per_acre);
    const roi = Number(row.roi_percent);
    const breakEvenPrice = Number(row.break_even_price_bdt_per_kg);
    const breakEvenYield = Number(row.break_even_yield_kg_per_acre);
    if (![yieldValue, price, cost, revenue, profit, roi, breakEvenPrice, breakEvenYield].every(Number.isFinite)) {
      addIssue(issues, "error", "financial_projections.csv", line, "Projection contains a non-numeric calculator field.");
      continue;
    }
    if (yieldValue <= 0 || price <= 0 || cost <= 0) {
      addIssue(issues, "error", "financial_projections.csv", line, "Yield, price, and complete cost must be positive before financial calculation.");
      continue;
    }
    const close = (actual, expected, tolerance = 0.02) => Math.abs(actual - expected) <= tolerance;
    if (!close(revenue, yieldValue * price)) addIssue(issues, "error", "financial_projections.csv", line, "Revenue is inconsistent with yield × price.");
    if (!close(profit, revenue - cost)) addIssue(issues, "error", "financial_projections.csv", line, "Net profit is inconsistent with revenue − cost.");
    if (!close(roi, (profit / cost) * 100)) addIssue(issues, "error", "financial_projections.csv", line, "ROI is inconsistent with net profit ÷ cost.");
    if (!close(breakEvenPrice, cost / yieldValue)) addIssue(issues, "error", "financial_projections.csv", line, "Break-even price is inconsistent with cost ÷ yield.");
    if (!close(breakEvenYield, cost / price, 0.11)) addIssue(issues, "error", "financial_projections.csv", line, "Break-even yield is inconsistent with cost ÷ price.");
  }

  const readinessBlockers = [];
  if (financialInputCompleteCrops.length < EXPECTED_CROPS.size) {
    readinessBlockers.push(`Complete compatible cost, yield, and price inputs are unavailable for ${EXPECTED_CROPS.size - financialInputCompleteCrops.length} of ${EXPECTED_CROPS.size} crops; profit, ROI, and break-even must remain disabled for those crops.`);
  }
  if (referencedSourceFilesNotIncluded.length) {
    readinessBlockers.push(`${referencedSourceFilesNotIncluded.length} referenced source files are not included in the handoff package.`);
  }
  const openHumanIssues = (loaded["validation_issues.csv"] ?? []).filter((row) => row.status === "open");
  if (openHumanIssues.length) readinessBlockers.push(`${openHumanIssues.length} validation issues still require human/data-owner review.`);

  const stats = {
    crops: master.length,
    sources: sources.length,
    rag_chunks: chunks.length,
    validation_issues_recorded: (loaded["validation_issues.csv"] ?? []).length,
    rows_checked: PROVENANCE_FILES.reduce((sum, filename) => sum + (loaded[filename]?.length ?? 0), 0),
    csv_files_shape_checked: Object.keys(CSV_SCHEMAS).length,
    csv_json_pairs_checked: consistencyPairs.length + 1,
    composite_source_components_checked: [
      ...PROVENANCE_FILES.flatMap((filename) => (loaded[filename] ?? []).flatMap((row) => splitSourceIds(row.source))),
      ...(loaded["validation_issues.csv"] ?? []).flatMap((row) => splitSourceIds(row.source)),
      ...chunks.flatMap((chunk) => splitSourceIds(chunk.source)),
    ].length,
    unresolved_composite_source_components: [...new Set(unresolvedCompositeSources)],
    referenced_source_files_not_included: referencedSourceFilesNotIncluded,
    cost_complete_crops: costCompleteCrops,
    financial_input_complete_crops: financialInputCompleteCrops,
    roi_eligible_crops: roiEligibleCrops,
  };
  const ok = !issues.some((issue) => issue.severity === "error");
  return {
    ok,
    handoff_ready: ok && readinessBlockers.length === 0,
    issues,
    warnings,
    readiness_blockers: readinessBlockers,
    stats,
  };
}

const invokedDirectly = process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (invokedDirectly) {
  const dataDir = path.resolve(process.argv[2] ?? path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "data", "crops"));
  const result = await validateCropData(dataDir);
  console.log(JSON.stringify(result, null, 2));
  process.exitCode = result.ok ? 0 : 1;
}
