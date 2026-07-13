# SENTINELX v3 — Security & Compliance

> A security product must itself be secure. This is the production security posture and compliance roadmap. (Note: this is operational security, distinct from the *research* on adversarial robustness in v2 W1 — both matter, for different reasons.)

---

## 1. Secrets & credentials
- No secrets in env files or images in prod. Use a secrets manager (Vault / AWS Secrets Manager / GCP Secret Manager).
- Short-lived, rotated credentials for DB, Kafka, LLM APIs, and especially enforcement connectors.
- Workload identity (IRSA / Workload Identity) instead of static cloud keys.

## 2. Encryption
- **In transit:** TLS everywhere at the edge; mTLS between internal services (service mesh optional).
- **At rest:** encrypted DB, object storage, and backups (managed KMS).
- Field-level encryption for the most sensitive data if a tenant requires it.

## 3. Enforcement blast-radius control (the highest-risk surface)
- Enforcement service isolated in its own network segment, least-privilege scoped creds per connector.
- Dry-run and staged autonomy rollout (see data pipeline doc).
- Global kill-switch (platform safe mode) independent of the API's health.
- Every action reversible or explicitly approval-forced (v1 BR-4, still enforced).

## 4. Audit & tamper evidence
- v1's append-only audit log → **WORM object storage** + hash-chaining (each entry includes the previous entry's hash) so tampering is detectable.
- Log: every action, approval, rollback, config/policy change, model/policy promotion, SSO/role change, cross-org platform-admin access (break-glass).
- Immutability holds at scale — no update/delete path exists.

## 5. Application security
- OWASP-aligned: input validation (Pydantic), authz on every endpoint (org-scoped RBAC), rate limiting, output encoding.
- Dependency + image scanning in CI (Trivy/Snyk); SBOM generated.
- Prompt-injection defense for the LLM layer: the grounding constraint (only provided facts) + structured output + EFM already limit blast radius; add input sanitization on any free-text that reaches a prompt, and never let LLM output directly trigger an enforcement action without the Justification Object + EFM gate + (for destructive actions) human approval.

## 6. AI-specific risks (operational)
- **Explanation as attack surface** (the v2 W1 research, applied operationally): rate-limit and access-control the explanation endpoints; monitor explanation stability; treat a fleet-wide EFM drop as a possible manipulation signal.
- **Model poisoning** (relevant if federated/retraining): validate training data provenance; human-gate promotions; anomaly-check candidate models before promotion.

## 7. Compliance posture (roadmap, not a checkbox)
- **SOC 2 Type II:** the audit log, access controls, change management (GitOps), encryption, and monitoring here are the substrate. Formal audit is a business process, not code.
- **GDPR / data protection:** data residency (multitenancy), verifiable tenant deletion, data-processing records, minimization (don't store raw payloads you don't need).
- **Data retention** codified per tenant/compliance (data pipeline doc).
- If selling to regulated sectors, expect requirements for pen-testing, vulnerability management SLAs, and incident-response commitments.

## 8. Threat model (document it)
- Assets: tenant data, models, enforcement credentials, the audit log.
- Adversaries: external attacker probing the platform, malicious insider, a tenant trying to reach another tenant's data, an attacker manipulating explanations/models.
- Mitigations map to the sections above; keep this threat model as a living doc and review it per release.

## 9. Carried-over guarantee
None of this changes the research behavior (Justification Object, EFM, XPE). It hardens the environment around it. Security posture and research novelty are orthogonal — both are needed for a product, only the latter is needed for the paper.
