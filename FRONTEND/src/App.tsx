/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useState, useEffect } from "react";
import { api, User, WSEvent } from "./api";
import { LoginPage } from "./components/pages/LoginPage";
import { LandingPage } from "./components/pages/LandingPage";
import { Dashboard } from "./components/pages/Dashboard";
import { Alerts } from "./components/pages/Alerts";
import { Incidents } from "./components/pages/Incidents";
import { Actions } from "./components/pages/Actions";
import { Explanations } from "./components/pages/Explanations";
import { PoliciesPage } from "./components/pages/PoliciesPage";
import { AdminPage } from "./components/pages/AdminPage";
import { ExperimentsPage } from "./components/pages/ExperimentsPage";
import { AuditPage } from "./components/pages/AuditPage";
import { AdversarialLab } from "./components/pages/AdversarialLab";

import { LiveDot, SafeModeIndicator } from "./components/StatusIndicator";

import { 
  Shield, 
  Terminal, 
  LayoutDashboard, 
  AlertTriangle, 
  Layers, 
  PlayCircle, 
  ShieldCheck, 
  BookOpen, 
  Users, 
  FileLock2, 
  LogOut, 
  Menu, 
  X,
  Cpu,
  Bookmark,
  Sun,
  Moon,
  FlaskConical
} from "lucide-react";

export default function App() {
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [activePage, setActivePage] = useState<string>(() => {
    const user = api.getCurrentUser();
    if (user) {
      return "Dashboard";
    }
    const path = window.location.pathname;
    if (path === "/login") {
      return "Login";
    }
    return "Landing";
  });
  const [pageParams, setPageParams] = useState<any>(null);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [safeModeActive, setSafeModeActive] = useState(false);
  const [wsStatus, setWsStatus] = useState<"connecting" | "connected" | "disconnected">("disconnected");
  const [streamEvent, setStreamEvent] = useState<WSEvent | null>(null);
  const [modelChip, setModelChip] = useState<string>("");
  const [theme, setTheme] = useState<"light" | "dark" | string>(() => {
    const saved = localStorage.getItem("sentinelx-theme");
    return saved || "dark";
  });

  // Hydrate currentUser from localStorage once on mount. Deliberately NOT
  // re-run on [currentUser] — api.getCurrentUser() does a fresh JSON.parse
  // every call, so a new (but content-identical) object reference would
  // re-trigger this effect every render: an infinite effect -> setState ->
  // re-render -> effect loop that also tears down/reopens the WS connection
  // below on every cycle (which is why it never got past "connecting").
  useEffect(() => {
    const user = api.getCurrentUser();
    if (user) setCurrentUser(user);
  }, []);

  // Sync Safe Mode state (no push event exists for it, so it's polled —
  // real value from GET /admin/safe-mode, not assumed). Gated on
  // currentUser: /admin/safe-mode requires auth, and this component mounts
  // once for the whole session (including the pre-login landing/login
  // screens), so polling unconditionally would 401 until login completes.
  useEffect(() => {
    if (!currentUser) return;
    const syncSafeMode = async () => {
      try {
        setSafeModeActive(await api.getSafeMode());
      } catch {
        // Non-fatal: the indicator just won't update this tick.
      }
    };
    syncSafeMode();
    const interval = setInterval(syncSafeMode, 3000);
    return () => clearInterval(interval);
  }, [currentUser]);

  // Real backend/model info for the header chip (BACKEND.md §4 GET /version).
  useEffect(() => {
    api
      .getVersion()
      .then((v) => setModelChip(v.llm_model ? `${v.llm_provider}: ${v.llm_model}` : v.llm_provider))
      .catch(() => setModelChip(""));
  }, []);

  // Single global WS /stream connection (FRONTEND_UI.md §2: the live dot is
  // in the top bar, not page-scoped) — pages that want live events read
  // `streamEvent` (bumped on every message) rather than each opening their
  // own socket.
  useEffect(() => {
    if (!currentUser) {
      setWsStatus("disconnected");
      return;
    }
    const unsubscribe = api.subscribeStream(
      (event) => setStreamEvent(event),
      (status) => setWsStatus(status)
    );
    return unsubscribe;
  }, [currentUser]);

  // Sync theme to document body
  useEffect(() => {
    const root = window.document.documentElement;
    if (theme === "dark") {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
    localStorage.setItem("sentinelx-theme", theme);
  }, [theme]);

  // Sync page based on current URL / auth state
  useEffect(() => {
    const handlePopState = () => {
      const user = api.getCurrentUser();
      const path = window.location.pathname;
      if (user) {
        if (path === "/" || path === "/login") {
          setActivePage("Dashboard");
        } else {
          const pageMap: Record<string, string> = {
            "/dashboard": "Dashboard",
            "/alerts": "Alerts",
            "/incidents": "Incidents",
            "/actions": "Actions & Approvals",
            "/explanations": "Explanations",
            "/policies": "Policies",
            "/admin": "Admin",
            "/experiments": "Experiments",
            "/adversarial-lab": "Adversarial Lab",
            "/audit": "Audit"
          };
          if (pageMap[path]) {
            setActivePage(pageMap[path]);
          }
        }
      } else {
        if (path === "/login") {
          setActivePage("Login");
        } else {
          setActivePage("Landing");
        }
      }
    };
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, [currentUser]);

  // If an authenticated user visits "/" or "/login", redirect them to "/dashboard"
  useEffect(() => {
    if (currentUser) {
      const path = window.location.pathname;
      if (activePage === "Landing" || activePage === "Login" || path === "/" || path === "/login") {
        handleNavigate("Dashboard");
      }
    }
  }, [currentUser, activePage]);

  const handleLoginSuccess = (user: User) => {
    setCurrentUser(user);
    handleNavigate("Dashboard");
  };

  const handleLogout = () => {
    api.logout();
    setCurrentUser(null);
    setPageParams(null);
    handleNavigate("Landing");
  };

  const handleNavigate = (page: string, params: any = null) => {
    setActivePage(page);
    setPageParams(params);
    setMobileMenuOpen(false);

    // Update browser history/URL path cleanly
    if (page === "Landing") {
      window.history.pushState({}, "", "/");
    } else if (page === "Login") {
      window.history.pushState({}, "", "/login");
    } else if (currentUser || api.getCurrentUser()) {
      const urlMap: Record<string, string> = {
        "Dashboard": "/dashboard",
        "Alerts": "/alerts",
        "Incidents": "/incidents",
        "Actions & Approvals": "/actions",
        "Explanations": "/explanations",
        "Policies": "/policies",
        "Admin": "/admin",
        "Experiments": "/experiments",
        "Adversarial Lab": "/adversarial-lab",
        "Audit": "/audit"
      };
      if (urlMap[page]) {
        window.history.pushState({}, "", urlMap[page]);
      }
    }
  };

  // Restricts left sidebar items based on UserRole rules:
  // - Admin sees Dashboard, Alerts, Incidents, Actions, Explanations, Policies, Admin, Audit.
  // - Researcher sees Dashboard, Alerts, Incidents, Actions, Explanations, Policies, Experiments, Adversarial Lab, Audit.
  // - Analyst/Viewer sees Dashboard, Alerts, Incidents, Actions, Explanations, Policies, Audit. (Experiments/Admin/Adversarial Lab hidden!)
  const checkRoleAccess = (page: string): boolean => {
    if (!currentUser) return false;
    const role = currentUser.role;

    if (page === "Admin" && role !== "admin") return false;
    if (page === "Experiments" && role !== "researcher") return false;
    // v2 W1: same researcher-only gate as Experiments — /v2/adversarial/*
    // and /v2/defense/* are researcher(+admin)-gated server-side too.
    if (page === "Adversarial Lab" && role !== "researcher") return false;
    return true;
  };

  if (!currentUser) {
    if (activePage === "Landing") {
      return <LandingPage onNavigate={handleNavigate} />;
    }
    return <LoginPage onLoginSuccess={handleLoginSuccess} onNavigate={handleNavigate} />;
  }

  // Navigation schema
  const sidebarItems = [
    { name: "Dashboard", icon: LayoutDashboard },
    { name: "Alerts", icon: AlertTriangle },
    { name: "Incidents", icon: Layers },
    { name: "Actions & Approvals", icon: ShieldCheck },
    { name: "Explanations", icon: BookOpen },
    { name: "Policies", icon: Bookmark },
    { name: "Admin", icon: Users, restriction: true },
    { name: "Experiments", icon: PlayCircle, restriction: true },
    { name: "Adversarial Lab", icon: FlaskConical, restriction: true },
    { name: "Audit", icon: FileLock2 }
  ];

  return (
    <div className="min-h-screen bg-console-bg text-console-text flex flex-col font-sans relative overflow-hidden selection:bg-[#4C8DFF]/30 select-none md:select-text">
      
      {/* Dynamic Background Mesh Grid */}
      <div className="absolute inset-0 bg-[radial-gradient(#1e2b3c_1px,transparent_1px)] [background-size:16px_16px] opacity-15 pointer-events-none"></div>

      {/* 1. Global Header Context Bar */}
      <header className="bg-console-panel border-b border-[#253346] h-14 flex items-center justify-between px-4 sm:px-6 relative z-30" id="global-header">
        <div className="flex items-center gap-3">
          {/* Mobile Hamburg menu */}
          <button 
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            className="p-1.5 rounded bg-[#0F1620] border border-[#253346] md:hidden text-console-muted hover:text-console-text transition-colors"
            aria-label="Toggle navigation drawer"
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>

          {/* Logo */}
          <div className="flex items-center gap-2 cursor-pointer" onClick={() => handleNavigate("Dashboard")}>
            <div className="p-1.5 bg-[#121a25] border border-[#253346] rounded-md text-[#4C8DFF]">
              <Shield className="w-5 h-5" />
            </div>
            <span className="font-display font-extrabold text-sm tracking-widest uppercase text-console-text">
              SENTINEL<span className="text-[#4C8DFF]">X</span>
            </span>
          </div>
        </div>

        {/* Global Telemetry context row */}
        <div className="flex items-center gap-2 sm:gap-4">
          <LiveDot connected={wsStatus === "connected"} />

          <div className="hidden sm:block">
            <SafeModeIndicator active={safeModeActive} />
          </div>

          {/* Model Chip — real backend/provider info (GET /version) */}
          {modelChip && (
            <div className="hidden lg:flex items-center gap-1 px-2.5 py-1 rounded bg-[#131b26] border border-[#253346] text-console-muted">
              <Cpu className="w-3.5 h-3.5 text-[#4C8DFF]" />
              <span className="font-mono text-[10px] tracking-wider font-bold uppercase">{modelChip}</span>
            </div>
          )}

          {/* Theme Switcher Button */}
          <button
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
            className="p-1.5 rounded bg-[#131b26] hover:bg-[#1a2534] border border-[#253346] text-console-muted hover:text-console-text transition-all cursor-pointer flex items-center justify-center"
            title={theme === "dark" ? "Switch to daylight mode" : "Switch to midnight mode"}
            id="global-theme-toggle-button"
          >
            {theme === "dark" ? (
              <Sun className="w-4 h-4 text-amber-400" />
            ) : (
              <Moon className="w-4 h-4 text-cyan-500" />
            )}
          </button>

          {/* Operator dropdown & logout profile */}
          <div className="flex items-center gap-2 pl-3 border-l border-[#253346]">
            <div className="flex flex-col text-right hidden sm:block">
              <span className="font-sans text-xs font-bold text-[#E6EDF3] leading-none">{currentUser.email}</span>
              <span className="font-mono text-[9px] text-[#4C8DFF] uppercase tracking-wider mt-0.5 leading-none block">
                {currentUser.role}
              </span>
            </div>
            
            <button
              onClick={handleLogout}
              className="p-1.5 rounded bg-[#0F1620] hover:bg-[#2c1718] border border-[#253346] hover:border-console-critical text-console-muted hover:text-console-critical transition-all"
              title="Close secure operator session"
              id="global-logout-button"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </header>

      {/* 2. Primary Body Layout (Sidebar + Router) */}
      <div className="flex grow relative z-20 h-[calc(100vh-56px)]">
        
        {/* Left Navigation rail (Persistent Desktop) */}
        <aside className="w-64 bg-console-panel border-r border-console-border shrink-0 hidden md:flex flex-col justify-between" id="desktop-sidebar">
          <nav className="p-4 space-y-1 overflow-y-auto">
            <span className="font-mono text-[9px] text-console-muted font-bold block uppercase tracking-widest pl-2 mb-3">
              NAVIGATION CHANNELS
            </span>
            {sidebarItems.map(item => {
              const isPermitted = checkRoleAccess(item.name);
              if (!isPermitted) return null;
              
              const IconComp = item.icon;
              const isActive = activePage === item.name;

              return (
                <button
                  key={item.name}
                  onClick={() => handleNavigate(item.name)}
                  className={`w-full flex items-center gap-3 px-3 py-2 rounded text-xs font-sans font-medium uppercase tracking-wide transition-all text-left ${
                    isActive 
                      ? "bg-console-accent-dim text-console-text border-l-2 border-l-console-accent font-semibold" 
                      : "text-console-muted hover:text-console-text hover:bg-console-border/40"
                  }`}
                  id={`nav-item-desktop-${item.name.replace(/\s+/g, "-")}`}
                >
                  <IconComp className={`w-4 h-4 ${isActive ? "text-console-accent" : "text-console-muted"}`} />
                  <span>{item.name}</span>
                </button>
              );
            })}
          </nav>
          
          {/* Footer security tag */}
          <div className="p-4 border-t border-console-border bg-console-bg/40 text-center">
            <span className="font-mono text-[9px] text-console-muted uppercase block">
              SECURE RAIL SEC_LEVEL_3
            </span>
          </div>
        </aside>

        {/* Sliding Navigation Drawer (Mobile) */}
        {mobileMenuOpen && (
          <div 
            className="fixed inset-0 z-40 md:hidden bg-black/60 backdrop-blur-xs flex"
            onClick={() => setMobileMenuOpen(false)}
            id="mobile-sidebar-overlay"
          >
            <div 
              className="w-64 bg-console-panel border-r border-console-border h-full flex flex-col justify-between"
              onClick={e => e.stopPropagation()}
            >
              <div className="p-4 space-y-4">
                <div className="flex items-center justify-between border-b border-console-border pb-3">
                  <span className="font-display font-black text-xs uppercase tracking-widest text-console-text">
                    SENTINELX RAIL
                  </span>
                  <button 
                    onClick={() => setMobileMenuOpen(false)}
                    className="p-1 rounded bg-console-bg border border-console-border"
                  >
                    <X className="w-4 h-4 text-console-text" />
                  </button>
                </div>
                
                <nav className="space-y-1.5">
                  {sidebarItems.map(item => {
                    const isPermitted = checkRoleAccess(item.name);
                    if (!isPermitted) return null;

                    const IconComp = item.icon;
                    const isActive = activePage === item.name;

                    return (
                      <button
                        key={item.name}
                        onClick={() => handleNavigate(item.name)}
                        className={`w-full flex items-center gap-3 px-3 py-2 rounded text-xs font-sans uppercase tracking-wide transition-all text-left ${
                          isActive 
                            ? "bg-console-accent-dim text-console-text border-l-2 border-l-console-accent" 
                            : "text-console-muted hover:text-console-text hover:bg-console-border/40"
                        }`}
                        id={`nav-item-mobile-${item.name.replace(/\s+/g, "-")}`}
                      >
                        <IconComp className={`w-4 h-4 ${isActive ? "text-console-accent" : "text-console-muted"}`} />
                        <span>{item.name}</span>
                      </button>
                    );
                  })}
                </nav>
              </div>

              <div className="p-4 border-t border-console-border bg-console-bg/40 text-center font-mono text-[9px] text-console-muted uppercase">
                SEC_LEVEL_3 CLIENT CONNECTED
              </div>
            </div>
          </div>
        )}

        {/* 3. Main Router / Panel viewport (Grows with overflow) */}
        <main className="flex-1 bg-console-bg overflow-y-auto relative z-10" id="main-viewport" role="main">
          {activePage === "Dashboard" && (
            <Dashboard onNavigate={handleNavigate} streamEvent={streamEvent} wsStatus={wsStatus} />
          )}

          {activePage === "Alerts" && (
            <Alerts 
              initialAlertId={pageParams?.alertId} 
              onNavigate={handleNavigate} 
            />
          )}

          {activePage === "Incidents" && (
            <Incidents 
              initialIncidentId={pageParams?.incidentId}
              onNavigate={handleNavigate} 
            />
          )}

          {activePage === "Actions & Approvals" && (
            <Actions
              initialAlertId={pageParams?.alertId}
              onNavigate={handleNavigate}
            />
          )}

          {activePage === "Explanations" && (
            <Explanations />
          )}

          {activePage === "Policies" && (
            <PoliciesPage />
          )}

          {activePage === "Admin" && (
            <AdminPage />
          )}

          {activePage === "Experiments" && (
            <ExperimentsPage />
          )}

          {activePage === "Adversarial Lab" && (
            <AdversarialLab />
          )}

          {activePage === "Audit" && (
            <AuditPage />
          )}
        </main>

      </div>
    </div>
  );
}
