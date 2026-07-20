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

export interface Justification {
  action_id: string;
  alert_id: string;
  action_type: string;
  target: string;
  risk_score: number;
  risk_band: "Low" | "Medium" | "High" | "Critical";
  trigger: { detection_model: string; predicted_class: string; confidence: number };
  evidence: { top_features: TopFeature[]; attack_technique: string; iocs: string[] };
  policy: { rule_id: string | null; autonomy: string };
  narrative: string | null;
  faithfulness: { efm: number | null; flagged: boolean };
  rollback: { reversible: boolean; restore_action: string | null; ttl_seconds: number | null };
  human: { required: boolean; decided_by: string | null; decided_at: string | null };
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

async function tryRefresh(): Promise<boolean> {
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
  getNarrative: async (alertId: string, audience: "analyst" | "exec" = "analyst"): Promise<Narrative | null> => {
    try {
      return await authorizedJson<Narrative>(`/narratives/${alertId}${qs({ audience })}`);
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

  getE1Metrics: async (): Promise<E1Metrics> => authorizedJson<E1Metrics>("/experiments/metrics?exp=E1"),
  getE2Metrics: async (): Promise<E2Metrics> => authorizedJson<E2Metrics>("/experiments/metrics?exp=E2"),
  getE3Metrics: async (): Promise<E3Metrics> => authorizedJson<E3Metrics>("/experiments/metrics?exp=E3"),
  getE4Metrics: async (): Promise<E4Metrics> => authorizedJson<E4Metrics>("/experiments/metrics?exp=E4"),
  getE6Metrics: async (): Promise<E6Metrics> => authorizedJson<E6Metrics>("/experiments/metrics?exp=E6"),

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

    const connect = () => {
      const token = getAccessToken();
      if (!token) {
        onStatusChange?.("disconnected");
        return;
      }
      onStatusChange?.("connecting");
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
