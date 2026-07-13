# SENTINELX — Threat Intelligence Documentation

> Document 10. Kept lightweight and local. Its main job is to (a) give each attack class a real ATT&CK technique + severity, and (b) provide the RAG corpus that grounds the LLM narrative (C2).

---

## 1. What we actually use (and why not the whole STIX/TAXII stack)
For a local FYP that must ship, we use a **bundled, offline ATT&CK subset** rather than live TAXII feeds. Live threat-intel plumbing is impressive on paper but adds network dependencies, keys, and failure modes that don't advance your novelty. State this clearly; add live feeds as future work.

## 2. Class → ATT&CK mapping (the bridge from detection to intel)
| Detection class | ATT&CK technique | Tactic | Default severity |
|---|---|---|---|
| DoS-Hulk / GoldenEye / slowloris | T1498 Network Denial of Service | Impact | 0.8 (High) |
| FTP-Patator / SSH-Patator | T1110 Brute Force | Credential Access | 0.7 (High) |
| PortScan | T1046 Network Service Discovery | Discovery | 0.5 (Medium) |
| BENIGN | — | — | 0 |

This mapping does three jobs: sets alert **severity** (your abstract's Low/Med/High/Critical), names the **technique** in the Justification Object, and selects the **RAG document** for narration.

## 3. Threat knowledge base (RAG corpus)
- `threat_techniques` table seeded from a bundled `attack_subset.json` (id, name, tactic, severity, description, mitigation).
- Indexed in Chroma with local embeddings (`all-MiniLM-L6-v2`).
- Retrieval for narration: exact technique-ID match + top-3 semantic neighbors (for related context/mitigations).

## 4. IOC handling
- Extract simple IOCs from the flow (src IP, dst port). Store on the alert/justification.
- Optional local IOC allow/deny lists (admin-managed).
- Sigma/YARA: out of scope for v1 detection (we detect via ML, not signatures), but you may include a **Sigma-style rule export** of a detected pattern as a nice bonus (turns an ML detection into a shareable rule) — optional, strengthens "enterprise" story.

## 5. Correlation with intel
- Technique severity feeds the risk score.
- Mitigation text from ATT&CK is offered to the analyst alongside the recommended action ("recommended mitigation per ATT&CK: …").

## 6. How this supports the paper
- Grounds the NL layer in an authoritative source (not the LLM's memory) → central to C2's faithfulness claim.
- Provides the `claimed_techniques` ground truth for EFM's technique agreement.
- Gives real, citable technique IDs in your figures (reviewers like ATT&CK grounding).

## 7. Future work (name in paper)
Live TAXII/STIX feeds, CVE/CWE enrichment, automated Sigma generation, threat knowledge graph (Neo4j) for multi-hop correlation.
