/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

// API Base URL config
let apiBaseUrl = "http://localhost:8000";

export function getBaseUrl(): string {
  return apiBaseUrl;
}

export function setBaseUrl(url: string): void {
  apiBaseUrl = url;
}

// ==========================================
// 1. Data Models & Type Definitions
// ==========================================

export type UserRole = "viewer" | "analyst" | "admin" | "researcher";

export interface User {
  id: string;
  email: string;
  name: string;
  role: UserRole;
}

export type Severity = "low" | "medium" | "high" | "critical";
export type AlertStatus = "open" | "reviewed" | "resolved";

export interface ShapValue {
  feature: string;
  value: string;
  contribution: number; // positive or negative SHAP value
}

export interface AttackTechnique {
  id: string;
  name: string;
  tactic: string;
  mitigation: string;
}

export interface Alert {
  id: string;
  timestamp: string;
  srcIp: string;
  dstIp: string;
  class: string;
  confidence: number;
  severity: Severity;
  status: AlertStatus;
  techniqueId: string;
  techniqueName: string;
  explanationId: string;
  narrative: string;
  efm: number; // Explanation Fidelity Measure (0-1)
  shapFeatures: ShapValue[];
}

export interface Incident {
  id: string;
  title: string;
  status: "open" | "contained" | "resolved";
  severity: Severity;
  alertsCount: number;
  alerts: Alert[];
  description: string;
  techniqueId: string;
  techniqueName: string;
  timestamp: string;
  riskScore: number;
}

export type ActionStatus = "pending" | "approved" | "rejected" | "applied" | "rolled_back";

export interface Action {
  id: string;
  type: string;       // e.g. "IP Block", "Process Termination", "Credential Revocation"
  target: string;     // e.g. "198.51.100.42", "proc_lsass_dump.exe", "user:jsmith@corp.com"
  riskScore: number;  // 0-100
  riskBand: "low" | "medium" | "high" | "critical";
  status: ActionStatus;
  evidence: ShapValue[]; // top SHAP features justifying this action
  technique: AttackTechnique;
  narrative: string;
  efm: number;        // Explanation fidelity for this action decision
  rollbackInfo: string; // "Reversible for 1h", "Permanent", "Fully automated rollback supported"
  policy: string;     // policy rule that triggered this (e.g. "POL-BLOCK-HIGH-RISK")
  autonomy: "manual" | "semi-autonomous" | "autonomous";
  rejectReason?: string;
  timestamp: string;
}

export interface NarrativeDetail {
  id: string;
  alertId: string;
  text: string;
  efm: number;
  ana: number; // Attribution Name Agreement index
  pc: number;  // Perturbation Consistency metric
  flagged: boolean;
  shapTopK: string[]; // actual top SHAP features
  narrativeClaims: string[]; // features claimed in natural language narrative
  feedback?: "faithful" | "unfaithful" | null;
}

export interface Policy {
  id: string;
  class: string;
  minRisk: number;
  action: string;
  autonomy: "manual" | "semi-autonomous" | "autonomous";
  reversible: boolean;
  enabled: boolean;
}

export interface AuditLog {
  id: string;
  timestamp: string;
  actor: string;
  event: string;
  entity: string;
  entityType: string;
  entityId: string;
  detail: string;
  detailJson?: any;
}

export interface DriftMetrics {
  classDistribution: { label: string; percentage: number }[];
  confidenceHistogram: { bin: string; count: number }[];
  psiDriftFlag: boolean;
  psiValue: number;
}

export interface ReplayStatus {
  running: boolean;
  progress: number;
  total: number;
  attackFile: string;
  rate: number;
}

export interface ConfusionMatrix {
  labels: string[];
  matrix: number[][]; // [Actual][Predicted]
}

export interface ExperimentMetrics {
  e1: {
    precision: number;
    recall: number;
    f1: number;
    confusionMatrix: ConfusionMatrix;
  };
  e2: {
    totalPerturbed: number;
    flippedCount: number;
    perturbationConsistency: number; // PC metric
  };
  e3: {
    avgEfm: number;
    flaggedLowConfidenceCount: number;
    efmDistribution: { bucket: string; count: number }[];
  };
  e4: {
    validActionsTriggered: number;
    invalidActionsAvoided: number;
    rollbackSuccessRate: number;
  };
}

// ==========================================
// 2. Local Database & Seed Data
// ==========================================

const SEED_USERS: User[] = [
  { id: "u-1", email: "viewer@sentinelx.ai", name: "Alex Viewer", role: "viewer" },
  { id: "u-2", email: "analyst@sentinelx.ai", name: "Sarah Connor", role: "analyst" },
  { id: "u-3", email: "admin@sentinelx.ai", name: "David Admin", role: "admin" },
  { id: "u-4", email: "researcher@sentinelx.ai", name: "Elena Research", role: "researcher" },
];

const SEED_TECHNIQUES: Record<string, AttackTechnique> = {
  "T1498.001": {
    id: "T1498.001",
    name: "Network Denial of Service: Direct Reflection DDoS",
    tactic: "Impact",
    mitigation: "Implement rate-limiting, upstream DDoS filtering, and block specific attack source IPs."
  },
  "T1190": {
    id: "T1190",
    name: "Exploit Public-Facing Application",
    tactic: "Initial Access",
    mitigation: "Apply patches immediately, use a WAF to filter SQLi/XSS syntax, and isolate public servers."
  },
  "T1048": {
    id: "T1048",
    name: "Exfiltration Over Alternative Protocol",
    tactic: "Exfiltration",
    mitigation: "Deploy protocol anomaly detection, restrict DNS queries to internal resolvers, inspect outbound TLS."
  },
  "T1566": {
    id: "T1566",
    name: "Phishing: Malicious Link / Attachment",
    tactic: "Initial Access",
    mitigation: "Deploy secure email gateway, restrict untrusted macro execution, train users on credential harvesting."
  }
};

const SEED_SHAP_DDOS: ShapValue[] = [
  { feature: "packet_rate_pps", value: "850,000", contribution: 0.42 },
  { feature: "syn_flag_ratio", value: "0.98", contribution: 0.31 },
  { feature: "entropy_src_port", value: "0.08", contribution: 0.18 },
  { feature: "duration_ms", value: "142", contribution: -0.05 },
];

const SEED_SHAP_SQLI: ShapValue[] = [
  { feature: "payload_sql_keywords", value: "SELECT *; UNION; --", contribution: 0.55 },
  { feature: "uri_length", value: "248 chars", contribution: 0.22 },
  { feature: "response_bytes", value: "1,240,000", contribution: 0.15 },
  { feature: "user_agent_entropy", value: "0.89", contribution: -0.03 },
];

const SEED_SHAP_EXFIL: ShapValue[] = [
  { feature: "outbound_bytes_mb", value: "4,200 MB", contribution: 0.51 },
  { feature: "dns_query_length", value: "128 chars", contribution: 0.28 },
  { feature: "connection_count", value: "18,400", contribution: 0.12 },
  { feature: "dest_geo_reputation", value: "High Risk", contribution: 0.08 },
];

const SEED_ALERTS: Alert[] = [
  {
    id: "alt-001",
    timestamp: "2026-07-16T00:45:00Z",
    srcIp: "198.51.100.42",
    dstIp: "10.0.4.15",
    class: "Direct Reflection DDoS",
    confidence: 0.98,
    severity: "critical",
    status: "open",
    techniqueId: "T1498.001",
    techniqueName: "Direct Reflection DDoS",
    explanationId: "exp-001",
    efm: 0.94,
    narrative: "Anomalous surge in inbound UDP packets to destination port 80, characterized by a near-zero source port entropy and a high overall volume (850k PPS), suggesting a direct reflection denial of service attack.",
    shapFeatures: SEED_SHAP_DDOS
  },
  {
    id: "alt-002",
    timestamp: "2026-07-16T00:30:00Z",
    srcIp: "203.0.113.88",
    dstIp: "10.0.2.100",
    class: "SQL Injection Exploit",
    confidence: 0.91,
    severity: "high",
    status: "open",
    techniqueId: "T1190",
    techniqueName: "Exploit Public-Facing Application",
    explanationId: "exp-002",
    efm: 0.88,
    narrative: "Inbound HTTP POST request containing database-specific SQL control syntax (`UNION SELECT`) matching standard exploit signatures. The request length and response payload size strongly validate the SQLi classification.",
    shapFeatures: SEED_SHAP_SQLI
  },
  {
    id: "alt-003",
    timestamp: "2026-07-16T00:15:00Z",
    srcIp: "10.0.1.24",
    dstIp: "185.220.101.5",
    class: "Data Exfiltration over DNS",
    confidence: 0.85,
    severity: "high",
    status: "reviewed",
    techniqueId: "T1048",
    techniqueName: "Exfiltration Over Alternative Protocol",
    explanationId: "exp-003",
    efm: 0.72, // low confidence explanation!
    narrative: "Internal host has sent over 4.2 GB of outbound structured queries via DNS protocol. Though labeled as exfiltration, model explanation fidelity is below threshold due to low feature-claim matching, requiring urgent review.",
    shapFeatures: SEED_SHAP_EXFIL
  },
  {
    id: "alt-004",
    timestamp: "2026-07-15T22:10:00Z",
    srcIp: "192.168.12.8",
    dstIp: "10.0.1.5",
    class: "Lateral Movement Attempt",
    confidence: 0.76,
    severity: "medium",
    status: "resolved",
    techniqueId: "T1048",
    techniqueName: "Exfiltration Over Alternative Protocol",
    explanationId: "exp-004",
    efm: 0.95,
    narrative: "Internal host attempted multiple automated SMB connections to domain controllers with high credentials mismatch ratios.",
    shapFeatures: [
      { feature: "smb_session_failures", value: "24", contribution: 0.45 },
      { feature: "admin_share_access", value: "True", contribution: 0.35 },
      { feature: "duration_sec", value: "3", contribution: -0.10 }
    ]
  }
];

const SEED_INCIDENTS: Incident[] = [
  {
    id: "inc-101",
    title: "High-Volume Infrastructure DDoS Target",
    status: "open",
    severity: "critical",
    alertsCount: 1,
    alerts: [SEED_ALERTS[0]],
    description: "Multi-vector volumetric attack originating from reflection servers targeting the external web infrastructure. Impairs service availability.",
    techniqueId: "T1498.001",
    techniqueName: "Network Denial of Service: Direct Reflection DDoS",
    timestamp: "2026-07-16T00:45:00Z",
    riskScore: 98
  },
  {
    id: "inc-102",
    title: "SQLi Probing and Data Extraction Incident",
    status: "open",
    severity: "high",
    alertsCount: 1,
    alerts: [SEED_ALERTS[1]],
    description: "Repeated SQL Injection attempts targeting the main public e-commerce API gateway. Evidence suggests partial exfiltration through web response fields.",
    techniqueId: "T1190",
    techniqueName: "Exploit Public-Facing Application",
    timestamp: "2026-07-16T00:30:00Z",
    riskScore: 88
  }
];

const SEED_ACTIONS: Action[] = [
  {
    id: "act-201",
    type: "IP Block",
    target: "198.51.100.42",
    riskScore: 95,
    riskBand: "critical",
    status: "pending",
    evidence: SEED_SHAP_DDOS,
    technique: SEED_TECHNIQUES["T1498.001"],
    narrative: "Automatically proposed block on IP address 198.51.100.42 because of Direct Reflection DDoS activity. High-volume syn-flag-ratio and high PPS feature values are highly consistent with an attack profile, and EFM is 0.94.",
    efm: 0.94,
    rollbackInfo: "Reversible for 1h via SENTINELX policy.",
    policy: "POL-BLOCK-CRITICAL-DDoS",
    autonomy: "semi-autonomous",
    timestamp: "2026-07-16T00:46:00Z"
  },
  {
    id: "act-202",
    type: "WAF Filter Insertion",
    target: "SQLi Pattern [SELECT.*UNION]",
    riskScore: 88,
    riskBand: "high",
    status: "pending",
    evidence: SEED_SHAP_SQLI,
    technique: SEED_TECHNIQUES["T1190"],
    narrative: "Deploy targeted WAF filter to block incoming query signatures matching the UNION SELECT exploit vector detected on host 10.0.2.100.",
    efm: 0.88,
    rollbackInfo: "Fully automated rollback supported.",
    policy: "POL-WAF-BLOCK-SQLI",
    autonomy: "manual",
    timestamp: "2026-07-16T00:31:00Z"
  },
  {
    id: "act-203",
    type: "Isolate Endpoint",
    target: "10.0.1.24",
    riskScore: 78,
    riskBand: "high",
    status: "pending",
    evidence: SEED_SHAP_EXFIL,
    technique: SEED_TECHNIQUES["T1048"],
    narrative: "Proposes isolating the host 10.0.1.24 from the corporate segment because of a high outbound DNS exfiltration volume. EFM is below threshold (0.72) — analyst validation is required before approving.",
    efm: 0.72,
    rollbackInfo: "Instant network un-isolation available.",
    policy: "POL-ISOLATE-DNS-EXFIL",
    autonomy: "manual",
    timestamp: "2026-07-16T00:16:00Z"
  },
  {
    id: "act-204",
    type: "Credential Revocation",
    target: "user:jsmith@corp.com",
    riskScore: 65,
    riskBand: "medium",
    status: "applied",
    evidence: [
      { feature: "smb_session_failures", value: "24", contribution: 0.45 }
    ],
    technique: SEED_TECHNIQUES["T1048"],
    narrative: "Revoked active Kerberos tickets and session tokens for user jsmith@corp.com due to excessive domain SMB login failures.",
    efm: 0.95,
    rollbackInfo: "Requires Active Directory unlock",
    policy: "POL-REVOKE-MISMATCH-LOGIN",
    autonomy: "autonomous",
    timestamp: "2026-07-15T22:15:00Z"
  }
];

const SEED_NARRATIVE_DETAILS: NarrativeDetail[] = [
  {
    id: "narr-001",
    alertId: "alt-001",
    text: "Anomalous surge in inbound UDP packets to destination port 80, characterized by a near-zero source port entropy and a high overall volume (850k PPS), suggesting a direct reflection denial of service attack.",
    efm: 0.94,
    ana: 0.96,
    pc: 0.92,
    flagged: false,
    shapTopK: ["packet_rate_pps", "syn_flag_ratio", "entropy_src_port"],
    narrativeClaims: ["packet_rate_pps", "syn_flag_ratio", "entropy_src_port"],
    feedback: null
  },
  {
    id: "narr-002",
    alertId: "alt-002",
    text: "Inbound HTTP POST request containing database-specific SQL control syntax (`UNION SELECT`) matching standard exploit signatures. The request length and response payload size strongly validate the SQLi classification.",
    efm: 0.88,
    ana: 0.90,
    pc: 0.85,
    flagged: false,
    shapTopK: ["payload_sql_keywords", "uri_length", "response_bytes"],
    narrativeClaims: ["payload_sql_keywords", "uri_length", "response_bytes"],
    feedback: null
  },
  {
    id: "narr-003",
    alertId: "alt-003",
    text: "Internal host has sent over 4.2 GB of outbound structured queries via DNS protocol. Though labeled as exfiltration, model explanation fidelity is below threshold due to low feature-claim matching, requiring urgent review.",
    efm: 0.72,
    ana: 0.61, // Hallucination or mismatch!
    pc: 0.78,
    flagged: true,
    shapTopK: ["outbound_bytes_mb", "dns_query_length", "connection_count"],
    narrativeClaims: ["outbound_bytes_mb", "unrelated_cloud_log_feature", "malicious_ip_reputation"], // claims features that aren't top SHAP!
    feedback: null
  }
];

const SEED_POLICIES: Policy[] = [
  { id: "pol-1", class: "Direct Reflection DDoS", minRisk: 80, action: "IP Block", autonomy: "semi-autonomous", reversible: true, enabled: true },
  { id: "pol-2", class: "SQL Injection Exploit", minRisk: 90, action: "WAF Filter Insertion", autonomy: "manual", reversible: true, enabled: true },
  { id: "pol-3", class: "Data Exfiltration over DNS", minRisk: 75, action: "Isolate Endpoint", autonomy: "manual", reversible: true, enabled: true },
  { id: "pol-4", class: "Lateral Movement Attempt", minRisk: 60, action: "Credential Revocation", autonomy: "autonomous", reversible: true, enabled: true }
];

const SEED_AUDIT_LOGS: AuditLog[] = [
  { 
    id: "aud-001", 
    timestamp: "2026-07-16T01:00:00Z", 
    actor: "system", 
    event: "Model Eval", 
    entity: "SENTINELX-v1.4", 
    entityType: "Pipeline",
    entityId: "SENTINELX-v1.4",
    detail: "Completed hourly model prediction drift analysis. PSI is 0.04 (Normal).",
    detailJson: {
      pipeline_id: "SENTINELX-v1.4",
      timestamp: "2026-07-16T01:00:00Z",
      psi_metric: 0.0412,
      classification_drift_flag: false,
      validation_accuracy: 0.967,
      inference_count_24h: 41220,
      active_classes: ["Normal Traffic", "Reflection DDoS", "SQLi Exploit"]
    }
  },
  { 
    id: "aud-002", 
    timestamp: "2026-07-16T00:46:00Z", 
    actor: "system", 
    event: "Action Proposed", 
    entity: "act-201", 
    entityType: "Action",
    entityId: "act-201",
    detail: "Proposed blocking 198.51.100.42 automatically via rule POL-BLOCK-CRITICAL-DDoS.",
    detailJson: {
      action_id: "act-201",
      mitigation_type: "IP Block",
      target_ip: "198.51.100.42",
      proposed_by: "system",
      triggering_policy: "POL-BLOCK-CRITICAL-DDoS",
      model_confidence: 0.94,
      explanation_fidelity_efm: 0.94,
      reversible: true
    }
  },
  { 
    id: "aud-003", 
    timestamp: "2026-07-15T22:15:00Z", 
    actor: "autonomous-engine", 
    event: "Action Executed", 
    entity: "act-204", 
    entityType: "Action",
    entityId: "act-204",
    detail: "Revoked credentials for user jsmith@corp.com automatically (autonomy level: autonomous).",
    detailJson: {
      action_id: "act-204",
      mitigation_type: "Credential Revocation",
      target_user: "jsmith@corp.com",
      executed_by: "autonomous-engine",
      latency_ms: 45,
      active_sessions_killed: 3,
      domain_controller_status: "synchronized"
    }
  },
  { 
    id: "aud-004", 
    timestamp: "2026-07-15T18:00:00Z", 
    actor: "admin@sentinelx.ai", 
    event: "Policy Update", 
    entity: "pol-1", 
    entityType: "Policy",
    entityId: "pol-1",
    detail: "Changed autonomy level of POL-BLOCK-CRITICAL-DDoS to semi-autonomous.",
    detailJson: {
      policy_id: "pol-1",
      updated_by: "admin@sentinelx.ai",
      previous_autonomy_level: "manual",
      new_autonomy_level: "semi-autonomous",
      authorization_required: "analyst-approval",
      changelog_comment: "Compliance adjustment for Q3 neural guidelines"
    }
  }
];

const SEED_DRIFT: DriftMetrics = {
  classDistribution: [
    { label: "Normal Traffic", percentage: 84 },
    { label: "Direct Reflection DDoS", percentage: 8 },
    { label: "SQL Injection Exploit", percentage: 5 },
    { label: "Data Exfiltration over DNS", percentage: 2 },
    { label: "Lateral Movement Attempt", percentage: 1 }
  ],
  confidenceHistogram: [
    { bin: "0.0 - 0.2", count: 12 },
    { bin: "0.2 - 0.4", count: 45 },
    { bin: "0.4 - 0.6", count: 120 },
    { bin: "0.6 - 0.8", count: 340 },
    { bin: "0.8 - 1.0", count: 2890 }
  ],
  psiDriftFlag: false,
  psiValue: 0.04
};

const SEED_EXPERIMENT_METRICS: ExperimentMetrics = {
  e1: {
    precision: 0.942,
    recall: 0.931,
    f1: 0.936,
    confusionMatrix: {
      labels: ["Normal", "DDoS", "SQLi", "Exfil", "Lateral"],
      matrix: [
        [982, 4, 2, 1, 0],
        [3, 142, 1, 0, 0],
        [5, 2, 88, 0, 1],
        [1, 0, 2, 45, 1],
        [2, 0, 1, 1, 32]
      ]
    }
  },
  e2: {
    totalPerturbed: 250,
    flippedCount: 228,
    perturbationConsistency: 0.912
  },
  e3: {
    avgEfm: 0.884,
    flaggedLowConfidenceCount: 14,
    efmDistribution: [
      { bucket: "0.0 - 0.5", count: 4 },
      { bucket: "0.5 - 0.7", count: 10 },
      { bucket: "0.7 - 0.8", count: 32 },
      { bucket: "0.8 - 0.9", count: 148 },
      { bucket: "0.9 - 1.0", count: 556 }
    ]
  },
  e4: {
    validActionsTriggered: 112,
    invalidActionsAvoided: 18,
    rollbackSuccessRate: 0.985
  }
};

// ==========================================
// 3. Store State in LocalStorage / Memory
// ==========================================

function getLocalStorage<T>(key: string, defaultValue: T): T {
  try {
    const data = localStorage.getItem(`sentinelx_${key}`);
    return data ? JSON.parse(data) : defaultValue;
  } catch {
    return defaultValue;
  }
}

function setLocalStorage<T>(key: string, value: T): void {
  try {
    localStorage.setItem(`sentinelx_${key}`, JSON.stringify(value));
  } catch (e) {
    console.error(e);
  }
}

// Global Storage Keys
export const STORAGE_KEYS = {
  CURRENT_USER: "current_user",
  ALERTS: "alerts",
  INCIDENTS: "incidents",
  ACTIONS: "actions",
  NARRATIVES: "narratives",
  POLICIES: "policies",
  DRIFT: "drift",
  AUDIT: "audit",
  SAFE_MODE: "safe_mode",
  THRESHOLDS: "thresholds",
  REPLAY_STATUS: "replay_status",
  METRICS: "metrics",
  USERS: "users"
};

// Initialize State
export function initializeDB(force = false) {
  if (force || !localStorage.getItem("sentinelx_initialized")) {
    setLocalStorage(STORAGE_KEYS.CURRENT_USER, SEED_USERS[1]); // Default to Analyst (Sarah Connor)
    setLocalStorage(STORAGE_KEYS.USERS, SEED_USERS);
    setLocalStorage(STORAGE_KEYS.ALERTS, SEED_ALERTS);
    setLocalStorage(STORAGE_KEYS.INCIDENTS, SEED_INCIDENTS);
    setLocalStorage(STORAGE_KEYS.ACTIONS, SEED_ACTIONS);
    setLocalStorage(STORAGE_KEYS.NARRATIVES, SEED_NARRATIVE_DETAILS);
    setLocalStorage(STORAGE_KEYS.POLICIES, SEED_POLICIES);
    setLocalStorage(STORAGE_KEYS.DRIFT, SEED_DRIFT);
    setLocalStorage(STORAGE_KEYS.AUDIT, SEED_AUDIT_LOGS);
    setLocalStorage(STORAGE_KEYS.SAFE_MODE, true); // Safe mode starts enabled
    setLocalStorage(STORAGE_KEYS.THRESHOLDS, {
      "Direct Reflection DDoS": 0.80,
      "SQL Injection Exploit": 0.85,
      "Data Exfiltration over DNS": 0.75,
      "Lateral Movement Attempt": 0.70
    });
    setLocalStorage(STORAGE_KEYS.REPLAY_STATUS, {
      running: false,
      progress: 0,
      total: 1000,
      attackFile: "CICIDS_2017_Friday_PortScan.csv",
      rate: 100
    });
    setLocalStorage(STORAGE_KEYS.METRICS, SEED_EXPERIMENT_METRICS);
    localStorage.setItem("sentinelx_initialized", "true");
  }
}

// Always auto-run initialization on import
initializeDB();

// ==========================================
// 4. API Client Client-Side Implementation
// ==========================================

export const api = {
  // --- AUTH ENDPOINTS ---
  login: async (email: string, password: string): Promise<User> => {
    // Attempt real call, fallback to local storage
    try {
      const response = await fetch(`${apiBaseUrl}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password })
      });
      if (response.ok) {
        const user = await response.json();
        setLocalStorage(STORAGE_KEYS.CURRENT_USER, user);
        return user;
      }
    } catch {
      // Offline / Local fallback
    }

    const matchedUser = SEED_USERS.find(u => u.email.toLowerCase() === email.toLowerCase());
    if (matchedUser && password === "password") { // Mock validation
      setLocalStorage(STORAGE_KEYS.CURRENT_USER, matchedUser);
      api.addAuditLog(matchedUser.name, "Login Successful", "user", `User logged in with role ${matchedUser.role}`);
      return matchedUser;
    }
    throw new Error("Email or password is incorrect.");
  },

  getCurrentUser: (): User | null => {
    return getLocalStorage<User | null>(STORAGE_KEYS.CURRENT_USER, null);
  },

  logout: (): void => {
    const user = api.getCurrentUser();
    if (user) {
      api.addAuditLog(user.name, "Logout", "user", "User logged out");
    }
    localStorage.removeItem(`sentinelx_${STORAGE_KEYS.CURRENT_USER}`);
  },

  switchUserRole: (role: UserRole): User => {
    const current = api.getCurrentUser() || SEED_USERS[1];
    const newUser = { ...current, role };
    setLocalStorage(STORAGE_KEYS.CURRENT_USER, newUser);
    api.addAuditLog(newUser.name, "Role Switched", "user", `Switched active role to ${role}`);
    return newUser;
  },

  getPendingActions: async (): Promise<Action[]> => {
    return api.getActions("pending");
  },

  getAlert: async (id: string): Promise<Alert | undefined> => {
    return api.getAlertById(id);
  },

  getExplanation: async (id: string, method: string = "shap"): Promise<{ features: ShapValue[] }> => {
    try {
      const response = await fetch(`${apiBaseUrl}/alerts/${id}/explanation?method=${method}`);
      if (response.ok) return await response.json();
    } catch {}
    
    // Fallback: If LIME is requested, tweak features slightly so it looks dynamic
    const alert = await api.getAlertById(id);
    if (!alert) return { features: [] };
    if (method.toLowerCase() === "lime") {
      const limeFeatures = alert.shapFeatures.map((f, idx) => ({
        ...f,
        contribution: parseFloat((f.contribution * (idx % 2 === 0 ? 0.85 : 1.15)).toFixed(2))
      }));
      return { features: limeFeatures };
    }
    return { features: alert.shapFeatures };
  },

  postPerturb: async (id: string, disabledFeatures: string[] = []): Promise<{
    originalClass: string;
    perturbedClass: string;
    originalConfidence: number;
    perturbedConfidence: number;
    predictionFlipped: boolean;
  }> => {
    try {
      const response = await fetch(`${apiBaseUrl}/alerts/${id}/perturb`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ disabledFeatures })
      });
      if (response.ok) return await response.json();
    } catch {}
    return api.perturbExplanation(id, disabledFeatures);
  },

  getNarrative: async (alertId: string, audience?: string): Promise<any> => {
    if (audience) {
      try {
        const response = await fetch(`${apiBaseUrl}/alerts/${alertId}/narrative?audience=${audience}`);
        if (response.ok) return await response.json();
      } catch {}
      
      // Fallback tailored narratives
      const alert = await api.getAlertById(alertId);
      if (!alert) return { narrative: "Narrative not available." };
      
      if (audience === "executive") {
        return {
          narrative: `Executive Summary: This threat is classified as ${alert.class} with a confidence of ${Math.round(alert.confidence * 100)}%. It involves critical risk to target system ${alert.dstIp} from origin ${alert.srcIp}. Automated mitigation has been staged to preserve operational integrity. Explanation fidelity is assessed at ${Math.round(alert.efm * 100)}%.`
        };
      } else if (audience === "technical") {
        return {
          narrative: `Technical Detail: Detected signature activity matching ${alert.class}. Core features implicated in neural layer activation: [${alert.shapFeatures.map(f => f.feature).join(", ")}]. Traffic payload metrics suggest an exploit pattern matching MITRE technique ${alert.techniqueId} (${alert.techniqueName}).`
        };
      } else {
        return { narrative: alert.narrative };
      }
    } else {
      // Explanations Explorer case, returns NarrativeDetail
      return api.getNarrativeById(alertId);
    }
  },

  getStream: (onMessage: (data: { type: "alert" | "action"; data: any }) => void): (() => void) => {
    const wsUrl = "ws://localhost:8000/stream";
    const ws = new WebSocket(wsUrl);

    ws.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data);
        onMessage(payload);
      } catch (err) {
        console.error("Failed to parse WebSocket stream message", err);
      }
    };

    ws.onerror = (err) => {
      console.warn("WebSocket stream error:", err);
    };

    let fallbackInterval: any = null;
    
    setTimeout(() => {
      if (ws.readyState !== WebSocket.OPEN) {
        console.log("WebSocket stream not active. Starting local mock stream fallback...");
        fallbackInterval = setInterval(() => {
          const isAlert = Math.random() > 0.4;
          if (isAlert) {
            const mockAlert: Alert = {
              id: `alt-${Math.floor(Math.random() * 9000) + 1000}`,
              timestamp: new Date().toISOString(),
              srcIp: `192.168.1.${Math.floor(Math.random() * 254) + 1}`,
              dstIp: "10.0.1.10",
              class: Math.random() > 0.5 ? "Data Exfiltration over DNS" : "Lateral Movement Attempt",
              confidence: parseFloat((0.7 + Math.random() * 0.28).toFixed(2)),
              severity: Math.random() > 0.6 ? "critical" : (Math.random() > 0.5 ? "high" : "medium"),
              status: "open",
              techniqueId: "T1048",
              techniqueName: "Exfiltration Over Alternative Protocol",
              explanationId: "exp-mock",
              narrative: "Dynamic real-time stream event detected. High volume of outbound DNS queries containing high-entropy subdomains.",
              efm: parseFloat((0.65 + Math.random() * 0.3).toFixed(2)),
              shapFeatures: [
                { feature: "dns_query_entropy", value: "4.8", contribution: 0.45 },
                { feature: "packet_rate_pps", value: "120", contribution: 0.25 }
              ]
            };
            onMessage({ type: "alert", data: mockAlert });
          } else {
            const mockAction: Action = {
              id: `act-${Math.floor(Math.random() * 900) + 300}`,
              type: "Process Termination",
              target: `proc_sus_service_${Math.floor(Math.random() * 1000)}.exe`,
              riskScore: 65 + Math.floor(Math.random() * 30),
              riskBand: "high",
              status: "pending",
              evidence: [
                { feature: "unsigned_binary_flag", value: "True", contribution: 0.55 }
              ],
              technique: {
                id: "T1190",
                name: "Exploit Public-Facing Application",
                tactic: "Initial Access",
                mitigation: "Terminate suspicious child processes"
              },
              narrative: "Dynamic real-time action proposal stream event.",
              efm: 0.88,
              rollbackInfo: "Fully reversible instantly",
              policy: "POL-AUTO-PROCESS",
              autonomy: "semi-autonomous",
              timestamp: new Date().toISOString()
            };
            onMessage({ type: "action", data: mockAction });
          }
        }, 8000);
      }
    }, 3000);

    return () => {
      ws.close();
      if (fallbackInterval) {
        clearInterval(fallbackInterval);
      }
    };
  },

  // --- ALERTS ENDPOINTS ---
  getAlerts: async (): Promise<Alert[]> => {
    try {
      const response = await fetch(`${apiBaseUrl}/alerts`);
      if (response.ok) return await response.json();
    } catch {}
    return getLocalStorage<Alert[]>(STORAGE_KEYS.ALERTS, SEED_ALERTS);
  },

  getAlertById: async (id: string): Promise<Alert | undefined> => {
    try {
      const response = await fetch(`${apiBaseUrl}/alerts/${id}`);
      if (response.ok) return await response.json();
    } catch {}
    const alerts = getLocalStorage<Alert[]>(STORAGE_KEYS.ALERTS, SEED_ALERTS);
    return alerts.find(a => a.id === id);
  },

  updateAlertStatus: async (id: string, status: AlertStatus): Promise<Alert> => {
    const user = api.getCurrentUser()?.name || "system";
    let updatedAlert: Alert | undefined;

    try {
      const response = await fetch(`${apiBaseUrl}/alerts/${id}/status`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status })
      });
      if (response.ok) {
        updatedAlert = await response.json();
      }
    } catch {}

    const alerts = getLocalStorage<Alert[]>(STORAGE_KEYS.ALERTS, SEED_ALERTS);
    const updated = alerts.map(a => {
      if (a.id === id) {
        const alt = { ...a, status };
        updatedAlert = alt;
        return alt;
      }
      return a;
    });
    setLocalStorage(STORAGE_KEYS.ALERTS, updated);
    api.addAuditLog(user, "Alert Status Updated", id, `Alert status changed to ${status}`);
    
    if (!updatedAlert) throw new Error("Alert not found");
    return updatedAlert;
  },

  // --- INCIDENTS ENDPOINTS ---
  getIncidents: async (): Promise<Incident[]> => {
    try {
      const response = await fetch(`${apiBaseUrl}/incidents`);
      if (response.ok) return await response.json();
    } catch {}
    return getLocalStorage<Incident[]>(STORAGE_KEYS.INCIDENTS, SEED_INCIDENTS);
  },

  getIncidentById: async (id: string): Promise<Incident | undefined> => {
    try {
      const response = await fetch(`${apiBaseUrl}/incidents/${id}`);
      if (response.ok) return await response.json();
    } catch {}
    const incidents = getLocalStorage<Incident[]>(STORAGE_KEYS.INCIDENTS, SEED_INCIDENTS);
    return incidents.find(i => i.id === id);
  },

  updateIncidentStatus: async (id: string, status: "open" | "contained" | "resolved"): Promise<Incident> => {
    const user = api.getCurrentUser()?.name || "system";
    let updatedInc: Incident | undefined;

    const incidents = getLocalStorage<Incident[]>(STORAGE_KEYS.INCIDENTS, SEED_INCIDENTS);
    const updated = incidents.map(i => {
      if (i.id === id) {
        const item = { ...i, status };
        updatedInc = item;
        return item;
      }
      return i;
    });
    setLocalStorage(STORAGE_KEYS.INCIDENTS, updated);
    api.addAuditLog(user, "Incident Status Updated", id, `Incident status updated to ${status}`);

    if (!updatedInc) throw new Error("Incident not found");
    return updatedInc;
  },

  // --- ACTIONS & APPROVALS ENDPOINTS (C1 & S6) ---
  getActions: async (statusFilter?: ActionStatus): Promise<Action[]> => {
    try {
      const url = statusFilter ? `${apiBaseUrl}/actions?status=${statusFilter}` : `${apiBaseUrl}/actions`;
      const response = await fetch(url);
      if (response.ok) return await response.json();
    } catch {}
    
    const actions = getLocalStorage<Action[]>(STORAGE_KEYS.ACTIONS, SEED_ACTIONS);
    if (statusFilter) {
      return actions.filter(a => a.status === statusFilter);
    }
    return actions;
  },

  approveAction: async (id: string): Promise<Action> => {
    const user = api.getCurrentUser()?.name || "system";
    let updatedAction: Action | undefined;

    try {
      const response = await fetch(`${apiBaseUrl}/actions/${id}/approve`, { method: "POST" });
      if (response.ok) updatedAction = await response.json();
    } catch {}

    const actions = getLocalStorage<Action[]>(STORAGE_KEYS.ACTIONS, SEED_ACTIONS);
    const updated = actions.map(a => {
      if (a.id === id) {
        const item: Action = { ...a, status: "applied" };
        updatedAction = item;
        return item;
      }
      return a;
    });
    setLocalStorage(STORAGE_KEYS.ACTIONS, updated);
    api.addAuditLog(user, "Action Approved", id, `Action approved and applied to target: ${updatedAction?.target}`);

    if (!updatedAction) throw new Error("Action not found");
    return updatedAction;
  },

  rejectAction: async (id: string, reason: string): Promise<Action> => {
    const user = api.getCurrentUser()?.name || "system";
    let updatedAction: Action | undefined;

    try {
      const response = await fetch(`${apiBaseUrl}/actions/${id}/reject`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reason })
      });
      if (response.ok) updatedAction = await response.json();
    } catch {}

    const actions = getLocalStorage<Action[]>(STORAGE_KEYS.ACTIONS, SEED_ACTIONS);
    const updated = actions.map(a => {
      if (a.id === id) {
        const item: Action = { ...a, status: "rejected", rejectReason: reason };
        updatedAction = item;
        return item;
      }
      return a;
    });
    setLocalStorage(STORAGE_KEYS.ACTIONS, updated);
    api.addAuditLog(user, "Action Rejected", id, `Action rejected. Reason: ${reason}`);

    if (!updatedAction) throw new Error("Action not found");
    return updatedAction;
  },

  rollbackAction: async (id: string): Promise<Action> => {
    const user = api.getCurrentUser()?.name || "system";
    let updatedAction: Action | undefined;

    try {
      const response = await fetch(`${apiBaseUrl}/actions/${id}/rollback`, { method: "POST" });
      if (response.ok) updatedAction = await response.json();
    } catch {}

    const actions = getLocalStorage<Action[]>(STORAGE_KEYS.ACTIONS, SEED_ACTIONS);
    const updated = actions.map(a => {
      if (a.id === id) {
        const item: Action = { ...a, status: "rolled_back" };
        updatedAction = item;
        return item;
      }
      return a;
    });
    setLocalStorage(STORAGE_KEYS.ACTIONS, updated);
    api.addAuditLog(user, "Action Rolled Back", id, `Reversed active action on target: ${updatedAction?.target}`);

    if (!updatedAction) throw new Error("Action not found");
    return updatedAction;
  },

  triggerManualAction: async (type: string, target: string, policyId?: string): Promise<Action> => {
    const user = api.getCurrentUser()?.name || "system";
    
    const newAction: Action = {
      id: `act-${Math.floor(Math.random() * 900) + 300}`,
      type,
      target,
      riskScore: 70 + Math.floor(Math.random() * 25),
      riskBand: "high",
      status: "applied",
      evidence: [
        { feature: "manual_intervention_flag", value: "True", contribution: 0.60 },
        { feature: "operator_severity_rating", value: "High", contribution: 0.35 }
      ],
      technique: SEED_TECHNIQUES["T1190"],
      narrative: `Manual operator action triggered by ${user} to immediately deploy a response of type '${type}' against target '${target}'.`,
      efm: 1.0,
      rollbackInfo: "Fully reversible instantly via Operator Rollback.",
      policy: policyId || "POL-MANUAL-OVERRIDE",
      autonomy: "manual",
      timestamp: new Date().toISOString()
    };

    try {
      const response = await fetch(`${apiBaseUrl}/actions/manual`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ type, target, policyId })
      });
      if (response.ok) return await response.json();
    } catch {}

    const actions = getLocalStorage<Action[]>(STORAGE_KEYS.ACTIONS, SEED_ACTIONS);
    setLocalStorage(STORAGE_KEYS.ACTIONS, [newAction, ...actions]);
    api.addAuditLog(user, "Manual Action Dispatched", newAction.id, `Manual ${type} dispatched on ${target}`);

    return newAction;
  },

  createManualAction: async (payload: { type: string; target: string; policy?: string }): Promise<Action> => {
    return api.triggerManualAction(payload.type, payload.target, payload.policy);
  },

  // --- EXPLANATIONS EXPLORER (C3 & S7) ---
  getNarratives: async (): Promise<NarrativeDetail[]> => {
    try {
      const response = await fetch(`${apiBaseUrl}/narratives`);
      if (response.ok) return await response.json();
    } catch {}
    return getLocalStorage<NarrativeDetail[]>(STORAGE_KEYS.NARRATIVES, SEED_NARRATIVE_DETAILS);
  },

  getNarrativeById: async (id: string): Promise<NarrativeDetail | undefined> => {
    const narratives = await api.getNarratives();
    return narratives.find(n => n.id === id);
  },

  submitNarrativeFeedback: async (id: string, feedback: "faithful" | "unfaithful"): Promise<NarrativeDetail> => {
    const user = api.getCurrentUser()?.name || "system";
    let updatedNarr: NarrativeDetail | undefined;

    try {
      const response = await fetch(`${apiBaseUrl}/narratives/${id}/feedback`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ feedback })
      });
      if (response.ok) updatedNarr = await response.json();
    } catch {}

    const narratives = getLocalStorage<NarrativeDetail[]>(STORAGE_KEYS.NARRATIVES, SEED_NARRATIVE_DETAILS);
    const updated = narratives.map(n => {
      if (n.id === id) {
        const item = { ...n, feedback };
        updatedNarr = item;
        return item;
      }
      return n;
    });
    setLocalStorage(STORAGE_KEYS.NARRATIVES, updated);
    api.addAuditLog(user, "Explanation Feedback", id, `Analyst marked narrative explanation as: ${feedback}`);

    if (!updatedNarr) throw new Error("Narrative not found");
    return updatedNarr;
  },

  getExplanationMetrics: async (): Promise<any> => {
    return api.getExperimentMetrics("E3");
  },

  postNarrativeFeedback: async (id: string, verdict: "faithful" | "unfaithful"): Promise<NarrativeDetail> => {
    return api.submitNarrativeFeedback(id, verdict);
  },

  getIncident: async (id: string): Promise<Incident | undefined> => {
    return api.getIncidentById(id);
  },

  // --- POLICIES ENDPOINTS (S8) ---
  getPolicies: async (): Promise<Policy[]> => {
    try {
      const response = await fetch(`${apiBaseUrl}/policies`);
      if (response.ok) return await response.json();
    } catch {}
    return getLocalStorage<Policy[]>(STORAGE_KEYS.POLICIES, SEED_POLICIES);
  },

  createPolicy: async (policy: Policy): Promise<Policy> => {
    return api.savePolicy(policy);
  },

  updatePolicy: async (id: string, policy: Policy): Promise<Policy> => {
    const updatedPolicy = { ...policy, id };
    return api.savePolicy(updatedPolicy);
  },

  savePolicy: async (policy: Policy): Promise<Policy> => {
    const user = api.getCurrentUser()?.name || "system";
    let result = policy;

    try {
      const response = await fetch(`${apiBaseUrl}/policies`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(policy)
      });
      if (response.ok) result = await response.json();
    } catch {}

    const policies = getLocalStorage<Policy[]>(STORAGE_KEYS.POLICIES, SEED_POLICIES);
    const existingIndex = policies.findIndex(p => p.id === policy.id);
    let updated: Policy[];

    if (existingIndex >= 0) {
      updated = [...policies];
      updated[existingIndex] = policy;
      api.addAuditLog(user, "Policy Updated", policy.id, `Modified policy for class ${policy.class}`);
    } else {
      updated = [policy, ...policies];
      api.addAuditLog(user, "Policy Created", policy.id, `Created new policy rule for class ${policy.class}`);
    }

    setLocalStorage(STORAGE_KEYS.POLICIES, updated);
    return result;
  },

  deletePolicy: async (id: string): Promise<void> => {
    const user = api.getCurrentUser()?.name || "system";
    const policies = getLocalStorage<Policy[]>(STORAGE_KEYS.POLICIES, SEED_POLICIES);
    const updated = policies.filter(p => p.id !== id);
    setLocalStorage(STORAGE_KEYS.POLICIES, updated);
    api.addAuditLog(user, "Policy Deleted", id, "Policy removed from rule engine");
  },

  // --- ADMIN ENDPOINTS (S9) ---
  getSafeMode: async (): Promise<boolean> => {
    try {
      const response = await fetch(`${apiBaseUrl}/admin/safe-mode`);
      if (response.ok) {
        const data = await response.json();
        return data.safeMode;
      }
    } catch {}
    return getLocalStorage<boolean>(STORAGE_KEYS.SAFE_MODE, true);
  },

  setSafeMode: async (enabled: boolean): Promise<boolean> => {
    const user = api.getCurrentUser()?.name || "system";
    try {
      await fetch(`${apiBaseUrl}/admin/safe-mode`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ safeMode: enabled })
      });
    } catch {}
    
    setLocalStorage(STORAGE_KEYS.SAFE_MODE, enabled);
    api.addAuditLog(user, "Safe Mode Changed", "system", `Safe Mode is now: ${enabled ? "ACTIVE (Human approval required)" : "BYPASSED (Full automation mode)"}`);
    return enabled;
  },

  toggleSafeMode: async (enabled: boolean): Promise<boolean> => {
    return api.setSafeMode(enabled);
  },

  getThresholds: async (): Promise<Record<string, number>> => {
    try {
      const response = await fetch(`${apiBaseUrl}/admin/thresholds`);
      if (response.ok) return await response.json();
    } catch {}
    return getLocalStorage<Record<string, number>>(STORAGE_KEYS.THRESHOLDS, {
      "Direct Reflection DDoS": 0.80,
      "SQL Injection Exploit": 0.85,
      "Data Exfiltration over DNS": 0.75,
      "Lateral Movement Attempt": 0.70
    });
  },

  saveThresholds: async (thresholds: Record<string, number>): Promise<Record<string, number>> => {
    const user = api.getCurrentUser()?.name || "system";
    try {
      await fetch(`${apiBaseUrl}/admin/thresholds`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(thresholds)
      });
    } catch {}
    setLocalStorage(STORAGE_KEYS.THRESHOLDS, thresholds);
    api.addAuditLog(user, "Thresholds Updated", "system", `Model class activation thresholds modified.`);
    return thresholds;
  },

  setThresholds: async (thresholds: Record<string, number>): Promise<Record<string, number>> => {
    return api.saveThresholds(thresholds);
  },

  getUsers: async (): Promise<User[]> => {
    try {
      const response = await fetch(`${apiBaseUrl}/admin/users`);
      if (response.ok) return await response.json();
    } catch {}
    return getLocalStorage<User[]>(STORAGE_KEYS.USERS, SEED_USERS);
  },

  createUser: async (user: User): Promise<User> => {
    const actor = api.getCurrentUser()?.name || "system";
    try {
      const response = await fetch(`${apiBaseUrl}/admin/users`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(user)
      });
      if (response.ok) return await response.json();
    } catch {}

    const users = getLocalStorage<User[]>(STORAGE_KEYS.USERS, SEED_USERS);
    const updated = [user, ...users];
    setLocalStorage(STORAGE_KEYS.USERS, updated);
    api.addAuditLog(actor, "User Created", user.id, `Created user ${user.name} with role ${user.role}`);
    return user;
  },

  updateUser: async (id: string, user: User): Promise<User> => {
    const actor = api.getCurrentUser()?.name || "system";
    try {
      const response = await fetch(`${apiBaseUrl}/admin/users/${id}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(user)
      });
      if (response.ok) return await response.json();
    } catch {}

    const users = getLocalStorage<User[]>(STORAGE_KEYS.USERS, SEED_USERS);
    const updated = users.map(u => u.id === id ? user : u);
    setLocalStorage(STORAGE_KEYS.USERS, updated);
    api.addAuditLog(actor, "User Updated", id, `Updated user ${user.name} role to ${user.role}`);
    return user;
  },

  getDrift: async (): Promise<DriftMetrics> => {
    try {
      const response = await fetch(`${apiBaseUrl}/admin/drift`);
      if (response.ok) return await response.json();
    } catch {}
    return getLocalStorage<DriftMetrics>(STORAGE_KEYS.DRIFT, SEED_DRIFT);
  },

  // --- EXPERIMENTS & RESEARCH ENDPOINTS (S10) ---
  getReplayStatus: async (): Promise<ReplayStatus> => {
    try {
      const response = await fetch(`${apiBaseUrl}/experiments/replay/status`);
      if (response.ok) return await response.json();
    } catch {}
    return getLocalStorage<ReplayStatus>(STORAGE_KEYS.REPLAY_STATUS, {
      running: false,
      progress: 0,
      total: 1000,
      attackFile: "CICIDS_2017_Friday_PortScan.csv",
      rate: 100
    });
  },

  startReplay: async (attackFile: string, rate: number): Promise<ReplayStatus> => {
    const user = api.getCurrentUser()?.name || "system";
    const status: ReplayStatus = {
      running: true,
      progress: 0,
      total: 1000,
      attackFile,
      rate
    };
    
    setLocalStorage(STORAGE_KEYS.REPLAY_STATUS, status);
    api.addAuditLog(user, "Attack Replay Started", "replay-engine", `Initiated replay of file ${attackFile} at ${rate} pps.`);
    
    // Simulate progression of the replay in the background via local timers
    const progressTimer = setInterval(() => {
      const curr = getLocalStorage<ReplayStatus>(STORAGE_KEYS.REPLAY_STATUS, status);
      if (curr.running) {
        if (curr.progress >= curr.total) {
          curr.running = false;
          curr.progress = curr.total;
          clearInterval(progressTimer);
          api.addAuditLog("system", "Attack Replay Finished", "replay-engine", `Finished replay of file ${attackFile}.`);
          
          // Generate a mock alert automatically when replay finishes to give a live experience
          api.simulateLiveReplayAlert();
        } else {
          curr.progress = Math.min(curr.total, curr.progress + Math.floor(Math.random() * 50) + 10);
        }
        setLocalStorage(STORAGE_KEYS.REPLAY_STATUS, curr);
      } else {
        clearInterval(progressTimer);
      }
    }, 1000);

    return status;
  },

  stopReplay: async (): Promise<ReplayStatus> => {
    const user = api.getCurrentUser()?.name || "system";
    const status = getLocalStorage<ReplayStatus>(STORAGE_KEYS.REPLAY_STATUS, {
      running: false,
      progress: 0,
      total: 1000,
      attackFile: "",
      rate: 100
    });
    status.running = false;
    setLocalStorage(STORAGE_KEYS.REPLAY_STATUS, status);
    api.addAuditLog(user, "Attack Replay Terminated", "replay-engine", `Manually aborted replay simulation.`);
    return status;
  },

  getExperimentMetrics: async (expType = "E3"): Promise<ExperimentMetrics> => {
    try {
      const response = await fetch(`${apiBaseUrl}/experiments/metrics?exp=${expType}`);
      if (response.ok) return await response.json();
    } catch {}
    return getLocalStorage<ExperimentMetrics>(STORAGE_KEYS.METRICS, SEED_EXPERIMENT_METRICS);
  },

  getMetrics: async (expType = "E3"): Promise<ExperimentMetrics> => {
    return api.getExperimentMetrics(expType);
  },

  // --- AUDIT ENDPOINTS (S11) ---
  getAuditLogs: async (): Promise<AuditLog[]> => {
    try {
      const response = await fetch(`${apiBaseUrl}/audit`);
      if (response.ok) return await response.json();
    } catch {}
    return getLocalStorage<AuditLog[]>(STORAGE_KEYS.AUDIT, SEED_AUDIT_LOGS);
  },

  getAudit: async (filters?: { event?: string; actor?: string; startTime?: string; endTime?: string }): Promise<AuditLog[]> => {
    const logs = await api.getAuditLogs();
    if (!filters) return logs;
    let filtered = [...logs];
    if (filters.event && filters.event !== "all") {
      filtered = filtered.filter(l => l.event.toLowerCase() === filters.event!.toLowerCase());
    }
    if (filters.actor && filters.actor !== "all") {
      filtered = filtered.filter(l => l.actor.toLowerCase() === filters.actor!.toLowerCase());
    }
    if (filters.startTime) {
      const start = new Date(filters.startTime).getTime();
      filtered = filtered.filter(l => new Date(l.timestamp).getTime() >= start);
    }
    if (filters.endTime) {
      const end = new Date(filters.endTime).getTime();
      filtered = filtered.filter(l => new Date(l.timestamp).getTime() <= end);
    }
    return filtered;
  },

  addAuditLog: (actor: string, event: string, entity: string, detail: string, entityType = "System", detailJson?: any): void => {
    const logs = getLocalStorage<AuditLog[]>(STORAGE_KEYS.AUDIT, SEED_AUDIT_LOGS);
    const newLog: AuditLog = {
      id: `aud-${Math.floor(Math.random() * 9000) + 1000}`,
      timestamp: new Date().toISOString(),
      actor,
      event,
      entity,
      entityType,
      entityId: entity,
      detail,
      detailJson: detailJson || {
        log_id: `aud-${Math.floor(Math.random() * 9000) + 1000}`,
        timestamp: new Date().toISOString(),
        actor,
        event_class: event,
        target_entity: entity,
        entity_type: entityType,
        description: detail
      }
    };
    setLocalStorage(STORAGE_KEYS.AUDIT, [newLog, ...logs]);
  },

  // Helper helper to simulate background detection of live threat
  simulateLiveReplayAlert: () => {
    const alerts = getLocalStorage<Alert[]>(STORAGE_KEYS.ALERTS, SEED_ALERTS);
    const newAlert: Alert = {
      id: `alt-005`,
      timestamp: new Date().toISOString(),
      srcIp: "192.168.1.155",
      dstIp: "10.0.1.10",
      class: "SQL Injection Exploit",
      confidence: 0.94,
      severity: "high",
      status: "open",
      techniqueId: "T1190",
      techniqueName: "Exploit Public-Facing Application",
      explanationId: "exp-005",
      efm: 0.92,
      narrative: "Replay detection triggered. Multiple high-entropy patterns match URL SQL parameter structures containing UNION payload descriptors.",
      shapFeatures: SEED_SHAP_SQLI,
    };
    setLocalStorage(STORAGE_KEYS.ALERTS, [newAlert, ...alerts]);

    const actions = getLocalStorage<Action[]>(STORAGE_KEYS.ACTIONS, SEED_ACTIONS);
    const newAction: Action = {
      id: `act-205`,
      type: "WAF Filter Insertion",
      target: "SQLi Pattern [UNION_REPLAY]",
      riskScore: 82,
      riskBand: "high",
      status: "pending",
      evidence: SEED_SHAP_SQLI,
      technique: SEED_TECHNIQUES["T1190"],
      narrative: "Replay response proposal. Restrict dynamic execution vectors matching active UNION exploit features.",
      efm: 0.92,
      rollbackInfo: "Instant policy removal supported",
      policy: "POL-WAF-BLOCK-SQLI",
      autonomy: "semi-autonomous",
      timestamp: new Date().toISOString()
    };
    setLocalStorage(STORAGE_KEYS.ACTIONS, [newAction, ...actions]);

    const incidents = getLocalStorage<Incident[]>(STORAGE_KEYS.INCIDENTS, SEED_INCIDENTS);
    const newInc: Incident = {
      id: `inc-103`,
      title: "Replay Induced SQLi Intrusion Vector",
      status: "open",
      severity: "high",
      alertsCount: 1,
      alerts: [newAlert],
      description: "Exploitation attempt identified during active replay segment parsing.",
      techniqueId: "T1190",
      techniqueName: "Exploit Public-Facing Application",
      timestamp: new Date().toISOString(),
      riskScore: 82
    };
    setLocalStorage(STORAGE_KEYS.INCIDENTS, [newInc, ...incidents]);
  },

  // --- PERTURBATION SIMULATION (PC Metrics in S4) ---
  perturbExplanation: async (alertId: string, disabledFeatures: string[]): Promise<{
    originalClass: string;
    perturbedClass: string;
    originalConfidence: number;
    perturbedConfidence: number;
    predictionFlipped: boolean;
  }> => {
    // Standard simulation
    const alerts = getLocalStorage<Alert[]>(STORAGE_KEYS.ALERTS, SEED_ALERTS);
    const target = alerts.find(a => a.id === alertId);
    const hasCrucialFeatures = disabledFeatures.includes("packet_rate_pps") || disabledFeatures.includes("payload_sql_keywords") || disabledFeatures.includes("outbound_bytes_mb");
    
    let originalClass = target ? target.class : "Threat Detection";
    let originalConfidence = target ? target.confidence : 0.95;
    let perturbedClass = hasCrucialFeatures ? "Normal Traffic" : originalClass;
    let perturbedConfidence = hasCrucialFeatures ? 0.12 : Math.max(0.2, originalConfidence - (disabledFeatures.length * 0.15));
    let predictionFlipped = hasCrucialFeatures;

    return {
      originalClass,
      perturbedClass,
      originalConfidence,
      perturbedConfidence,
      predictionFlipped
    };
  }
};
