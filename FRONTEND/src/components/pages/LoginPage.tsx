/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useState } from "react";
import { api, User } from "../../api";
import { Shield, Lock, Mail, AlertTriangle } from "lucide-react";

interface LoginPageProps {
  onLoginSuccess: (user: User) => void;
  onNavigate?: (page: string, params?: any) => void;
}

export function LoginPage({ onLoginSuccess, onNavigate }: LoginPageProps) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);

    try {
      const user = await api.login(email, password);
      onLoginSuccess(user);
    } catch (err: any) {
      setError(err.message || "Email or password is incorrect.");
    } finally {
      setLoading(false);
    }
  };

  // Only the real seeded admin account exists out of the box (BACKEND/app/seed.py).
  // Additional viewer/analyst/researcher accounts must be created for real by
  // an admin — there is no fake demo login for roles that don't exist yet.
  const handleQuickLogin = async () => {
    setEmail("admin@sentinelx.local");
    setPassword("ChangeMe123!");
    setError(null);
    setLoading(true);
    try {
      const user = await api.login("admin@sentinelx.local", "ChangeMe123!");
      onLoginSuccess(user);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-console-bg flex flex-col justify-center items-center p-4 relative overflow-hidden font-sans">
      {/* Decorative backdrop elements */}
      <div className="absolute top-1/4 left-1/4 w-96 h-96 rounded-full bg-[#4C8DFF]/5 blur-3xl pointer-events-none"></div>
      <div className="absolute bottom-1/4 right-1/4 w-96 h-96 rounded-full bg-console-critical/3 blur-3xl pointer-events-none"></div>

      <div className="w-full max-w-md bg-console-panel border border-[#253346] rounded-md shadow-2xl p-6 sm:p-8 relative z-10" id="login-container">
        {onNavigate && (
          <button 
            type="button"
            onClick={() => onNavigate("Landing")}
            className="absolute top-4 left-4 text-[10px] font-mono text-console-muted hover:text-console-text uppercase tracking-wider flex items-center gap-1 transition-colors cursor-pointer"
            id="login-back-to-landing"
          >
            &larr; Back to Overview
          </button>
        )}

        {/* Branding */}
        <div className="flex flex-col items-center text-center mb-8">
          <div className="p-3.5 bg-[#121a25] border border-[#253346] rounded-lg text-[#4C8DFF] mb-3">
            <Shield className="w-7 h-7" />
          </div>
          <h1 className="font-display font-black text-2xl text-console-text tracking-wider uppercase">
            SENTINEL<span className="text-[#4C8DFF]">X</span>
          </h1>
          <p className="font-sans text-xs text-console-muted tracking-wide mt-1 uppercase">
            Explainable Security Operations Console
          </p>
        </div>

        {error && (
          <div className="mb-6 flex items-start gap-3 p-3 bg-[#251315] border border-[#5a1b1b] rounded-md" id="login-error-state" role="alert">
            <AlertTriangle className="w-4 h-4 text-console-critical shrink-0 mt-0.5" />
            <div className="text-xs">
              <p className="font-mono font-semibold text-console-critical uppercase">Authentication Exception</p>
              <p className="text-console-text mt-0.5">{error}</p>
            </div>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1">
            <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">
              Operator Email
            </label>
            <div className="relative">
              <span className="absolute inset-y-0 left-0 flex items-center pl-3 pointer-events-none text-console-muted">
                <Mail className="w-4 h-4" />
              </span>
              <input
                type="email"
                required
                value={email}
                onChange={e => setEmail(e.target.value)}
                className="w-full pl-9 pr-3 py-2 bg-[#0F1620] border border-[#253346] rounded text-sm text-console-text placeholder-console-muted focus:outline-none focus:ring-1 focus:ring-[#4C8DFF]"
                placeholder="operator@sentinelx.ai"
                id="login-email-input"
              />
            </div>
          </div>

          <div className="space-y-1">
            <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">
              Access Password
            </label>
            <div className="relative">
              <span className="absolute inset-y-0 left-0 flex items-center pl-3 pointer-events-none text-console-muted">
                <Lock className="w-4 h-4" />
              </span>
              <input
                type="password"
                required
                value={password}
                onChange={e => setPassword(e.target.value)}
                className="w-full pl-9 pr-3 py-2 bg-[#0F1620] border border-[#253346] rounded text-sm text-console-text placeholder-console-muted focus:outline-none focus:ring-1 focus:ring-[#4C8DFF]"
                placeholder="••••••••••••"
                id="login-password-input"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full mt-2 py-2 bg-[#162744] hover:bg-[#1f3761] border border-[#4C8DFF] text-white rounded font-mono text-xs font-bold uppercase tracking-wider transition-all disabled:opacity-50"
            id="login-submit-button"
          >
            {loading ? "Authenticating Operator..." : "Establish Secure Session"}
          </button>
        </form>

        {/* Quick access: the one real seeded account (BACKEND/app/seed.py) */}
        <div className="border-t border-[#253346]/50 mt-6 pt-5 space-y-2">
          <button
            onClick={handleQuickLogin}
            className="w-full px-3 py-2 rounded bg-[#0F1620] hover:bg-[#121a25] border border-[#253346] text-[10px] font-mono text-console-text transition-colors text-left flex flex-col"
            id="login-quick-admin"
          >
            <span className="text-console-critical font-bold uppercase">Sign in as seeded admin</span>
            <span className="text-console-muted text-[9px] truncate">admin@sentinelx.local</span>
          </button>
          <p className="text-[9px] font-sans text-console-muted text-center mt-2 italic">
            Additional users (viewer/analyst/researcher) must be created by an admin.
            Self-signup is disabled by policy.
          </p>
        </div>
      </div>
    </div>
  );
}
