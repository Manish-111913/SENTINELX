# SENTINELX v3 — Multi-Tenancy, SSO & Org-Scoped RBAC

> Turns the single-org v1 into a platform multiple organizations can use in isolation. Extends v1's RBAC; does not replace it.

---

## 1. Tenancy model (pick one; recommend hybrid)
| Model | Isolation | Cost | When |
|---|---|---|---|
| Shared DB, row-level (tenant_id on every table) | logical | low | most SaaS; default |
| Schema-per-tenant | stronger | medium | regulated mid-size |
| DB-per-tenant | strongest | high | large/regulated enterprises |
**Recommended:** row-level (`org_id` column + enforced filter) for most tenants; DB-per-tenant offered as an enterprise tier. Row-level is the pragmatic default.

## 2. Schema changes
- Add `org_id` (FK → `organizations`) to every tenant-scoped table: users, flows, alerts, incidents, actions, policies, narratives, approvals, firewall_rules, audit_logs, model_versions.
- New tables: `organizations` (id, name, tier, settings_json, created_at), `org_memberships` (user_id, org_id, role).
- **Every query is org-scoped** by a mandatory filter injected server-side. A missing `org_id` filter is a security bug — enforce via a base query/repository layer, not per-endpoint discipline.

## 3. Isolation enforcement
- Server-side, always: derive `org_id` from the authenticated principal's active org, never from a client-supplied value.
- Row-level security (Postgres RLS) as defense-in-depth so even a query bug can't cross tenants.
- Object storage: prefix keys by `org_id`; scope signed URLs.
- Kafka: include `org_id` in event keys; consumers filter/authorize.

## 4. Authentication / SSO
- Local JWT (v1) stays for dev/small tenants.
- **Enterprise SSO:** OIDC / SAML via an IdP (Okta, Azure AD, Google Workspace). Map IdP groups → SENTINELX roles.
- SCIM for automated user provisioning/deprovisioning (enterprise requirement).
- MFA enforced at the IdP.

## 5. Org-scoped RBAC (extends v1 roles)
- v1 roles (viewer/analyst/admin/researcher) now exist **within** an org.
- Add platform-level roles: `org_owner` (manages the org, billing, SSO config) and `platform_admin` (SENTINELX operator — cross-org support, break-glass, fully audited).
- A user can belong to multiple orgs with different roles; the active org is part of the session.

## 6. Per-tenant configuration & quotas
- Per-org: detection thresholds, policies, autonomy defaults, safe-mode, LLM provider/budget, retention window, enforcer connectors.
- Quotas/limits per tier: flows/sec, alerts/day, narration calls/day (LLM cost control), storage. Enforced at the gateway + service layer.
- Per-org feature flags (e.g., which v2 workstreams are enabled for that tenant).

## 7. Data residency & deletion
- Optionally pin a tenant's data to a region (residency/compliance).
- Tenant offboarding: full, verifiable deletion of org-scoped data (except legally-required audit retention) — required for GDPR.

## 8. What stays the same
- The Justification Object, EFM, XPE, safe mode, approval, rollback all operate identically — just scoped to an org. The research behavior is untouched; multi-tenancy is an access/isolation wrapper.
