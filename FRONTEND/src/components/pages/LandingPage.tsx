/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useState, useEffect } from "react";
import { 
  Shield, 
  ArrowRight, 
  BookOpen, 
  Terminal, 
  Activity, 
  FileText, 
  Zap, 
  Lock, 
  CheckCircle, 
  Server,
  Code,
  ShieldCheck,
  AlertTriangle
} from "lucide-react";
import { getBaseUrl } from "../../api";
import { TechniqueChip } from "../Tags";

interface LandingPageProps {
  onNavigate: (page: string, params?: any) => void;
}

interface PublicSummary {
  total_detections: number;
  avg_efm: number;
  actions_taken: number;
}

export function LandingPage({ onNavigate }: LandingPageProps) {
  const [stats, setStats] = useState<PublicSummary | null>(null);
  const [loadingStats, setLoadingStats] = useState<boolean>(true);
  const [statsError, setStatsError] = useState<boolean>(false);

  // Fetch public stats summary
  useEffect(() => {
    const fetchPublicStats = async () => {
      try {
        setLoadingStats(true);
        setStatsError(false);
        const baseUrl = getBaseUrl();
        const response = await fetch(`${baseUrl}/public/summary`);
        if (response.ok) {
          const data = await response.json();
          // Ensure keys are correct
          if (
            typeof data.total_detections === "number" &&
            typeof data.avg_efm === "number" &&
            typeof data.actions_taken === "number"
          ) {
            setStats({
              total_detections: data.total_detections,
              avg_efm: data.avg_efm,
              actions_taken: data.actions_taken
            });
          } else {
            setStatsError(true);
          }
        } else {
          setStatsError(true);
        }
      } catch (err) {
        console.warn("Failed to fetch public stats from API:", err);
        setStatsError(true);
      } finally {
        setLoadingStats(false);
      }
    };

    fetchPublicStats();
  }, []);

  // Smooth scroll helper
  const scrollToDemo = (e: React.MouseEvent) => {
    e.preventDefault();
    const element = document.getElementById("justification-demo-section");
    if (element) {
      element.scrollIntoView({ behavior: "smooth" });
    }
  };

  // Sample data for Hero JustificationPanel
  const heroShapEvidence = [
    { feature: "packet_rate_pps", value: "850,000", contribution: 0.42 },
    { feature: "syn_flag_ratio", value: "0.98", contribution: 0.31 },
    { feature: "entropy_src_port", value: "0.08", contribution: 0.18 },
    { feature: "duration_ms", value: "142", contribution: -0.05 },
  ];

  const heroTechnique = {
    id: "T1498.001",
    name: "Network Denial of Service: Direct Reflection DDoS",
    tactic: "Impact",
    mitigation: "Implement rate-limiting, upstream DDoS filtering, and block specific attack source IPs."
  };

  return (
    <div className="min-h-screen bg-console-bg text-console-text font-sans relative flex flex-col selection:bg-[#4C8DFF]/30 select-none md:select-text" id="landing-page">
      {/* Background Grid Pattern */}
      <div className="absolute inset-0 bg-[radial-gradient(#1e2b3c_1px,transparent_1px)] [background-size:16px_16px] opacity-15 pointer-events-none"></div>

      {/* 1. Top Bar */}
      <nav className="bg-console-panel border-b border-console-border h-16 flex items-center justify-between px-4 sm:px-8 relative z-30" id="landing-nav">
        <div className="flex items-center gap-2">
          <div className="p-1.5 bg-console-accent-dim border border-console-border rounded-md text-console-accent">
            <Shield className="w-5 h-5" />
          </div>
          <span className="font-display font-extrabold text-sm tracking-widest uppercase text-console-text">
            SENTINEL<span className="text-console-accent">X</span>
          </span>
        </div>

        <div className="flex items-center gap-6">
          <a
            href="https://drive.google.com/file/d/1TKY0l_ODkE7LNzj_vsOLRrsZxQkdmUM2/view?usp=sharing"
            target="_blank"
            referrerPolicy="no-referrer"
            className="text-xs font-mono font-medium text-console-muted hover:text-console-text uppercase tracking-wider transition-colors flex items-center gap-1.5"
            id="nav-paper-link"
          >
            <BookOpen className="w-4 h-4" />
            <span className="hidden sm:inline">Research Paper</span>
          </a>
          <button 
            onClick={() => onNavigate("Login")}
            className="px-4 py-2 bg-console-accent-dim hover:bg-console-accent-dim/80 border border-console-accent text-xs font-mono font-bold uppercase tracking-wider text-console-accent rounded transition-all cursor-pointer"
            id="nav-launch-btn"
          >
            Launch Console
          </button>
        </div>
      </nav>

      {/* 2. Hero Section */}
      <header className="relative z-20 max-w-7xl mx-auto px-4 sm:px-8 pt-8 pb-16 md:pt-12 md:pb-24 grid grid-cols-1 lg:grid-cols-12 gap-12 items-start flex-1" id="landing-hero">
        <div className="lg:col-span-7 space-y-6 lg:pt-7">
          <div className="text-[10px] uppercase font-mono text-console-accent tracking-widest flex items-center gap-1.5" id="hero-tagline-indicator">
            <Activity className="w-3.5 h-3.5 text-console-accent animate-pulse" />
            <span>EXPLAINABLE SECURITY COGNITION (XSC)</span>
          </div>
          <h1 className="font-display font-extrabold text-3xl sm:text-4xl md:text-5xl leading-[1.1] text-console-text tracking-tight">
            Intrusion detection that explains its defense — and <span className="text-console-accent">proves</span> the explanation is honest.
          </h1>
          <p className="text-sm sm:text-base text-console-muted leading-relaxed max-w-2xl">
            SENTINELX detects network intrusions, then justifies every automated response with evidence-linked, human-readable reasoning — and scores each explanation for faithfulness so analysts know when to trust it.
          </p>

          <div className="flex flex-wrap items-center gap-4 pt-2">
            <button
              onClick={() => onNavigate("Login")}
              className="px-6 py-3 bg-console-accent hover:opacity-90 text-white font-mono text-xs font-bold uppercase tracking-wider rounded flex items-center gap-2 transition-all cursor-pointer shadow-lg shadow-console-accent/10"
              id="hero-launch-btn"
            >
              Launch Console
              <ArrowRight className="w-4 h-4" />
            </button>
            <a
              href="#justification-demo-section"
              onClick={scrollToDemo}
              className="px-6 py-3 bg-console-panel hover:bg-console-border border border-console-border text-console-text font-mono text-xs font-bold uppercase tracking-wider rounded transition-all flex items-center gap-2"
              id="hero-demo-btn"
            >
              See how it works
            </a>
          </div>

          {/* Optional Live Stats Strip */}
          {!statsError && (
            <div className="pt-6 border-t border-console-border max-w-xl">
              {loadingStats ? (
                <div className="flex items-center gap-6 animate-pulse" id="stats-loading-skeleton">
                  {[1, 2, 3].map((i) => (
                    <div key={i} className="space-y-2">
                      <div className="h-3 w-20 bg-console-border rounded"></div>
                      <div className="h-6 w-24 bg-console-border rounded"></div>
                    </div>
                  ))}
                </div>
              ) : stats ? (
                <div className="grid grid-cols-3 gap-6 font-mono" id="stats-strip">
                  <div className="space-y-1">
                    <span className="text-[10px] text-console-muted uppercase tracking-wider block">Total Detections</span>
                    <span className="text-xl sm:text-2xl font-extrabold text-console-text">
                      {stats.total_detections.toLocaleString()}
                    </span>
                  </div>
                  <div className="space-y-1">
                    <span className="text-[10px] text-console-muted uppercase tracking-wider block">Average EFM</span>
                    <span className="text-xl sm:text-2xl font-extrabold text-console-positive">
                      {stats.avg_efm.toFixed(3)}
                    </span>
                  </div>
                  <div className="space-y-1">
                    <span className="text-[10px] text-console-muted uppercase tracking-wider block">Actions Taken</span>
                    <span className="text-xl sm:text-2xl font-extrabold text-console-accent">
                      {stats.actions_taken.toLocaleString()}
                    </span>
                  </div>
                </div>
              ) : null}
            </div>
          )}
        </div>

        {/* Hero Visual: static illustrative example (the real, interactive
            Justification Panel lives behind login at Alerts/Actions — it
            fetches live data by alert ID, so it can't run on this
            unauthenticated page). */}
        <div className="lg:col-span-5 w-full xl:pl-4" id="justification-demo-section">
          <div className="transform lg:scale-[0.98] xl:scale-100 origin-top-right transition-all">
            <div className="text-[10px] uppercase font-mono text-console-muted tracking-widest mb-3 flex items-center justify-between">
              <div className="flex items-center gap-1.5">
                <Terminal className="w-3.5 h-3.5 text-console-accent animate-pulse" />
                <span>ILLUSTRATIVE EXAMPLE OUTPUT</span>
              </div>
              <span className="text-[9px] text-console-muted/60 lowercase font-mono">log in to see live data</span>
            </div>
            <div className="bg-console-panel border border-console-border rounded-md shadow-lg overflow-hidden p-4 space-y-4" id="hero-justification-static">
              <div className="flex items-center justify-between">
                <span className="font-display font-bold text-sm uppercase tracking-wider text-console-text">{heroTechnique.name.split(":")[0]}</span>
                <span className="font-mono text-xs px-2 py-0.5 rounded bg-console-bg text-console-text border border-console-border">198.51.100.42</span>
              </div>
              <p className="font-sans text-xs text-console-text leading-relaxed p-3 bg-console-input-bg border border-console-border rounded">
                Anomalous surge in inbound UDP packets to destination port 80, characterized by a near-zero source port entropy and a high overall volume (850k PPS), suggesting a direct reflection denial of service attack.
              </p>
              <div className="space-y-1.5">
                {heroShapEvidence.map((f) => (
                  <div key={f.feature} className="flex items-center justify-between text-xs font-mono">
                    <span className="text-console-muted truncate">{f.feature}</span>
                    <span className={f.contribution >= 0 ? "text-[#4C8DFF] font-bold" : "text-[#3FB950] font-bold"}>
                      {f.contribution >= 0 ? "+" : ""}
                      {f.contribution.toFixed(2)}
                    </span>
                  </div>
                ))}
              </div>
              <div className="flex items-center justify-between border-t border-console-border pt-3">
                <TechniqueChip id={heroTechnique.id} name={heroTechnique.name} tactic={heroTechnique.tactic} />
                <span className="font-mono text-xs px-2 py-1 rounded bg-emerald-500/10 border border-console-positive/30 text-console-positive font-bold">EFM 0.91</span>
              </div>
            </div>
          </div>
        </div>
      </header>

      {/* 3. The Three Contributions */}
      <section className="bg-console-panel border-y border-console-border py-16 relative z-20" id="landing-contributions">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 space-y-10">
          <div className="space-y-2 max-w-3xl">
            <span className="font-mono text-xs text-console-accent uppercase tracking-widest font-bold">CORE ACADEMIC ADVANCEMENTS</span>
            <h2 className="font-display font-extrabold text-2xl sm:text-3xl text-console-text">
              Engineered for absolute trust, accountability, and safety.
            </h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
            {/* C1 Explainable Prevention */}
            <div className="bg-console-bg border border-console-border rounded-lg p-6 space-y-4 hover:border-console-accent/40 transition-all flex flex-col justify-between" id="contribution-c1">
              <div className="space-y-4">
                <div className="p-3 bg-console-accent-dim text-console-accent border border-console-border rounded-md inline-block">
                  <ShieldCheck className="w-6 h-6" />
                </div>
                <h3 className="font-display font-bold text-lg text-console-text">C1 — Explainable Prevention</h3>
                <p className="text-xs sm:text-sm text-console-muted leading-relaxed">
                  Most systems explain why an alert fired. SENTINELX explains why the blocking/mitigation action was taken — every action carries an auditable Justification Object and one-click rollback.
                </p>
              </div>
            </div>

            {/* C2 Grounded natural-language explanations */}
            <div className="bg-console-bg border border-console-border rounded-lg p-6 space-y-4 hover:border-console-accent/40 transition-all flex flex-col justify-between" id="contribution-c2">
              <div className="space-y-4">
                <div className="p-3 bg-console-accent-dim text-console-accent border border-console-border rounded-md inline-block">
                  <Terminal className="w-6 h-6" />
                </div>
                <h3 className="font-display font-bold text-lg text-console-text">C2 — Grounded Explanations</h3>
                <p className="text-xs sm:text-sm text-console-muted leading-relaxed">
                  Feature attributions become analyst-ready narratives, grounded strictly in the model's evidence and MITRE ATT&CK context — the language model may only speak from what the model actually used.
                </p>
              </div>
            </div>

            {/* C3 Explanation Faithfulness Metric (EFM) */}
            <div className="bg-console-bg border border-console-border rounded-lg p-6 space-y-4 hover:border-console-accent/40 transition-all flex flex-col justify-between" id="contribution-c3">
              <div className="space-y-4">
                <div className="p-3 bg-console-accent-dim text-console-accent border border-console-border rounded-md inline-block">
                  <Activity className="w-6 h-6" />
                </div>
                <h3 className="font-display font-bold text-lg text-console-text">C3 — Explanation Faithfulness</h3>
                <p className="text-xs sm:text-sm text-console-muted leading-relaxed">
                  A quantitative score certifying that the narrative reflects the model's real reasoning. Low-faithfulness explanations are flagged and force human approval.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 4. How It Works (4-Step Strip) */}
      <section className="py-16 relative z-20 max-w-7xl mx-auto px-4 sm:px-8 space-y-10" id="landing-how-it-works">
        <div className="space-y-2">
          <span className="font-mono text-xs text-console-accent uppercase tracking-widest font-bold">PIPELINE ARCHITECTURE</span>
          <h2 className="font-display font-extrabold text-2xl sm:text-3xl text-console-text">
            Four steps from ingestion to mitigation.
          </h2>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
          {/* Step 1 */}
          <div className="bg-console-panel border border-console-border rounded p-5 relative overflow-hidden" id="step-1">
            <div className="absolute top-3 right-4 font-mono font-extrabold text-3xl text-console-muted/10">01</div>
            <div className="space-y-3">
              <span className="px-2 py-0.5 text-[9px] font-mono font-bold uppercase rounded bg-console-accent-dim text-console-accent border border-console-accent/10">
                Detect
              </span>
              <h4 className="font-display font-bold text-sm text-console-text uppercase">Packet Ingestion</h4>
              <p className="text-xs text-console-muted leading-relaxed">
                Volumetric packets and system calls are monitored in real-time, matching patterns using ML neural classifies.
              </p>
            </div>
          </div>

          {/* Step 2 */}
          <div className="bg-console-panel border border-console-border rounded p-5 relative overflow-hidden" id="step-2">
            <div className="absolute top-3 right-4 font-mono font-extrabold text-3xl text-console-muted/10">02</div>
            <div className="space-y-3">
              <span className="px-2 py-0.5 text-[9px] font-mono font-bold uppercase rounded bg-amber-50 dark:bg-amber-950/30 text-amber-700 dark:text-console-warning border border-amber-200 dark:border-amber-900/30">
                Explain
              </span>
              <h4 className="font-display font-bold text-sm text-console-text uppercase">Neural Attribution</h4>
              <p className="text-xs text-console-muted leading-relaxed">
                Attribution engines calculate SHAP/LIME value weights, mapping model outputs back to raw input features.
              </p>
            </div>
          </div>

          {/* Step 3 */}
          <div className="bg-console-panel border border-console-border rounded p-5 relative overflow-hidden" id="step-3">
            <div className="absolute top-3 right-4 font-mono font-extrabold text-3xl text-console-muted/10">03</div>
            <div className="space-y-3">
              <span className="px-2 py-0.5 text-[9px] font-mono font-bold uppercase rounded bg-violet-50 dark:bg-violet-950/30 text-violet-700 dark:text-violet-400 border border-violet-200 dark:border-violet-900/30">
                Justify & Act
              </span>
              <h4 className="font-display font-bold text-sm text-console-text uppercase">Policy Dispatch</h4>
              <p className="text-xs text-console-muted leading-relaxed">
                Stages target mitigation responses instantly backed by a complete auditable justification bundle.
              </p>
            </div>
          </div>

          {/* Step 4 */}
          <div className="bg-console-panel border border-console-border rounded p-5 relative overflow-hidden" id="step-4">
            <div className="absolute top-3 right-4 font-mono font-extrabold text-3xl text-console-muted/10">04</div>
            <div className="space-y-3">
              <span className="px-2 py-0.5 text-[9px] font-mono font-bold uppercase rounded bg-emerald-50 dark:bg-emerald-950/30 text-emerald-700 dark:text-console-positive border border-emerald-200 dark:border-emerald-900/30">
                Certify
              </span>
              <h4 className="font-display font-bold text-sm text-console-text uppercase">EFM Measurement</h4>
              <p className="text-xs text-console-muted leading-relaxed">
                Measures natural language consistency against math values, identifying hallucinations and certifying faith.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* 5. Honest Scope Band */}
      <section className="bg-console-accent-dim border-y border-console-border py-4 relative z-20" id="landing-scope-band">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 text-center">
          <p className="text-[11px] sm:text-xs font-mono text-console-accent tracking-wide flex items-center justify-center gap-1.5 flex-wrap">
            <Code className="w-4 h-4 shrink-0" />
            <span>Academic research platform (final-year project + IEEE submission). Runs fully locally with no data leaving the machine.</span>
          </p>
        </div>
      </section>

      {/* 6. Footer */}
      <footer className="bg-console-panel border-t border-console-border py-12 relative z-20 mt-auto" id="landing-footer">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 flex flex-col md:flex-row items-center justify-between gap-6 text-xs text-console-muted">
          <div className="space-y-1 text-center md:text-left">
            <p className="font-mono font-bold text-console-text">SENTINELX Security Analytics Console</p>
            <p className="text-[11px]">Academic Year 2026. David, Elena, Sarah, Alex & David Admin.</p>
          </div>

          <div className="flex flex-wrap items-center justify-center gap-6 font-mono">
            <a href="https://github.com/manishcse2006/sentinelx" target="_blank" referrerPolicy="no-referrer" className="hover:text-console-text transition-colors">README</a>
            <a href="https://drive.google.com/file/d/1TKY0l_ODkE7LNzj_vsOLRrsZxQkdmUM2/view?usp=sharing" target="_blank" referrerPolicy="no-referrer" className="hover:text-console-text transition-colors">Paper PDF</a>
            <a href="https://github.com/manishcse2006/sentinelx" target="_blank" referrerPolicy="no-referrer" className="hover:text-console-text transition-colors">Repository</a>
          </div>

          <button
            onClick={() => onNavigate("Login")}
            className="px-4 py-1.5 bg-console-accent-dim hover:bg-console-accent-dim/80 border border-console-accent text-[11px] font-mono font-bold uppercase tracking-wider text-console-accent rounded transition-all cursor-pointer"
            id="footer-launch-btn"
          >
            Launch Console
          </button>
        </div>
      </footer>
    </div>
  );
}
