"use client";

import React, { useState, useEffect } from "react";
import ResearchPanels from "./ResearchPanels";
import ConsoleShell, { ConsoleTab } from "./ConsoleShell";
import StatusPanel from "./StatusPanel";
import { apiBase } from "../lib/api";

interface FeedbackItem {
  id: number;
  kind: string;
  session_id: string;
  rating: number | null;
  reasons: string[] | null;
  message: string | null;
  recommended_car_id: number | null;
  match_score: number | null;
  source: string | null;
  created_at: string | null;
  app_version: string | null;
  quiz_answers?: any;
}

function FeedbackPanel({ apiKey, refreshSignal }: { apiKey: string; refreshSignal: number }) {
  const API_BASE = apiBase();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [items, setItems] = useState<FeedbackItem[]>([]);
  const [activeTab, setActiveTab] = useState<"all" | "sus" | "flow_pref">("all");
  const [searchTerm, setSearchTerm] = useState("");
  const [tick, setTick] = useState(0);

  const fetchData = async () => {
    setTick((t) => t + 1);
    setLoading(true);
    setError(null);
    try {
      // Fetch raw list
      const listRes = await fetch(`${API_BASE}/api/feedback/list?limit=200`, {
        headers: { "X-API-Key": apiKey },
      });
      if (!listRes.ok) {
        throw new Error(`List API returned ${listRes.status}`);
      }
      const listData = await listRes.json();
      setItems(listData);
    } catch (err: any) {
      console.error(err);
      setError(err.message || "Failed to load feedback records");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (apiKey) fetchData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [apiKey, refreshSignal]);

  const filteredItems = items.filter((item) => {
    if (activeTab !== "all" && item.kind !== activeTab) return false;
    if (searchTerm) {
      const q = searchTerm.toLowerCase();
      const matchMsg = item.message?.toLowerCase().includes(q);
      const matchReasons = item.reasons?.some((r) => r.toLowerCase().includes(q));
      const matchSess = item.session_id.toLowerCase().includes(q);
      return matchMsg || matchReasons || matchSess;
    }
    return true;
  });

  return (
    <div style={{ color: "#f5f1e8", fontFamily: "inherit" }}>
      <div style={{ maxWidth: "1280px", margin: "0 auto" }}>
        {!apiKey && (
          <div style={{ padding: "14px 18px", background: "rgba(28,220,232,0.1)", border: "1px solid rgba(28,220,232,0.4)", borderRadius: "8px", color: "#1CDCE8", fontSize: "13.5px", marginBottom: "24px" }}>
            ใส่ Admin API Key ที่แถบด้านบนเพื่อดูข้อมูลฟีดแบ็ก
          </div>
        )}
        {error && (
          <div
            style={{
              padding: "14px 18px",
              background: "rgba(248, 113, 113, 0.15)",
              border: "1px solid #f87171",
              borderRadius: "8px",
              color: "#f87171",
              fontSize: "13.5px",
              marginBottom: "24px",
            }}
          >
            ⚠ {error} — Ensure FastAPI backend is running on {API_BASE}
          </div>
        )}

        {/* SUS + RESULT CLICKS + FLOW PREFERENCE (research numbers for the IS report) */}
        <ResearchPanels apiKey={apiKey} tick={tick} />

        {/* CONTROLS & SEARCH */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            flexWrap: "wrap",
            gap: "12px",
            marginBottom: "18px",
          }}
        >
          {/* Tabs */}
          <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
            {[
              { id: "all", label: `All (${items.length})` },
              { id: "sus", label: `SUS` },
              { id: "flow_pref", label: `Flow pref` },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id as any)}
                style={{
                  padding: "7px 14px",
                  borderRadius: "6px",
                  fontSize: "12.5px",
                  fontWeight: 600,
                  cursor: "pointer",
                  background: activeTab === tab.id ? "#1CDCE8" : "rgba(255, 255, 255, 0.05)",
                  color: activeTab === tab.id ? "#121419" : "#94A3B8",
                  border: "none",
                  transition: "all 0.15s ease",
                }}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {/* Search box */}
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="🔍 Search message, reason, session..."
            style={{
              padding: "8px 14px",
              background: "#181b20",
              border: "1px solid rgba(255, 255, 255, 0.15)",
              borderRadius: "6px",
              color: "#f5f1e8",
              fontSize: "13px",
              width: "280px",
              outline: "none",
            }}
          />
        </div>

        {/* FEEDBACK LIST TABLE / CARDS */}
        {filteredItems.length === 0 ? (
          <div
            style={{
              padding: "48px 20px",
              textAlign: "center",
              background: "#181b20",
              borderRadius: "12px",
              color: "#64748B",
            }}
          >
            {loading ? "Loading feedback entries..." : "No feedback records found matching filter."}
          </div>
        ) : (
          <div
            style={{
              background: "#181b20",
              border: "1px solid rgba(255, 255, 255, 0.08)",
              borderRadius: "12px",
              overflow: "hidden",
            }}
          >
            <div style={{ overflowX: "auto" }}>
              <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "13px", textAlign: "left" }}>
                <thead>
                  <tr style={{ background: "rgba(255, 255, 255, 0.03)", borderBottom: "1px solid rgba(255, 255, 255, 0.1)" }}>
                    <th style={{ padding: "12px 16px", color: "#94A3B8", fontWeight: 600 }}>Time</th>
                    <th style={{ padding: "12px 16px", color: "#94A3B8", fontWeight: 600 }}>Type</th>
                    <th style={{ padding: "12px 16px", color: "#94A3B8", fontWeight: 600 }}>Feedback / Message</th>
                    <th style={{ padding: "12px 16px", color: "#94A3B8", fontWeight: 600 }}>Reasons / Tags</th>
                    <th style={{ padding: "12px 16px", color: "#94A3B8", fontWeight: 600 }}>Origin</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredItems.map((item) => (
                    <tr
                      key={item.id}
                      style={{
                        borderBottom: "1px solid rgba(255, 255, 255, 0.05)",
                        verticalAlign: "top",
                      }}
                    >
                      <td style={{ padding: "14px 16px", whiteSpace: "nowrap", color: "#94A3B8", fontSize: "12px" }}>
                        {item.created_at || "—"}
                      </td>
                      <td style={{ padding: "14px 16px", whiteSpace: "nowrap" }}>
                        <span
                          style={{
                            padding: "3px 8px",
                            borderRadius: "4px",
                            fontSize: "11px",
                            fontWeight: 700,
                            background: "rgba(28, 220, 232, 0.15)",
                            color: "#1CDCE8",
                          }}
                        >
                          {item.kind}
                        </span>
                      </td>
                      <td style={{ padding: "14px 16px", maxWidth: "340px", wordBreak: "break-word" }}>
                        <div style={{ color: "#f5f1e8", lineHeight: 1.45 }}>
                          {item.message || <span style={{ color: "#64748B", fontStyle: "italic" }}>No typed message</span>}
                        </div>
                      </td>
                      <td style={{ padding: "14px 16px", maxWidth: "220px" }}>
                        {item.reasons && item.reasons.length > 0 ? (
                          <div style={{ display: "flex", flexWrap: "wrap", gap: "4px" }}>
                            {item.reasons.map((r, i) => (
                              <span
                                key={i}
                                style={{
                                  background: "rgba(255, 255, 255, 0.06)",
                                  border: "1px solid rgba(255, 255, 255, 0.1)",
                                  padding: "2px 6px",
                                  borderRadius: "4px",
                                  fontSize: "11px",
                                  color: "#CBD5E1",
                                }}
                              >
                                {r}
                              </span>
                            ))}
                          </div>
                        ) : (
                          <span style={{ color: "#64748B" }}>—</span>
                        )}
                      </td>
                      <td style={{ padding: "14px 16px", whiteSpace: "nowrap", color: "#94A3B8", fontSize: "11px" }}>
                        <div>{item.source || "—"}</div>
                        <div style={{ color: "#64748B", fontSize: "10px", marginTop: "2px" }}>
                          ID: {item.session_id.substring(0, 10)}...
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}


export default function AdminConsolePage() {
  const [apiKey, setApiKey] = useState("");
  const [tab, setTab] = useState<ConsoleTab>("status");
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    try {
      // #key=... in the URL (never sent to the server) sets and remembers the key, then is removed
      const m = /[#&]key=([^&]+)/.exec(window.location.hash);
      if (m) {
        const k = decodeURIComponent(m[1]);
        localStorage.setItem("kc_admin_key", k);
        history.replaceState(null, "", window.location.pathname + window.location.search);
        setApiKey(k);
        return;
      }
      setApiKey(localStorage.getItem("kc_admin_key") || sessionStorage.getItem("kc_admin_key") || "");
    } catch {}
  }, []);
  const saveKey = (k: string) => {
    setApiKey(k);
    try {
      if (k) localStorage.setItem("kc_admin_key", k); else localStorage.removeItem("kc_admin_key");
    } catch {}
  };
  return (
    <ConsoleShell tab={tab} setTab={setTab} apiKey={apiKey} setApiKey={saveKey} onRefresh={() => setRefresh((n) => n + 1)}>
      {tab === "status" && <StatusPanel apiKey={apiKey} refreshSignal={refresh} />}
      {tab === "feedback" && <FeedbackPanel apiKey={apiKey} refreshSignal={refresh} />}
    </ConsoleShell>
  );
}
