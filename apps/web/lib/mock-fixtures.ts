import type {
  AgentStatus,
  ReadinessResponse,
  StandardApiError,
  ToolCallTraceStatus,
} from "@agrisense/shared";

export type FarmFieldStatus = "confirmed" | "missing";

export interface FarmFieldFixture {
  id: string;
  label: string;
  value: string;
  status: FarmFieldStatus;
}

export interface ChatMessageFixture {
  id: string;
  sender: "advisor" | "farmer";
  body: string;
  timestamp: string;
}

export interface CropFixture {
  id: string;
  rank: number;
  name: string;
  localName: string;
  score: number;
  waterNeed: string;
  risk: "Low" | "Medium";
  yieldRange: string;
  roughCost: string;
  roughProfit: string;
  reasons: string[];
  scoreBreakdown: Array<{ label: string; score: number }>;
  sourceCount: number;
}

export interface SeasonActivityFixture {
  id: string;
  date: string;
  dayLabel: string;
  category:
    | "Preparation"
    | "Sowing"
    | "Nutrition"
    | "Water"
    | "Protection"
    | "Harvest";
  title: string;
  description: string;
  quantity: string;
  cost: string;
  source: string;
  weatherNote?: string;
}

export interface FinanceItemFixture {
  id: string;
  label: string;
  quantity: string;
  unitCost: number;
  total: string;
  source: string;
}

export interface FinanceScenarioFixture {
  totalCost: string;
  yield: string;
  revenue: string;
  profit: string;
  roi: string;
  breakEven: string;
}

export interface TraceEventFixture {
  id: string;
  eventType:
    | "run.started"
    | "node.started"
    | "node.completed"
    | "tool.started"
    | "tool.completed"
    | "retrieval.completed"
    | "calculation.completed"
    | "input.required"
    | "run.completed"
    | "run.failed";
  title: string;
  node: string;
  elapsed: string;
  status: ToolCallTraceStatus;
  summary: string;
  details: Record<string, string | string[]>;
  delayMs: number;
}

export const demoRunStatus: AgentStatus = "completed";

export const farmFields: FarmFieldFixture[] = [
  {
    id: "location",
    label: "Location",
    value: "Rangpur Sadar, Rangpur",
    status: "confirmed",
  },
  {
    id: "farm-size",
    label: "Farm size",
    value: "1.00 acre",
    status: "confirmed",
  },
  {
    id: "soil",
    label: "Soil type",
    value: "Loam",
    status: "confirmed",
  },
  {
    id: "season",
    label: "Target season",
    value: "Rabi 2026–27",
    status: "confirmed",
  },
  {
    id: "water",
    label: "Water availability",
    value: "Still needed",
    status: "missing",
  },
  {
    id: "budget",
    label: "Budget",
    value: "Still needed",
    status: "missing",
  },
];

export const intakeMessages: ChatMessageFixture[] = [
  {
    id: "message-1",
    sender: "farmer",
    body: "I have one acre near Rangpur and want a good winter crop.",
    timestamp: "09:41",
  },
  {
    id: "message-2",
    sender: "advisor",
    body: "I can help compare suitable crops. I’ve noted your location, land size, loam soil, and Rabi season. How reliable is your irrigation water?",
    timestamp: "09:41",
  },
];

export const crops: CropFixture[] = [
  {
    id: "mustard",
    rank: 1,
    name: "Mustard",
    localName: "সরিষা",
    score: 92,
    waterNeed: "Low–medium",
    risk: "Low",
    yieldRange: "0.70–0.90 t / acre",
    roughCost: "৳52k–৳59k",
    roughProfit: "৳61k–৳78k",
    reasons: [
      "Strong Rabi-season match for the fixture profile.",
      "Lower water demand fits the assumed limited irrigation scenario.",
      "Projected base cost stays inside the fixture budget.",
    ],
    scoreBreakdown: [
      { label: "Season", score: 25 },
      { label: "Soil", score: 20 },
      { label: "Water", score: 18 },
      { label: "Budget", score: 16 },
      { label: "Weather", score: 13 },
    ],
    sourceCount: 3,
  },
  {
    id: "maize",
    rank: 2,
    name: "Maize",
    localName: "ভুট্টা",
    score: 84,
    waterNeed: "Medium",
    risk: "Medium",
    yieldRange: "3.1–3.8 t / acre",
    roughCost: "৳66k–৳76k",
    roughProfit: "৳52k–৳70k",
    reasons: [
      "Good loam-soil fit in the illustrative scoring profile.",
      "Forecast temperature range is shown as compatible in the demo.",
      "Higher irrigation and input exposure lowers the fixture score.",
    ],
    scoreBreakdown: [
      { label: "Season", score: 23 },
      { label: "Soil", score: 20 },
      { label: "Water", score: 13 },
      { label: "Budget", score: 14 },
      { label: "Weather", score: 14 },
    ],
    sourceCount: 2,
  },
  {
    id: "potato",
    rank: 3,
    name: "Potato",
    localName: "আলু",
    score: 78,
    waterNeed: "Medium–high",
    risk: "Medium",
    yieldRange: "7.5–9.0 t / acre",
    roughCost: "৳118k–৳136k",
    roughProfit: "৳44k–৳73k",
    reasons: [
      "Season and location score well in the isolated fixture.",
      "Higher seed and protection costs create budget pressure.",
      "Weather sensitivity raises the displayed risk level.",
    ],
    scoreBreakdown: [
      { label: "Season", score: 24 },
      { label: "Soil", score: 18 },
      { label: "Water", score: 12 },
      { label: "Budget", score: 10 },
      { label: "Weather", score: 14 },
    ],
    sourceCount: 3,
  },
];

export const seasonActivities: SeasonActivityFixture[] = [
  {
    id: "activity-1",
    date: "2026-10-27",
    dayLabel: "27 Oct",
    category: "Preparation",
    title: "Prepare the field",
    description:
      "Create a fine, level seedbed and confirm drainage before sowing.",
    quantity: "2–3 passes",
    cost: "৳12,000",
    source: "Mock agronomy source · fixture §2",
  },
  {
    id: "activity-2",
    date: "2026-11-02",
    dayLabel: "02 Nov",
    category: "Sowing",
    title: "Sow mustard seed",
    description:
      "Use the approved seed rate and maintain even row spacing.",
    quantity: "Fixture: 2.5 kg",
    cost: "৳3,500",
    source: "Mock crop guide · fixture §3",
    weatherNote: "Demo rule: postpone if forecast rain exceeds 20 mm.",
  },
  {
    id: "activity-3",
    date: "2026-11-23",
    dayLabel: "23 Nov",
    category: "Nutrition",
    title: "First nutrition checkpoint",
    description:
      "Confirm crop establishment before applying the fixture input schedule.",
    quantity: "Fixture schedule",
    cost: "৳5,400",
    source: "Mock crop guide · fixture table 4",
  },
  {
    id: "activity-4",
    date: "2026-12-07",
    dayLabel: "07 Dec",
    category: "Water",
    title: "Irrigation checkpoint",
    description:
      "Check soil moisture before applying water; do not irrigate automatically.",
    quantity: "Need-based",
    cost: "৳2,000",
    source: "Mock water guide · fixture §1",
    weatherNote: "Demo weather snapshot shows 4.8 mm seven-day rainfall.",
  },
  {
    id: "activity-5",
    date: "2026-12-21",
    dayLabel: "21 Dec",
    category: "Protection",
    title: "Weed and pest review",
    description:
      "Inspect the field and escalate uncertain symptoms before treatment.",
    quantity: "Field review",
    cost: "৳3,000",
    source: "Mock IPM guide · fixture §5",
  },
  {
    id: "activity-6",
    date: "2027-02-03",
    dayLabel: "03 Feb",
    category: "Harvest",
    title: "Harvest window opens",
    description:
      "Confirm crop maturity and dry conditions before starting harvest.",
    quantity: "1.00 acre",
    cost: "৳9,000",
    source: "Mock crop guide · fixture §8",
  },
];

export const financeItems: FinanceItemFixture[] = [
  {
    id: "land-prep",
    label: "Machinery & land preparation",
    quantity: "1 acre",
    unitCost: 12000,
    total: "৳12,000",
    source: "Configurable fixture",
  },
  {
    id: "seed",
    label: "Seed",
    quantity: "2.5 kg",
    unitCost: 1400,
    total: "৳3,500",
    source: "Configurable fixture",
  },
  {
    id: "fertilizer",
    label: "Fertilizer",
    quantity: "Fixture bundle",
    unitCost: 9000,
    total: "৳9,000",
    source: "Mock source table",
  },
  {
    id: "labor",
    label: "Labor",
    quantity: "15 person-days",
    unitCost: 1000,
    total: "৳15,000",
    source: "Configurable fixture",
  },
  {
    id: "irrigation",
    label: "Irrigation",
    quantity: "2 events",
    unitCost: 2000,
    total: "৳4,000",
    source: "Configurable fixture",
  },
  {
    id: "protection",
    label: "Crop protection",
    quantity: "Allowance",
    unitCost: 3000,
    total: "৳3,000",
    source: "Configurable fixture",
  },
  {
    id: "transport",
    label: "Transport",
    quantity: "Allowance",
    unitCost: 4000,
    total: "৳4,000",
    source: "Configurable fixture",
  },
  {
    id: "contingency",
    label: "Contingency",
    quantity: "Allowance",
    unitCost: 5000,
    total: "৳5,000",
    source: "Deterministic fixture rule",
  },
];

export const financeScenarios = {
  Low: {
    totalCost: "৳58,200",
    yield: "0.70 t",
    revenue: "৳105,000",
    profit: "৳46,800",
    roi: "80.4%",
    breakEven: "৳83.14 / kg",
  },
  Base: {
    totalCost: "৳55,500",
    yield: "0.80 t",
    revenue: "৳128,000",
    profit: "৳72,500",
    roi: "130.6%",
    breakEven: "৳69.38 / kg",
  },
  High: {
    totalCost: "৳57,000",
    yield: "0.90 t",
    revenue: "৳153,000",
    profit: "৳96,000",
    roi: "168.4%",
    breakEven: "৳63.33 / kg",
  },
} satisfies Record<string, FinanceScenarioFixture>;

export const traceEvents: TraceEventFixture[] = [
  {
    id: "trace-1",
    eventType: "run.started",
    title: "Recommendation run started",
    node: "workflow",
    elapsed: "0 ms",
    status: "success",
    summary: "Resumed the demo conversation with six required farm fields.",
    details: {
      run_id: "run_demo_01",
      conversation_id: "conversation_demo_01",
      status: "running",
    },
    delayMs: 350,
  },
  {
    id: "trace-2",
    eventType: "node.completed",
    title: "Farm context validated",
    node: "intake",
    elapsed: "48 ms",
    status: "success",
    summary: "Required values were normalized; no private message text is shown.",
    details: {
      inputs: [
        "location: Rangpur Sadar",
        "farm_size: 1.00 acre",
        "soil_type: loam",
        "target_season: Rabi 2026–27",
      ],
      missing_fields: "none in completed-run fixture",
    },
    delayMs: 850,
  },
  {
    id: "trace-3",
    eventType: "tool.completed",
    title: "Weather snapshot received",
    node: "weather",
    elapsed: "612 ms",
    status: "success",
    summary: "A sanitized fixture mirrors the values the weather tool must preserve.",
    details: {
      tool: "open_meteo_forecast",
      parameters: "lat: 25.74, lon: 89.28, days: 7",
      raw_values: ["temperature: 18.4–27.1 °C", "precipitation_sum: 4.8 mm"],
      attribution: "Weather data by Open-Meteo.com",
    },
    delayMs: 1350,
  },
  {
    id: "trace-4",
    eventType: "retrieval.completed",
    title: "Agricultural evidence retrieved",
    node: "rag_retrieval",
    elapsed: "284 ms",
    status: "success",
    summary: "Three mock citation records passed the fixture confidence threshold.",
    details: {
      query: "Rabi crops for loam soil with limited irrigation",
      documents: [
        "Mock BARI crop guide · fixture §3",
        "Mock DAE seasonal guide · fixture p. 12",
        "Mock FAO water guide · fixture table 2",
      ],
      warning: "Fixture metadata only; no live RAG retrieval occurred.",
    },
    delayMs: 1850,
  },
  {
    id: "trace-5",
    eventType: "calculation.completed",
    title: "Crop scores ranked",
    node: "crop_ranker",
    elapsed: "18 ms",
    status: "success",
    summary: "The trace exposes the deterministic score components expected from the API.",
    details: {
      formula: "season + soil + water + budget + weather",
      outputs: ["mustard: 92", "maize: 84", "potato: 78"],
      implementation: "UI fixture only; backend scorer not called.",
    },
    delayMs: 2350,
  },
  {
    id: "trace-6",
    eventType: "run.completed",
    title: "Safe result assembled",
    node: "explainability",
    elapsed: "1.42 s",
    status: "success",
    summary: "The mock run completed with sources, weather, and calculation summaries.",
    details: {
      provider: "fixture-provider",
      model: "fixture-model",
      final_status: demoRunStatus,
      privacy: "Prompts, credentials, database URLs, and chain-of-thought omitted.",
    },
    delayMs: 2850,
  },
];

export const readinessFixture: ReadinessResponse = {
  status: "ready",
  checks: {
    database: "ok",
    model_configuration: "ok",
    graph_checkpointer: "ok",
  },
};

export const errorFixture: StandardApiError = {
  error: {
    code: "FIXTURE_UNAVAILABLE",
    message: "The demo result could not be loaded.",
    retryable: true,
    details: {},
  },
  request_id: "request_demo_redacted",
};
