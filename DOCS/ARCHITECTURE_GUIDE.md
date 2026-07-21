# SENTINELX — Architecture Explained (Beginner Guide)

This guide explains the three architecture diagrams in plain English. No prior knowledge needed. Read each version next to its picture and follow the numbers.

---

## The whole idea in one sentence

SENTINELX is like a smart security guard for a computer network: it spots intruders, **explains its thinking in plain words**, **checks whether that explanation can be trusted**, and only then acts — either stopping the threat by itself or asking a human first.

Most security tools stop at "alert: attack detected." SENTINELX goes further: it explains *why it acted*, and it *measures how honest that explanation is*. Those two things are what make it new.

---

# v1 — How the Application Works

*(diagram: `SENTINELX_v1_app.png`)*

A network connection enters at the top and comes out the bottom as a trustworthy, justified decision. Follow the 8 numbered steps down the middle.

1. **Ingest** — The system reads network traffic. For the project we *replay* recorded traffic from a public dataset (like playing back a recording), so no real network is ever attacked. Safe and repeatable.
2. **Detect** — Two machine-learning models (XGBoost and a small neural network) look at each connection and decide: *normal* or *attack*, and which kind (for example a denial-of-service flood or a password brute-force).
3. **Explain** — For every decision, two well-known tools, **SHAP** and **LIME**, reveal *which features* made the model decide that way (for example, an unusually high number of connections). This turns a "black box" into something you can inspect.
4. **Risk** — The system rolls three things into one **risk score** (Low / Medium / High / Critical): how sure the model is, how dangerous the attack type is, and how important the target is.
5. **XPE — Explainable Prevention Engine (Contribution C1)** — This picks the response (block the address, slow it down, isolate the machine…) and writes a **Justification Object**: *what* it is doing, *why*, the *evidence*, and *how to undo it*. This is the first new idea: the prevention decision itself is no longer a black box. (See the orange "Justification Object" card on the right of the diagram.)
6. **Narrate — Grounded explanation (Contribution C2)** — A language model turns the technical evidence into a short, plain-English story an analyst can actually read. It is only allowed to use the real evidence plus trusted **MITRE ATT&CK** knowledge, so it cannot make things up.
7. **EFM — Explanation Faithfulness Metric (Contribution C3)** — This scores whether that story genuinely matches the model's real reasoning. If the story looks convincing but does not match the evidence, it gets **flagged**. This is the second new idea: measuring the *honesty* of an explanation.
8. **Decide** — If both the model's confidence and the faithfulness score are high, SENTINELX **acts automatically** (and can always roll the action back). If anything looks shaky, it **pauses and asks a human**. Every step is shown live on the dashboard and written to an unchangeable **audit log**.

**Around the edges:**
- **Client (left):** the SOC analyst watches everything on a web dashboard and approves actions.
- **AI Services (right, pluggable):** the language model and threat-knowledge search. You can run a small model **locally for free**, or plug in a paid API for higher quality — the rest of the system doesn't change.
- **Data & Models / Enforcement (right, pluggable):** where models and records are stored, and the "firewall" that carries out actions. For the project the firewall is **simulated**, so it is completely safe.

**One-line takeaway:** detect → explain → justify → check honesty → act or ask. That full loop is the project.

---

# v2 — Optional Research Add-ons

*(diagram: `SENTINELX_v2_research.png`)*

v2 is a **menu of optional experiments**. The v1 pipeline in the middle **never changes**. Each add-on clips onto *exactly one step* and asks one new research question. You choose **one path** depending on your goal — you do **not** build all six.

- **W6 · Cross-Dataset** *(hooks step 2, Detect)* — Does the system still work on other public datasets (UNSW-NB15, CIC-IoT, ADFA)? Proves it isn't secretly tuned to just one.
- **W1 · Adversarial XAI** *(hooks step 3, Explain)* — Can a clever attacker fool the *explanation* itself, not just the detector? Tests how robust the honesty is.
- **W3 · Counterfactual** *(hooks step 5, XPE)* — Shows "this would have been treated as safe if this one feature were lower" — turning an explanation into concrete advice.
- **W2 · Multi-Agent SOC** *(hooks step 6, Narrate)* — Use several cooperating AI agents to write the narrative. Does teamwork make it more faithful than a single model?
- **W4 · EFM Validation** *(hooks step 7, EFM)* — Do real humans agree with the EFM score? This is how you *prove* the new metric actually means something.
- **W5 · Explainable RL** *(hooks step 8, Decide)* — Let the system *learn* better response policies over time, while still explaining each choice.

**Which path to pick:**
- *Strengthen the main paper* → do W4, then W6, then W3.
- *Write a second paper on security* → do W1 (add W6 for breadth).
- *Write a second paper on autonomy* → do W5 (add W6 for breadth).

**One-line takeaway:** v1 is the finished product; v2 is a shelf of optional experiments you draw from only if you want to go deeper.

---

# v3 — Production Deployment

*(diagram: `SENTINELX_v3_production.png`)*

v3 is **how you would run the exact same system for a whole company**, for many users at once. There is **no new research here** — it is only packaging and scaling. Traffic flows top to bottom.

1. **Users / Gateway** — People log in through a secure gateway (single sign-on, encryption). It decides which company (tenant) each request belongs to.
2. **Kubernetes Cluster** — The gateway sends work into a cluster. Think of it as **many copies of the v1 services** (Detection, Explanation, Narration, Enforcement) running in containers, so the system can handle heavy load and never goes down.
3. **Event Bus (Kafka)** — The services talk to each other through a durable message pipe, so nothing is lost and the whole history can be replayed later.
4. **Data Plane** — Everything is stored in managed, backed-up databases, including a tamper-proof (WORM) audit trail.
5. **Enterprise Integrations** — A company's existing tools — SIEM/SOAR, live threat feeds, real firewalls, ticketing, chat notifications — plug in through the **same interfaces from v1**. They are connectors, not rewrites, which is why moving from laptop to company scale does not mean rebuilding.

**Footer (cross-cutting):** company-wide concerns — keeping tenants separated, keeping secrets safe, monitoring health, and rolling out carefully: first **watch-only**, then **assisted**, then fully **automatic**.

**One-line takeaway:** same brain as v1, just wrapped in the plumbing a real company needs.

---

## How the three fit together

- **v1** is what you build, demo, and publish. *(Do this first and finish it.)*
- **v2** is optional research depth you add only if you want more papers.
- **v3** is optional engineering you add only if it becomes a real product.

The clever part: because v1 was built with **pluggable interfaces** (swap the model, the firewall, the database by changing one setting), moving to v2 or v3 does **not** mean starting over.
