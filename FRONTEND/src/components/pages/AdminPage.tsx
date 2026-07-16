/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import { api, DriftMetrics, User, UserRole } from "../../api";
import { SafeModeIndicator } from "../StatusIndicator";
import { DataTable, Column } from "../DataTable";
import { Sliders, Shield, AlertTriangle, Users, RefreshCcw, Gauge, BarChart, Plus, Edit2, X } from "lucide-react";

interface AdminPageProps {
  onRoleChanged: (newRole: UserRole) => void;
}

export function AdminPage({ onRoleChanged }: AdminPageProps) {
  const [safeMode, setSafeMode] = useState(true);
  const [thresholds, setThresholds] = useState<Record<string, number>>({});
  const [drift, setDrift] = useState<DriftMetrics | null>(null);
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  // Users listing
  const [users, setUsers] = useState<User[]>([]);

  // User Form State
  const [showUserForm, setShowUserForm] = useState(false);
  const [userFormId, setUserFormId] = useState<string | null>(null);
  const [userFormName, setUserFormName] = useState("");
  const [userFormEmail, setUserFormEmail] = useState("");
  const [userFormRole, setUserFormRole] = useState<UserRole>("viewer");

  const loadAdminConfig = async () => {
    try {
      const mode = await api.getSafeMode();
      const thres = await api.getThresholds();
      const dr = await api.getDrift();
      const current = api.getCurrentUser();
      const usersData = await api.getUsers();
      
      setSafeMode(mode);
      setThresholds(thres);
      setDrift(dr);
      setCurrentUser(current);
      setUsers(usersData);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAdminConfig();
  }, []);

  const handleToggleSafeMode = async () => {
    const confirmation = confirm("Safe mode forces all actions to suggestions only.");
    if (confirmation) {
      try {
        const nextMode = !safeMode;
        const res = await api.toggleSafeMode(nextMode);
        setSafeMode(res);
      } catch (e) {
        console.error(e);
      }
    }
  };

  const handleThresholdChange = (key: string, value: number) => {
    setThresholds(prev => ({
      ...prev,
      [key]: value
    }));
  };

  const handleSaveThresholds = async () => {
    try {
      await api.setThresholds(thresholds);
      alert("Classification thresholds saved successfully.");
    } catch (e) {
      console.error(e);
    }
  };

  const handleUserRoleChange = async (userId: string, newRole: UserRole) => {
    const targetUser = users.find(u => u.id === userId);
    if (!targetUser) return;
    const updatedUser: User = { ...targetUser, role: newRole };

    try {
      const savedUser = await api.updateUser(userId, updatedUser);
      setUsers(prev => prev.map(u => u.id === userId ? savedUser : u));

      // If changing currently logged in user, notify app shell immediately!
      if (currentUser && currentUser.email === savedUser.email) {
        const updatedCurrent = api.switchUserRole(newRole);
        setCurrentUser(updatedCurrent);
        onRoleChanged(newRole);
      }
    } catch (e) {
      console.error(e);
    }
  };

  const handleSaveUser = async (e: React.FormEvent) => {
    e.preventDefault();
    const isEdit = !!userFormId;
    const targetId = userFormId || `u-${Math.floor(Math.random() * 900) + 10}`;
    const userData: User = {
      id: targetId,
      name: userFormName,
      email: userFormEmail,
      role: userFormRole
    };

    try {
      let savedUser: User;
      if (isEdit) {
        savedUser = await api.updateUser(targetId, userData);
        setUsers(prev => prev.map(u => u.id === targetId ? savedUser : u));
        
        // If updating currently logged in user
        if (currentUser && currentUser.email === savedUser.email) {
          const updatedCurrent = api.switchUserRole(savedUser.role);
          setCurrentUser(updatedCurrent);
          onRoleChanged(savedUser.role);
        }
      } else {
        savedUser = await api.createUser(userData);
        setUsers(prev => [savedUser, ...prev]);
      }
      setShowUserForm(false);
      resetUserForm();
    } catch (err) {
      console.error(err);
    }
  };

  const handleEditUser = (user: User) => {
    setUserFormId(user.id);
    setUserFormName(user.name);
    setUserFormEmail(user.email);
    setUserFormRole(user.role);
    setShowUserForm(true);
  };

  const resetUserForm = () => {
    setUserFormId(null);
    setUserFormName("");
    setUserFormEmail("");
    setUserFormRole("viewer");
  };

  const userColumns: Column<User>[] = [
    {
      key: "name",
      label: "Operator Name",
      sortable: true,
      render: (item) => <span className="font-sans font-bold text-[#E6EDF3]">{item.name}</span>
    },
    {
      key: "email",
      label: "Email Handle",
      sortable: true,
      render: (item) => <span className="font-mono text-console-muted">{item.email}</span>
    },
    {
      key: "role",
      label: "Access Authorization Profile",
      render: (item) => {
        const isSelf = currentUser && currentUser.email === item.email;
        return (
          <div className="flex items-center gap-2">
            <select
              value={item.role}
              onChange={e => handleUserRoleChange(item.id, e.target.value as UserRole)}
              className="px-2 py-1 bg-[#0F1620] border border-[#253346] rounded text-[11px] font-mono text-console-text uppercase focus:outline-none focus:ring-1 focus:ring-[#4C8DFF] cursor-pointer"
              aria-label={`Change role for ${item.name}`}
            >
              <option value="viewer">Viewer (Read-Only)</option>
              <option value="analyst">Analyst (Approve mitigations)</option>
              <option value="admin">Administrator (Modify thresholds)</option>
              <option value="researcher">Researcher (Run simulations)</option>
            </select>
            {isSelf && (
              <span className="font-mono text-[9px] px-1 bg-[#162744] border border-[#4C8DFF] text-[#4C8DFF] rounded font-bold">
                SELF
              </span>
            )}
          </div>
        );
      }
    },
    {
      key: "actions",
      label: "Configure",
      render: (item) => (
        <button
          onClick={() => handleEditUser(item)}
          className="p-1 rounded bg-[#0F1620] hover:bg-[#1c2738] border border-[#253346] text-console-muted hover:text-console-text transition-colors cursor-pointer"
          title="Edit Operator details"
        >
          <Edit2 className="w-3.5 h-3.5" />
        </button>
      )
    }
  ];

  if (loading) {
    return (
      <div className="p-6 space-y-4 animate-pulse" id="admin-loading">
        <div className="h-6 w-32 bg-console-panel rounded"></div>
        <div className="h-96 bg-console-panel rounded-md"></div>
      </div>
    );
  }

  return (
    <div className="p-4 sm:p-6 space-y-6 font-sans text-console-text" id="admin-view-main">
      {/* Title */}
      <div>
        <h1 className="font-display font-black text-xl sm:text-2xl tracking-wider uppercase">
          SENTINELX Command Registry
        </h1>
        <p className="text-xs text-console-muted uppercase tracking-wide mt-0.5">
          Modify global safety protocols, adjust neural thresholds, manage access keys, and evaluate model drift metrics
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        
        {/* Left Pane: Controls & Thresholds (Col span 7) */}
        <div className="lg:col-span-7 space-y-6">
          
          {/* Section 1: Safe Mode master control */}
          <div className="bg-console-panel border border-[#253346] rounded-md p-5 shadow-md space-y-4">
            <div className="border-b border-[#253346] pb-2 flex items-center justify-between">
              <h2 className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
                <Shield className="w-4.5 h-4.5 text-[#3FB950]" />
                Automated Execution Override (Safe Mode)
              </h2>
              <span className="font-mono text-[9px] text-console-muted">SYS_SAFE_STATE</span>
            </div>

            <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 p-4 rounded bg-[#0F1620] border border-[#253346]">
              <div className="space-y-1 max-w-md">
                <span className="font-mono text-[10px] text-console-muted block uppercase tracking-wider">ACTIVE CONFIGURATION STATE:</span>
                <p className="text-xs text-[#E6EDF3] leading-relaxed">
                  {safeMode ? (
                    <span><strong>Human-in-the-Loop Enforced.</strong> Active mitigation policies staged autonomously are locked awaiting explicit operator click approvals before dispatching. Highly recommended for production environments.</span>
                  ) : (
                    <span><strong className="text-console-critical">WARNING: Full Autonomy Mode Bypassed.</strong> Mitigation actions trigger instantly without operator check cycles. Ensure active threat classes are thoroughly audited.</span>
                  )}
                </p>
              </div>
              <div className="shrink-0">
                <SafeModeIndicator active={safeMode} onToggle={handleToggleSafeMode} interactive={true} />
              </div>
            </div>
          </div>

          {/* Section 2: Threshold Tuning */}
          <div className="bg-console-panel border border-[#253346] rounded-md p-5 shadow-md space-y-4">
            <div className="border-b border-[#253346] pb-2 flex items-center justify-between">
              <h2 className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
                <Sliders className="w-4.5 h-4.5 text-[#4C8DFF]" />
                Neural Classification Sensitivity Thresholds
              </h2>
              <span className="font-mono text-[9px] text-console-muted">SIGMOID_LIMIT_K</span>
            </div>
            
            <p className="font-sans text-xs text-console-muted">
              Adjust minimum model confidence limits (activation weights) required to trigger staging conditions. Highly sensitive rules lower false negatives but increase false alerts.
            </p>

            <div className="space-y-4 bg-[#0F1620] p-4 border border-[#253346] rounded-md">
              {Object.keys(thresholds).map((threatClass) => (
                <div key={threatClass} className="space-y-1.5">
                  <div className="flex justify-between items-center text-xs font-mono">
                    <span className="text-[#E6EDF3] font-bold">{threatClass}</span>
                    <span className="text-[#4C8DFF] font-bold">{(thresholds[threatClass] * 100).toFixed(0)}%</span>
                  </div>
                  <div className="flex items-center gap-4">
                    <input
                      type="range"
                      min="0.00"
                      max="1.00"
                      step="0.01"
                      value={thresholds[threatClass] || 0}
                      onChange={e => handleThresholdChange(threatClass, Number(e.target.value))}
                      className="grow accent-[#4C8DFF] bg-[#182230] h-1.5 rounded-lg cursor-pointer"
                    />
                    <input
                      type="number"
                      min="0.00"
                      max="1.00"
                      step="0.01"
                      value={thresholds[threatClass] || 0}
                      onChange={e => handleThresholdChange(threatClass, Number(e.target.value))}
                      className="w-20 p-1 bg-[#0F1620] border border-[#253346] rounded font-mono text-xs text-center text-[#E6EDF3] focus:outline-none focus:ring-1 focus:ring-[#4C8DFF]"
                    />
                  </div>
                </div>
              ))}
              
              <div className="pt-3 border-t border-[#1f2b3b] flex justify-end">
                <button
                  onClick={handleSaveThresholds}
                  className="px-4 py-1.5 bg-[#162744] hover:bg-[#1f3761] border border-[#4C8DFF] text-white rounded font-mono text-xs font-bold uppercase tracking-wider transition-colors cursor-pointer"
                >
                  Commit Sensitivities
                </button>
              </div>
            </div>
          </div>

          {/* Section 3: Operator Registry */}
          <div className="bg-console-panel border border-[#253346] rounded-md overflow-hidden shadow-md flex flex-col" id="admin-users-panel">
            <div className="p-3.5 bg-[#121a25] border-b border-[#253346] flex items-center justify-between">
              <span className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
                <Users className="w-4 h-4 text-[#4C8DFF]" />
                Registered Operational Staff & Roles
              </span>
              {!showUserForm && (
                <button
                  onClick={() => { resetUserForm(); setShowUserForm(true); }}
                  className="px-2 py-1 bg-[#122416] hover:bg-[#1b3d22] border border-[#3FB950] text-[#3FB950] rounded font-mono text-[10px] font-bold uppercase tracking-wider flex items-center gap-1 cursor-pointer"
                >
                  <Plus className="w-3 h-3" />
                  Add Operator
                </button>
              )}
            </div>

            {showUserForm ? (
              <form onSubmit={handleSaveUser} className="p-4 space-y-3 bg-[#0F1620] border-t border-[#253346]">
                <div className="flex items-center justify-between border-b border-[#1f2b3b] pb-2">
                  <h3 className="font-mono text-[11px] font-bold uppercase tracking-wider text-console-text">
                    {userFormId ? "Edit Operator Credentials" : "Provision New Operational Staff"}
                  </h3>
                  <button 
                    type="button" 
                    onClick={() => { setShowUserForm(false); resetUserForm(); }}
                    className="text-console-muted hover:text-console-text cursor-pointer"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs font-mono">
                  <div className="space-y-1">
                    <label className="text-console-muted uppercase text-[10px]">Staff Full Name</label>
                    <input
                      required
                      type="text"
                      placeholder="e.g. John Doe"
                      value={userFormName}
                      onChange={e => setUserFormName(e.target.value)}
                      className="w-full p-1.5 bg-[#0F1620] border border-[#253346] rounded text-[#E6EDF3] focus:outline-none focus:ring-1 focus:ring-[#4C8DFF]"
                    />
                  </div>
                  <div className="space-y-1">
                    <label className="text-console-muted uppercase text-[10px]">Email Address</label>
                    <input
                      required
                      type="email"
                      placeholder="e.g. jdoe@sentinelx.ai"
                      value={userFormEmail}
                      onChange={e => setUserFormEmail(e.target.value)}
                      className="w-full p-1.5 bg-[#0F1620] border border-[#253346] rounded text-[#E6EDF3] focus:outline-none focus:ring-1 focus:ring-[#4C8DFF]"
                    />
                  </div>
                </div>

                <div className="space-y-1 text-xs font-mono">
                  <label className="text-console-muted uppercase text-[10px] block">Security Clearance Role</label>
                  <select
                    value={userFormRole}
                    onChange={e => setUserFormRole(e.target.value as UserRole)}
                    className="w-full p-1.5 bg-[#0F1620] border border-[#253346] rounded text-[#E6EDF3] focus:outline-none focus:ring-1 focus:ring-[#4C8DFF]"
                  >
                    <option value="viewer">Viewer (Read-Only)</option>
                    <option value="analyst">Analyst (Approve mitigations)</option>
                    <option value="admin">Administrator (Modify thresholds)</option>
                    <option value="researcher">Researcher (Run simulations)</option>
                  </select>
                </div>

                <div className="pt-2 flex justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => { setShowUserForm(false); resetUserForm(); }}
                    className="px-3 py-1 bg-transparent hover:bg-[#161f2c] border border-[#253346] text-console-muted rounded font-mono text-[10px] font-bold uppercase cursor-pointer"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-3 py-1 bg-[#162744] hover:bg-[#1f3761] border border-[#4C8DFF] text-white rounded font-mono text-[10px] font-bold uppercase cursor-pointer"
                  >
                    Save Staff
                  </button>
                </div>
              </form>
            ) : (
              <div className="grow overflow-hidden">
                <DataTable
                  columns={userColumns}
                  data={users}
                  searchKey="name"
                  searchPlaceholder="Search operators..."
                  itemsPerPage={4}
                />
              </div>
            )}
          </div>

        </div>

        {/* Right Pane: Model Performance and Drift Analyzer (Col span 5) */}
        <div className="lg:col-span-5 space-y-6">
          <div className="bg-console-panel border border-[#253346] rounded-md p-5 shadow-md space-y-4">
            <div className="border-b border-[#253346] pb-2 flex items-center justify-between">
              <h2 className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
                <Gauge className="w-4.5 h-4.5 text-[#D29922]" />
                Model Pipeline Health & Drift
              </h2>
              <span className="font-mono text-[9px] text-console-muted">DRIFT_PSI_ENG</span>
            </div>

            <p className="font-sans text-xs text-console-muted leading-relaxed">
              Monitors statistical distribution anomalies against production training baselines. Alerts when the Population Stability Index (PSI) slips thresholds.
            </p>

            {drift && (
              <div className="space-y-5">
                {/* PSI Metric Indicator */}
                <div className={`p-4 rounded border font-mono text-xs flex justify-between items-center ${
                  drift.psiDriftFlag 
                    ? "bg-[#2d2012] border-[#5a3915] text-[#D29922]" 
                    : "bg-[#142618] border-[#1d4c25] text-[#3FB950]"
                }`}>
                  <div className="space-y-1">
                    <span className="font-sans text-[10px] text-console-muted uppercase tracking-wider block">POPULATION STABILITY INDEX (PSI)</span>
                    <span className="text-base font-extrabold">{drift.psiValue.toFixed(3)}</span>
                  </div>
                  <div className="text-right">
                    <span className="font-sans text-[10px] text-console-muted uppercase tracking-wider block font-bold">DRIFT ALIGNMENT</span>
                    <span className="font-bold">{drift.psiDriftFlag ? "🚨 DRIFT WARNING" : "✔ STABLE"}</span>
                  </div>
                </div>

                {/* Class Distribution Grid */}
                <div className="space-y-2">
                  <span className="font-mono text-[10px] text-console-muted uppercase tracking-wider block flex items-center gap-1">
                    <BarChart className="w-3.5 h-3.5 text-[#4C8DFF]" />
                    Real-time Classification Density (24h)
                  </span>
                  
                  <div className="space-y-2 bg-[#0F1620] p-3 border border-[#253346] rounded-md font-mono text-xs">
                    {drift.classDistribution.map((item, idx) => (
                      <div key={idx} className="space-y-1">
                        <div className="flex justify-between text-[11px]">
                          <span className="text-[#E6EDF3] truncate max-w-[160px]">{item.label}</span>
                          <span className="text-console-muted">{item.percentage}%</span>
                        </div>
                        <div className="h-1.5 bg-[#182230] rounded-full overflow-hidden">
                          <div 
                            style={{ width: `${item.percentage}%` }} 
                            className="h-full bg-[#4C8DFF]"
                          ></div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Confidence Histogram */}
                <div className="space-y-2">
                  <span className="font-mono text-[10px] text-console-muted uppercase tracking-wider block flex items-center gap-1">
                    <BarChart className="w-3.5 h-3.5 text-[#3FB950]" />
                    Model Confidence Distribution Histogram
                  </span>
                  
                  <div className="space-y-2 bg-[#0F1620] p-3 border border-[#253346] rounded-md font-mono text-xs">
                    {drift.confidenceHistogram?.map((item, idx) => {
                      const maxCount = Math.max(...drift.confidenceHistogram.map(h => h.count));
                      const percent = maxCount > 0 ? (item.count / maxCount) * 100 : 0;
                      return (
                        <div key={idx} className="flex items-center gap-3">
                          <span className="text-[#E6EDF3] w-16 text-[10px] truncate">{item.bin}</span>
                          <div className="grow h-3 bg-[#182230] rounded-sm overflow-hidden relative">
                            <div 
                              style={{ width: `${percent}%` }} 
                              className="h-full bg-[#3FB950]"
                            ></div>
                          </div>
                          <span className="text-console-muted text-[10px] w-10 text-right">{item.count}</span>
                        </div>
                      );
                    })}
                  </div>
                </div>

                {/* Plain-language Status */}
                <div className="p-3 bg-[#131b26] border border-[#253346] rounded text-[11px] font-sans text-console-muted flex gap-2">
                  <AlertTriangle className="w-4 h-4 text-[#D29922] shrink-0 mt-0.5" />
                  <p className="leading-relaxed text-[#E6EDF3]">
                    <strong>Status Indicator:</strong> {
                      drift.psiValue < 0.1 
                        ? `Stable model deployment. Current production inference distributions are highly aligned with original training reference data (PSI: ${drift.psiValue.toFixed(3)}). No retuning is necessary.`
                        : drift.psiValue < 0.25
                        ? `Moderate data distribution drift detected (PSI: ${drift.psiValue.toFixed(3)}). Pipeline is functioning correctly, but minor features drift might warrant standard diagnostic analysis.`
                        : `High drift warning! Features drift has slipped acceptable thresholds (PSI: ${drift.psiValue.toFixed(3)}). Retraining pipelines must be executed immediately.`
                    }
                  </p>
                </div>

              </div>
            )}
          </div>
        </div>

      </div>
    </div>
  );
}
