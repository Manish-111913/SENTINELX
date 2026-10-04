/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

// ==========================================
// API client for the real SENTINELX FastAPI backend.
// No mock data, no localStorage fallback — every function is a real fetch()
// against the documented endpoints (BACKEND.md §4). If the backend is down
// or an endpoint returns nothing, callers see a real error or an empty
// array/null, never a fabricated substitute.
// ==========================================

let apiBaseUrl = "http://localhost:8000";

export function getBaseUrl(): string {
  return apiBaseUrl;
}

export function setBaseUrl(url: string): void {
  apiBaseUrl = url;
}

// ==========================================
// 1. Types (mirror the backend's Pydantic schemas exactly — see
// BACKEND/app/schemas/*.py — not a UI-convenience reshaping of them)
// ==========================================

export type UserRole = "viewer" | "analyst" | "admin" | "researcher";

export interface User {
  id: string;
  email: string;
  role: UserRole;
}

export interface TopFeature {
  feature: string;
  value: number;
  contribution: number;
}

export interface Attribution {
  method: "shap" | "lime";
  base_value: number;
  top_features: TopFeature[];
  predicted_class: string;
  model_version_id: string;
}

export interface PerturbResult {
  original: { predicted_class: string; confidence: number };
  perturbed: { predicted_class: string; confidence: number };
  changed: boolean;
  confidence_drop: number;
  features_perturbed: string[];
}

export type AlertStatus = "new" | "ack" | "closed";

export interface Alert {
  id: string;
  flow_id: string;
  ts: string;
  predicted_class: string;
  confidence: number;
  model_version_id: string;
  threshold: number;
  status: AlertStatus;
  severity: number; // raw 0..1 — see severityBand() for the Low/Med/High/Critical bucket
  duplicate_count: number;
  src_ip: string;
  dst_ip: string;
}

export interface Incident {
  id: string;
  ts_start: string;
  ts_end: string | null;
  technique: string;
  src_ip: string;
  risk_score: number;
  status: string;
}

export interface IncidentDetail extends Incident {
  alerts: Alert[];
}

// --- v2 W5 — Explainable RL prevention (V2_AI_CONTRACTS.md W5) ---
export interface RLReward {
  containment: number;
  collateral_disruption: number;
  false_block_cost: number;
  latency_penalty: number;
  total: number;
}

export interface PolicyComparison {
  alert_id: string;
  risk_score: number;
  risk_band: "Low" | "Medium" | "High" | "Critical";
  static_action_type: string;
  rl_action_type: string;
  rl_reason: RLReward;
  uncertainty: number;
  deferred_to_human: boolean;
  safe_mode_overrode_rl: boolean;
  checkpoint_version: string;
}

export interface Justification {
  action_id: string;
  alert_id: string;
  action_type: string;
  target: string;
  risk_score: number;
  risk_band: "Low" | "Medium" | "High" | "Critical";
  trigger: { detection_model: string; predicted_class: string; confidence: number };
  evidence: { top_features: TopFeature[]; attack_technique: string; iocs: string[] };
  policy: { rule_id: string | null; autonomy: string; source: "static" | "rl" };
  narrative: string | null;
  faithfulness: { efm: number | null; flagged: boolean };
  rollback: { reversible: boolean; restore_action: string | null; ttl_seconds: number | null };
  human: { required: boolean; decided_by: string | null; decided_at: string | null };
  // v2 W1/W3/W5 additive fields — absent (null) on every justification v1 ever built.
  attack_suspected?: boolean | null;
  recourse: Recourse | null;
  rl_reason: RLReward | null;
  uncertainty: number | null;
}

// --- v2 W3 — Counterfactual & contrastive recourse (V2_AI_CONTRACTS.md W3) ---
export interface CounterfactualEntry {
  feature: string;
  from: number;
  to_below: number | null;
  to_above: number | null;
}

export interface Recourse {
  counterfactual: CounterfactualEntry[];
  contrastive_absent: string[];
  validity: boolean;
  num_features_changed: number;
  within_feasible_range: boolean;
  note: string;
}

export type ActionStatus = "pending" | "suggested" | "applied" | "rejected" | "rolled_back";

export interface Action {
  id: string;
  alert_id: string;
  incident_id: string | null;
  policy_id: string | null;
  action_type: string;
  target: string;
  risk_score: number;
  status: ActionStatus;
  justification_json: Justification;
  created_at: string;
  applied_at: string | null;
}

export type ExplainerMode = "single" | "multiagent";

export interface Narrative {
  id: string;
  alert_id: string;
  action_id: string | null;
  audience: "analyst" | "exec";
  text: string;
  claimed_features_json: string[];
  efm_ana: number | null;
  efm_pc: number | null;
  efm: number | null;
  flagged: boolean;
  llm_provider: string;
  model_name: string;
  created_at: string;
  // v2 W1/W2 additive fields — absent (null) on every narrative the v1
  // pipeline ever created.
  attack_suspected: boolean | null;
  explainer_mode: ExplainerMode | null;
  agent_trace_json: AgentTrace | null;
}

// --- v2 W2 — Multi-agent investigation (V2_AI_CONTRACTS.md W2) ---
export interface EvidenceBundle {
  features: TopFeature[];
  technique: Record<string, unknown>;
  action: Record<string, unknown>;
  correlated_alerts: number;
}

export interface ReasoningStep {
  reasoning: string;
  claimed_features: string[];
  claimed_techniques: string[];
}

export interface CoordinatorStep {
  narrative: string;
  claimed_features: string[];
  claimed_techniques: string[];
  removed_unsupported: string[];
}

export interface AgentTrace {
  evidence_bundle: EvidenceBundle;
  reasoning: ReasoningStep;
  coordinator: CoordinatorStep;
}

export interface ThreatTechnique {
  technique_id: string;
  name: string;
  tactic: string;
  severity: number;
  description: string;
  mitigation: string;
}

export type Autonomy = "suggest" | "approval_required" | "autonomous";

export interface Policy {
  id: string;
  name: string;
  match_class: string;
  min_risk: number;
  action_type: string;
  autonomy: Autonomy;
  reversible: boolean;
  enabled: boolean;
}

export interface AuditLogEntry {
  id: string;
  ts: string;
  actor_id: string | null;
  event_type: string;
  entity_type: string;
  entity_id: string | null;
  detail_json: Record<string, unknown> | null;
}

export interface Paginated<T> {
  total: number;
  items: T[];
}

export interface E1ClassMetrics {
  accuracy: number;
  precision: number;
  recall: number;
  specificity: number;
  f1: number;
}
export interface E1ModelMetrics {
  per_class: Record<string, E1ClassMetrics>;
  confusion_matrix: number[][];
  classes: string[];
}
export interface E1Metrics {
  xgboost: E1ModelMetrics;
  mlp: E1ModelMetrics;
}
export interface E2Row {
  class: string;
  n: number;
  flip_rate: number;
  avg_confidence_drop: number;
}
export interface E2Metrics {
  k: number;
  mode: string;
  model: string;
  table: E2Row[];
}
export interface E3Metrics {
  count: number;
  avg_ana: number | null;
  avg_pc: number | null;
  avg_efm: number | null;
  flagged_rate: number | null;
  distribution: number[];
}
export interface E4Metrics {
  total_actions: number;
  valid_justification_count: number;
  valid_justification_rate: number;
  rollback_attempts: number;
  rollback_success_rate: number | null;
}
export interface E6Stage {
  count: number;
  avg_ms: number;
  p50_ms: number;
  p95_ms: number;
  max_ms: number;
}
export interface E6Metrics {
  stages: Record<string, E6Stage>;
}
export interface ReplaySummary {
  flows_processed: number;
  alerts_raised: number;
}

// --- v2 W1 — Adversarial XAI (V2_AI_CONTRACTS.md W1) ---
export type AttackType = "scaffolding" | "evasion";

export interface AttackConfig {
  attack_type: AttackType;
  target_alert_id: string;
  target_model_version_id?: string;
  params?: { defense_enabled?: boolean; k?: number };
}

export interface AttackResult {
  attack_type: AttackType;
  success: boolean;
  clean_attribution: Attribution;
  attacked_attribution: Attribution;
  clean_efm: number;
  attacked_efm: number;
  efm_drop: number;
  attack_suspected: boolean;
  clean_narrative: string;
  attacked_narrative: string;
}

export interface DefenseReport {
  ensemble_agreement: number;
  stability: number;
  efm: number;
  attack_suspected: boolean;
  decision: "trust" | "flag_for_review";
}

export interface E7Metrics {
  n: number;
  attack_success_rate: number;
  avg_efm_drop: number;
  efm_auc: number | null;
  avg_ensemble_agreement_clean: number;
  avg_ensemble_agreement_attacked: number;
}

// --- v2 W4 — EFM validation study (V2_AI_CONTRACTS.md W4) ---
export interface StudyStimulus {
  id: string;
  alert_id: string;
  attribution_json: Attribution | Record<string, unknown>;
  narrative: string;
  claimed_features_json: string[];
  efm: number;
  ana: number;
  pc: number;
  hallucination_rate: number;
  planted_low_faithfulness: boolean;
  created_at: string;
}

export interface ExportStimulus {
  stimulus_id: string;
  attribution: Record<string, unknown>;
  narrative: string;
}

export interface SensitivityAxis {
  values: number[];
  tau: number[];
}

export interface StudySensitivity {
  alpha: SensitivityAxis;
  lam: SensitivityAxis;
  k: SensitivityAxis;
}

export interface StudyAblationAuc {
  ana_only: number | null;
  pc_only: number | null;
  efm: number | null;
}

export interface StudyCorrelationPoint {
  stimulus_id: string;
  efm: number;
  mean_faithfulness_rating: number;
  n_responses: number;
  planted_low_faithfulness: boolean;
}

export interface StudyResult {
  n_stimuli: number;
  n_responses: number;
  spearman_rho: number | null;
  p_value: number | null;
  fleiss_kappa: number | null;
  sensitivity: StudySensitivity;
  ablation_auc: StudyAblationAuc;
  points: StudyCorrelationPoint[];
}

// --- v2 W6 — Cross-dataset generalization (V2_AI_CONTRACTS.md W6) ---
export type DatasetKey = "cicids" | "unsw" | "cic_iot" | "adfa";

export interface DatasetStatus {
  dataset: DatasetKey;
  label: string;
  available: boolean;
  expected_path: string;
}

export interface BaselineMetrics {
  accuracy: number;
  precision: number;
  recall: number;
  specificity: number;
  f1: number;
}

export interface BaselineComparison {
  dataset: DatasetKey;
  available: boolean;
  sentinelx: BaselineMetrics | null;
  gaspar_2024: BaselineMetrics | null;
  sentinelx_adds: string[];
  note: string;
}

export interface WSEvent {
  type: "new_alert" | "new_pending_action" | "action_applied" | "action_rolled_back" | "narrative_ready";
  payload: Record<string, unknown>;
}

// The real, frozen 7-class detection scope (AI_MODELS.md §1.1) — not fetched
// from an endpoint (none enumerates it), but a real fixed constant, not a
// fabricated example list.
export const DETECTION_CLASSES = [
  "BENIGN",
  "DoS-Hulk",
  "DoS-GoldenEye",
  "DoS-slowloris",
  "FTP-Patator",
  "SSH-Patator",
  "PortScan",
] as const;
export const ATTACK_CLASSES = DETECTION_CLASSES.filter((c) => c !== "BENIGN");

// IPS.md §4's supported action types.
export const ACTION_TYPES = [
  "BLOCK_IP",
  "RATE_LIMIT",
  "ISOLATE_HOST",
  "LOCK_ACCOUNT",
  "TERMINATE_SESSION",
  "QUARANTINE",
  "SUGGEST_ONLY",
] as const;

/** IPS.md §3 / GT-4 risk bands: Low<0.3, 0.3<=Med<0.7, 0.7<=High<0.85, Critical>=0.85.
 * Reused here to bucket the raw 0..1 alert `severity` float into a display
 * band — no other bucketing scheme is defined anywhere in the docs. */
export function severityBand(value: number): "Low" | "Medium" | "High" | "Critical" {
  if (value < 0.3) return "Low";
  if (value < 0.7) return "Medium";
  if (value < 0.85) return "High";
  return "Critical";
}

// ==========================================
// 2. Auth / token storage
// ==========================================

const TOKEN_KEY = "sentinelx_access_token";
const REFRESH_KEY = "sentinelx_refresh_token";
const USER_KEY = "sentinelx_user";

function getAccessToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}
function getRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_KEY);
}
function storeTokens(accessToken: string, refreshToken: string): void {
  localStorage.setItem(TOKEN_KEY, accessToken);
  localStorage.setItem(REFRESH_KEY, refreshToken);
}
function clearTokens(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(REFRESH_KEY);
  localStorage.removeItem(USER_KEY);
}
function storeUser(user: User): void {
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

/** Thrown by authorizedFetch when both the access token and a refresh
 * attempt fail — callers should treat this as "session expired, log out." */
export class AuthExpiredError extends ApiError {
  constructor() {
    super("Session expired. Please log in again.", 401);
  }
}

async function parseErrorDetail(response: Response): Promise<string> {
  try {
    const body = await response.json();
    if (typeof body?.detail === "string") return body.detail;
    return JSON.stringify(body?.detail ?? body);
  } catch {
    return response.statusText || `HTTP ${response.status}`;
  }
}

async function rawFetch(path: string, init: RequestInit = {}): Promise<Response> {
  return fetch(`${apiBaseUrl}${path}`, init);
}

// Single-flight: a page fires several requests at once, and without this each
// one that hit an expired token would start its own /auth/refresh.
let refreshInFlight: Promise<boolean> | null = null;

function tryRefresh(): Promise<boolean> {
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = (async () => {
    const refreshToken = getRefreshToken();
    if (!refreshToken) return false;
    const response = await rawFetch("/auth/refresh", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
    if (!response.ok) return false;
    const data = await response.json();
    storeTokens(data.access_token, data.refresh_token);
    return true;
  })().finally(() => {
    refreshInFlight = null;
  });
  return refreshInFlight;
}

/** True if the JWT's `exp` is within `skewSeconds` of now (or unreadable). */
function tokenExpiresSoon(token: string, skewSeconds = 30): boolean {
  try {
    const payload = JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
    return typeof payload.exp !== "number" || payload.exp * 1000 - Date.now() < skewSeconds * 1000;
  } catch {
    return true;
  }
}

/** Refreshes proactively before the access token expires, so requests (and
 * the WS handshake, which can't retry on 401) don't go out with a dead token. */
async function ensureFreshToken(): Promise<void> {
  const token = getAccessToken();
  if (token && tokenExpiresSoon(token)) await tryRefresh();
}

/** Every authenticated call goes through this: attaches the Bearer token,
 * retries once after a silent token refresh on 401, and throws a typed
 * ApiError (never returns fabricated data) on any other failure. */
async function authorizedFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const doFetch = () =>
    rawFetch(path, {
      ...init,
      headers: {
        ...(init.body ? { "Content-Type": "application/json" } : {}),
        ...init.headers,
        Authorization: `Bearer ${getAccessToken()}`,
      },
    });

  await ensureFreshToken();
  let response = await doFetch();
  if (response.status === 401) {
    const refreshed = await tryRefresh();
    if (!refreshed) {
      clearTokens();
      throw new AuthExpiredError();
    }
    response = await doFetch();
    if (response.status === 401) {
      clearTokens();
      throw new AuthExpiredError();
    }
  }
  if (!response.ok) {
    throw new ApiError(await parseErrorDetail(response), response.status);
  }
  return response;
}

async function authorizedJson<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await authorizedFetch(path, init);
  if (response.status === 204) return undefined as T;
  return response.json();
}

function qs(params: Record<string, string | number | boolean | undefined | null>): string {
  const usp = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") usp.set(key, String(value));
  }
  const s = usp.toString();
  return s ? `?${s}` : "";
}

// ==========================================
// 3. API client
// ==========================================

export const api = {
  // --- AUTH ---
  login: async (email: string, password: string): Promise<User> => {
    const response = await rawFetch("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, password }),
    });
    if (!response.ok) {
      throw new ApiError(await parseErrorDetail(response), response.status);
    }
    const tokens = await response.json();
    storeTokens(tokens.access_token, tokens.refresh_token);
    const user = await authorizedJson<User>("/auth/me");
    storeUser(user);
    return user;
  },

  getCurrentUser: (): User | null => {
    const raw = localStorage.getItem(USER_KEY);
    if (!raw || !getAccessToken()) return null;
    try {
      return JSON.parse(raw) as User;
    } catch {
      return null;
    }
  },

  logout: (): void => {
    clearTokens();
  },

  // --- HEALTH / VERSION (unauthenticated) ---
  getHealth: async (): Promise<{ status: string }> => {
    const response = await rawFetch("/health");
    if (!response.ok) throw new ApiError(await parseErrorDetail(response), response.status);
    return response.json();
  },

  getVersion: async (): Promise<{
    app_version: string;
    llm_provider: string;
    llm_model: string | null;
    enforcer: string;
    database: string;
  }> => {
    const response = await rawFetch("/version");
    if (!response.ok) throw new ApiError(await parseErrorDetail(response), response.status);
    return response.json();
  },

  // --- ALERTS ---
  getAlerts: async (params?: {
    from?: string;
    to?: string;
    class?: string;
    status?: string;
    severityMin?: number;
    limit?: number;
    offset?: number;
  }): Promise<Paginated<Alert>> => {
    const query = qs({
      from: params?.from,
      to: params?.to,
      class: params?.class,
      status: params?.status,
      severity_min: params?.severityMin,
      limit: params?.limit,
      offset: params?.offset,
    });
    return authorizedJson<Paginated<Alert>>(`/alerts${query}`);
  },

  getAlert: async (id: string): Promise<Alert> => authorizedJson<Alert>(`/alerts/${id}`),

  ackAlert: async (id: string): Promise<Alert> =>
    authorizedJson<Alert>(`/alerts/${id}/ack`, { method: "POST" }),

  getExplanation: async (alertId: string, method: "shap" | "lime" = "shap"): Promise<Attribution> =>
    authorizedJson<Attribution>(`/alerts/${alertId}/explanation${qs({ method })}`),

  postPerturb: async (
    alertId: string,
    features: string[] = [],
    mode: "remove" | "replace" = "remove"
  ): Promise<PerturbResult> =>
    authorizedJson<PerturbResult>(`/alerts/${alertId}/perturb`, {
      method: "POST",
      body: JSON.stringify({ features: features.length ? features : undefined, mode }),
    }),

  // --- INCIDENTS ---
  getIncidents: async (): Promise<Incident[]> => authorizedJson<Incident[]>("/incidents"),

  getIncident: async (id: string): Promise<IncidentDetail> =>
    authorizedJson<IncidentDetail>(`/incidents/${id}`),

  // --- THREAT INTEL ---
  getThreatTechniques: async (): Promise<ThreatTechnique[]> =>
    authorizedJson<ThreatTechnique[]>("/threat-techniques"),

  // --- ACTIONS & APPROVALS ---
  getActions: async (params?: {
    status?: ActionStatus;
    alertId?: string;
    incidentId?: string;
    limit?: number;
    offset?: number;
  }): Promise<Paginated<Action>> => {
    const query = qs({
      status: params?.status,
      alert_id: params?.alertId,
      incident_id: params?.incidentId,
      limit: params?.limit,
      offset: params?.offset,
    });
    return authorizedJson<Paginated<Action>>(`/actions${query}`);
  },

  getAction: async (id: string): Promise<Action> => authorizedJson<Action>(`/actions/${id}`),

  approveAction: async (id: string): Promise<Action> =>
    authorizedJson<Action>(`/actions/${id}/approve`, { method: "POST" }),

  rejectAction: async (id: string, reason: string): Promise<Action> =>
    authorizedJson<Action>(`/actions/${id}/reject`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),

  rollbackAction: async (id: string): Promise<Action> =>
    authorizedJson<Action>(`/actions/${id}/rollback`, { method: "POST" }),

  createManualAction: async (alertId: string, actionType: string): Promise<Action> =>
    authorizedJson<Action>("/actions/manual", {
      method: "POST",
      body: JSON.stringify({ alert_id: alertId, action_type: actionType }),
    }),

  // --- NARRATIVES ---
  /** Returns null (not a fabricated placeholder) if no narrative for this
   * audience has been generated yet — narration_worker only ever generates
   * "analyst" narratives in the current pipeline (BACKEND.md §5), so
   * audience="exec" will commonly 404 until that's requested some other way. */
  getNarrative: async (
    alertId: string,
    audience: "analyst" | "exec" = "analyst",
    mode: ExplainerMode = "single"
  ): Promise<Narrative | null> => {
    try {
      // missing_ok: "not generated yet" comes back as 200 null instead of a
      // 404 that the browser would log as a failed request.
      return await authorizedJson<Narrative | null>(
        `/narratives/${alertId}${qs({ audience, mode, missing_ok: true })}`
      );
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) return null;
      throw err;
    }
  },

  // --- v2 W2 — MULTI-AGENT INVESTIGATION (researcher generates; anyone who
  // can view the alert can view an already-generated trace) ---
  /** Runs the real 3-agent pipeline now (Evidence -> Reasoning -> Coordinator)
   * and persists a new, separate "multiagent" narrative for this alert. Real
   * LLM calls x3 — can take a while; callers should show a busy state. */
  generateMultiagentNarrative: async (alertId: string, audience: "analyst" | "exec" = "analyst"): Promise<Narrative> =>
    authorizedJson<Narrative>(`/v2/narratives/${alertId}/multiagent`, {
      method: "POST",
      body: JSON.stringify({ audience }),
    }),

  getNarrativeTrace: async (alertId: string): Promise<AgentTrace | null> => {
    try {
      return await authorizedJson<AgentTrace>(`/v2/narratives/${alertId}/trace`);
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) return null;
      throw err;
    }
  },

  submitNarrativeFeedback: async (
    narrativeId: string,
    feedback: "faithful" | "unfaithful"
  ): Promise<void> => {
    await authorizedFetch(`/narratives/${narrativeId}/feedback`, {
      method: "POST",
      body: JSON.stringify({ feedback }),
    });
  },

  getNarratives: async (params?: { flaggedOnly?: boolean; limit?: number; offset?: number }): Promise<Paginated<Narrative>> => {
    const query = qs({ flagged_only: params?.flaggedOnly, limit: params?.limit, offset: params?.offset });
    return authorizedJson<Paginated<Narrative>>(`/narratives${query}`);
  },

  // --- POLICIES ---
  getPolicies: async (): Promise<Policy[]> => authorizedJson<Policy[]>("/policies"),

  createPolicy: async (policy: Omit<Policy, "id">): Promise<Policy> =>
    authorizedJson<Policy>("/policies", { method: "POST", body: JSON.stringify(policy) }),

  updatePolicy: async (id: string, policy: Omit<Policy, "id">): Promise<Policy> =>
    authorizedJson<Policy>(`/policies/${id}`, { method: "PUT", body: JSON.stringify(policy) }),

  // --- ADMIN ---
  getSafeMode: async (): Promise<boolean> => {
    const data = await authorizedJson<{ enabled: boolean }>("/admin/safe-mode");
    return data.enabled;
  },

  setSafeMode: async (enabled: boolean): Promise<boolean> => {
    const data = await authorizedJson<{ enabled: boolean }>("/admin/safe-mode", {
      method: "POST",
      body: JSON.stringify({ enabled }),
    });
    return data.enabled;
  },

  getThresholds: async (): Promise<Record<string, number>> => {
    const data = await authorizedJson<{ thresholds: Record<string, number> }>("/admin/thresholds");
    return data.thresholds;
  },

  setThresholds: async (thresholds: Record<string, number>): Promise<Record<string, number>> => {
    const data = await authorizedJson<{ thresholds: Record<string, number> }>("/admin/thresholds", {
      method: "POST",
      body: JSON.stringify({ thresholds }),
    });
    return data.thresholds;
  },

  // --- EXPERIMENTS (researcher) ---
  /** The real backend runs a replay synchronously (no job queue / progress
   * polling endpoint exists) — this call blocks until every flow in
   * csvPath has been processed, which can take minutes against a real
   * dataset with live Ollama narration. Callers should show a busy state
   * for the duration of the await, not a fake progress bar. */
  startReplay: async (csvPath: string, model = "xgboost"): Promise<ReplaySummary> =>
    authorizedJson<ReplaySummary>("/experiments/replay", {
      method: "POST",
      body: JSON.stringify({ csv_path: csvPath, model }),
    }),

  getE1Metrics: async (dataset: DatasetKey = "cicids"): Promise<E1Metrics> =>
    authorizedJson<E1Metrics>(`/experiments/metrics${qs({ exp: "E1", dataset })}`),
  getE2Metrics: async (dataset: DatasetKey = "cicids"): Promise<E2Metrics> =>
    authorizedJson<E2Metrics>(`/experiments/metrics${qs({ exp: "E2", dataset })}`),
  getE3Metrics: async (dataset: DatasetKey = "cicids"): Promise<E3Metrics> =>
    authorizedJson<E3Metrics>(`/experiments/metrics${qs({ exp: "E3", dataset })}`),
  getE4Metrics: async (dataset: DatasetKey = "cicids"): Promise<E4Metrics> =>
    authorizedJson<E4Metrics>(`/experiments/metrics${qs({ exp: "E4", dataset })}`),
  getE6Metrics: async (): Promise<E6Metrics> => authorizedJson<E6Metrics>("/experiments/metrics?exp=E6"),

  // --- v2 W6 — CROSS-DATASET GENERALIZATION ---
  getDatasetStatus: async (): Promise<DatasetStatus[]> => authorizedJson<DatasetStatus[]>("/v2/datasets/status"),

  getBaselineComparison: async (): Promise<BaselineComparison> =>
    authorizedJson<BaselineComparison>("/v2/datasets/baseline-comparison"),

  /** Triggers a browser download of the real CSV export. A plain <a href>
   * link can't attach the Bearer token, so this fetches as a blob instead. */
  downloadMetricsCsv: async (exp: "E1" | "E2" | "E3" | "E4"): Promise<void> => {
    const response = await authorizedFetch(`/experiments/metrics?exp=${exp}&format=csv`);
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${exp}_metrics.csv`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  },

  // --- v2 W1 — ADVERSARIAL LAB (researcher) ---
  /** Real attack run against a real alert's real flow — no client-side
   * simulation. Can take several seconds (real SHAP/LIME recompute + two
   * real narrate+EFM passes); callers should show a busy state. */
  runAdversarial: async (config: AttackConfig): Promise<AttackResult> =>
    authorizedJson<AttackResult>("/v2/adversarial/run", {
      method: "POST",
      body: JSON.stringify(config),
    }),

  getDefenseReport: async (alertId: string): Promise<DefenseReport> =>
    authorizedJson<DefenseReport>(`/v2/defense/report${qs({ alert_id: alertId })}`),

  getE7Metrics: async (sampleSize = 5): Promise<E7Metrics> =>
    authorizedJson<E7Metrics>(`/v2/adversarial/metrics${qs({ sample_size: sampleSize })}`),

  // --- v2 W3 — RECOURSE ("what would change this") ---
  /** Real counterfactual/contrastive search — cheap (pure ML, no LLM), open
   * to any authenticated role. Also persists into the alert's latest
   * action's justification_json.recourse server-side. */
  getRecourse: async (alertId: string): Promise<Recourse> =>
    authorizedJson<Recourse>(`/v2/recourse/${alertId}`),

  // --- v2 W4 — FAITHFULNESS STUDY (researcher builds/analyzes; any
  // authenticated user may submit a rating) ---
  buildStimuli: async (n = 6, plantedFraction = 0.5): Promise<StudyStimulus[]> =>
    authorizedJson<StudyStimulus[]>("/v2/study/build", {
      method: "POST",
      body: JSON.stringify({ n, planted_fraction: plantedFraction }),
    }),

  exportStudy: async (): Promise<ExportStimulus[]> => authorizedJson<ExportStimulus[]>("/v2/study/export"),

  submitStudyResponse: async (
    stimulusId: string,
    participantHash: string,
    faithfulnessRating: number,
    trustRating: number
  ): Promise<void> => {
    await authorizedFetch("/v2/study/responses", {
      method: "POST",
      body: JSON.stringify({
        stimulus_id: stimulusId,
        participant_hash: participantHash,
        faithfulness_rating: faithfulnessRating,
        trust_rating: trustRating,
      }),
    });
  },

  getStudyResults: async (): Promise<StudyResult> => authorizedJson<StudyResult>("/v2/study/results"),

  /** Triggers a browser download of the blind survey pack (no efm/planted
   * ground truth) as JSON — the file a real external study would hand to
   * participants. */
  downloadStudyExport: async (): Promise<void> => {
    const stimuli = await api.exportStudy();
    const blob = new Blob([JSON.stringify(stimuli, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "sentinelx_faithfulness_survey_pack.json";
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  },

  // --- v2 W5 — EXPLAINABLE RL PREVENTION ---
  /** Compare the RL policy's choice against v1's static policy for the same
   * alert — real inference, cheap (no LLM). Also persists rl_reason/
   * uncertainty into the alert's action justification server-side. */
  getPolicyComparison: async (alertId: string): Promise<PolicyComparison> =>
    authorizedJson<PolicyComparison>(`/v2/rl/compare/${alertId}`),

  /** Trains a fresh DQN checkpoint (researcher). Real training, small-scale —
   * seconds, not minutes, but still a blocking call. */
  trainRLPolicy: async (seeds?: number[], totalTimesteps?: number): Promise<void> => {
    await authorizedFetch("/v2/rl/train", {
      method: "POST",
      body: JSON.stringify({ seeds, total_timesteps: totalTimesteps }),
    });
  },

  // --- AUDIT ---
  getAuditLogs: async (filters?: {
    eventType?: string;
    entityType?: string;
    entityId?: string;
    actorId?: string;
    from?: string;
    to?: string;
    limit?: number;
    offset?: number;
  }): Promise<Paginated<AuditLogEntry>> => {
    const query = qs({
      event_type: filters?.eventType,
      entity_type: filters?.entityType,
      entity_id: filters?.entityId,
      actor_id: filters?.actorId,
      from: filters?.from,
      to: filters?.to,
      limit: filters?.limit,
      offset: filters?.offset,
    });
    return authorizedJson<Paginated<AuditLogEntry>>(`/audit${query}`);
  },

  // --- STREAM ---
  /** Real WS /stream subscription (BACKEND.md §4 / AI_CONTRACTS.md §9). No
   * synthetic fallback stream — if the socket can't connect, onStatusChange
   * reports "disconnected" and stays that way (with retry) rather than
   * inventing events. Returns an unsubscribe function. */
  subscribeStream: (
    onEvent: (event: WSEvent) => void,
    onStatusChange?: (status: "connecting" | "connected" | "disconnected") => void
  ): (() => void) => {
    let socket: WebSocket | null = null;
    let closedByCaller = false;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;
    let retryDelayMs = 1000;

    const connect = async () => {
      onStatusChange?.("connecting");
      // The server rejects an expired token by closing before accept, which
      // browsers report as a 403 handshake failure — refresh first.
      await ensureFreshToken().catch(() => {});
      if (closedByCaller) return;
      const token = getAccessToken();
      if (!token) {
        onStatusChange?.("disconnected");
        return;
      }
      const wsUrl = apiBaseUrl.replace(/^http/, "ws");
      socket = new WebSocket(`${wsUrl}/stream?token=${encodeURIComponent(token)}`);

      socket.onopen = () => {
        retryDelayMs = 1000;
        onStatusChange?.("connected");
      };
      socket.onmessage = (event) => {
        try {
          onEvent(JSON.parse(event.data));
        } catch (err) {
          console.error("Failed to parse WS message", err);
        }
      };
      socket.onerror = () => {
        // onclose fires right after; reconnect is handled there.
      };
      socket.onclose = () => {
        onStatusChange?.("disconnected");
        if (closedByCaller) return;
        retryTimer = setTimeout(connect, retryDelayMs);
        retryDelayMs = Math.min(retryDelayMs * 2, 15000);
      };
    };

    connect();

    return () => {
      closedByCaller = true;
      if (retryTimer) clearTimeout(retryTimer);
      socket?.close();
    };
  },
};
