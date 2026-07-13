# SENTINELX v3 — Enterprise Integrations

> Connecting SENTINELX to the tools a real SOC already runs. All behind interfaces so they're optional per tenant.

---

## 1. SIEM / SOAR
- **Outbound to SIEM** (Splunk, Sentinel, QRadar, Elastic): forward alerts, incidents, and — the differentiator — the **Justification Object + EFM** as structured events (CEF/ECS/OCSF). SENTINELX's explainability becomes searchable SIEM context.
- **SOAR** (Cortex XSOAR, Splunk SOAR, Tines): expose SENTINELX actions as SOAR-invokable steps, and let SOAR playbooks call SENTINELX for an explained recommendation. The approval workflow maps to SOAR human-in-the-loop tasks.
- Interface: `SiemConnector.emit(event)` / `SoarConnector.register_action(...)`; implementations per vendor, enabled per org.

## 2. Threat intelligence feeds (live)
- Upgrade v1's bundled ATT&CK subset to **live TAXII 2.1 / STIX 2.1** feeds (MITRE, commercial, ISAC).
- Ingest IOCs, sync technique/severity updates into `threat_techniques`, refresh the RAG corpus.
- Add CVE/CWE enrichment (map detections/assets to known vulnerabilities).
- Interface: `ThreatFeed.pull()` scheduled job → updates DB + re-indexes vector store.

## 3. Live flow capture (replaces CSV replay)
- Production `FlowSource`: a flow exporter (CICFlowMeter-style, Zeek, or NetFlow/IPFIX collector) feeds the same flow-dict interface the pipeline already expects.
- Deploy collectors at network taps/spans; stream to Kafka `flow.ingested`.
- The pipeline is unchanged — it always consumed flow dicts; only the source differs.

## 4. Real enforcement connectors (replaces SimulatedEnforcer)
| Connector | Target | Reversible action |
|---|---|---|
| FirewallConnector | Palo Alto / Fortinet / iptables / cloud SG | block/unblock IP, rate-limit |
| EDRConnector | CrowdStrike / Defender / SentinelOne | isolate/rejoin host |
| IAMConnector | AD / Okta | lock/unlock account, kill session |
| CloudConnector | AWS/GCP/Azure APIs | security-group change, quarantine |
- All implement the v1 `Enforcer` interface; still mirror every action to `firewall_rules` for audit; still store the rollback inverse.
- **Least privilege:** each connector uses scoped credentials; runs in the isolated enforcement service.
- **Dry-run mode** per connector for safe rollout (logs what it *would* do) — a natural extension of v1 safe mode.

## 5. Ticketing & workflow
- ServiceNow / Jira: auto-create an incident ticket with the Justification Object + narrative attached; sync status back. Approvals can be driven from the ticket.

## 6. Notifications
- Slack / Teams / email / PagerDuty for high-severity alerts and pending approvals. Include the EFM badge and a deep link to the action. On-call routing for Critical.

## 7. Identity (see multitenancy)
- OIDC/SAML SSO + SCIM — cross-referenced in `V3_MULTITENANCY.md`.

## 8. API for customers
- Public, versioned REST + webhooks so customers build their own automation. Rate-limited, org-scoped, key-managed. OpenAPI published.

## 9. Design rule
Every integration is a **connector behind an interface**, enabled per tenant via config. The core pipeline never imports a vendor SDK directly — it calls the interface. This keeps the research core clean and makes integrations independently testable and optional.
