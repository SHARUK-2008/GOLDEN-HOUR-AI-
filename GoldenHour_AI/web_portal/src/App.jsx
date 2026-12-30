import { useState } from 'react';
import {
  Ambulance,
  ArrowLeft,
  ArrowRight,
  BarChart3,
  Building2,
  Phone,
  Server,
  ShieldAlert,
  Smartphone,
  Sparkles,
} from 'lucide-react';
import { getApiBaseUrl, setApiBaseUrl } from './api/client';
import AdminPanel from './components/ps22/AdminPanel';
import CrewPanel from './components/ps22/CrewPanel';
import DispatcherPanel from './components/ps22/DispatcherPanel';
import HospitalPanel from './components/ps22/HospitalPanel';
import PublicSosPanel from './components/ps22/PublicSosPanel';
import WebSplashScreen from './components/WebSplashScreen';

const ROLES = [
  {
    id: 'public',
    navLabel: 'Public',
    title: 'Public SOS (B1–B4)',
    badge: 'NO LOGIN',
    subtitle: 'Idempotent test SOS, multilingual Telugu/Hindi/English/Tamil red-flag-first cards, offline queue & honest tracking.',
    icon: Smartphone,
    gradient: 'linear-gradient(135deg, #0b6e65, #14b8a6)',
  },
  {
    id: 'dispatcher',
    navLabel: 'Dispatcher',
    title: 'Dispatcher (D1–D5)',
    badge: 'ATOMIC LOCK',
    subtitle: 'Live map, phone + app intake, link/split dupes, atomic offers, Warm Backup, countdowns & 4-layer hospital matching.',
    icon: ShieldAlert,
    gradient: 'linear-gradient(135deg, #0e2433, #0b6e65)',
  },
  {
    id: 'crew',
    navLabel: 'Crew',
    title: 'Crew: Pilot + EMT',
    badge: 'SPLIT AUTH',
    subtitle: 'Separate Pilot (accept/route/delay) and EMT (speak/parse vitals, live NEWS2, offline queue & Handover Passport).',
    icon: Ambulance,
    gradient: 'linear-gradient(135deg, #b4690e, #f59e0b)',
  },
  {
    id: 'hospital',
    navLabel: 'Hospital',
    title: 'Hospital (SIM-A/B/C)',
    badge: 'ORG ISOLATED',
    subtitle: 'Expiring shift status, Warm Backup standby & reconfirm, Withdraw Mid-Trip, Prep Board & Handover ack.',
    icon: Building2,
    gradient: 'linear-gradient(135deg, #0b6e65, #d97706)',
  },
  {
    id: 'admin',
    navLabel: 'Admin',
    title: 'Admin & Analytics',
    badge: 'AUDIT & HYD',
    subtitle: 'Read-only official Telangana directory (HYD-01..12), live capabilities, median/P90 delays & audit JSON export.',
    icon: BarChart3,
    gradient: 'linear-gradient(135deg, #334155, #0e2433)',
  },
];

export default function App() {
  const [showSplash, setShowSplash] = useState(true);
  const [role, setRole] = useState(null);
  const [apiUrlInput, setApiUrlInput] = useState(getApiBaseUrl());
  const [showApiConfig, setShowApiConfig] = useState(false);

  const saveApiUrl = () => {
    setApiBaseUrl(apiUrlInput);
    setShowApiConfig(false);
  };

  if (showSplash) {
    return <WebSplashScreen onComplete={() => setShowSplash(false)} />;
  }

  return (
    <div style={{ minHeight: '100vh', padding: '12px 18px 36px' }}>
      <div style={{ maxWidth: 1460, margin: '0 auto' }}>
        {/* Persistent Honest TEST NETWORK Banner (Spec B1 / p. 1, 7, 17) */}
        <div
          style={{
            background: '#0e2433',
            color: '#fde68a',
            borderRadius: 12,
            padding: '7px 14px',
            marginBottom: 12,
            fontSize: 11.5,
            fontWeight: 700,
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            flexWrap: 'wrap',
            gap: 8,
          }}
        >
          <span>
            TEST NETWORK · CMR HACKFEST 4.0 (PS 22 · HYDERABAD) — Not connected to official 108/112 dispatch, live hospital beds, or clinical records.
          </span>
          <span style={{ display: 'inline-flex', gap: 8 }}>
            <a href="tel:108" style={{ color: '#fff', textDecoration: 'none', background: '#b91c1c', padding: '2px 8px', borderRadius: 6, fontSize: 11 }}>
              <Phone size={10} style={{ verticalAlign: 'middle' }} /> Real 108
            </a>
            <a href="tel:112" style={{ color: '#fff', textDecoration: 'none', background: '#0b6e65', padding: '2px 8px', borderRadius: 6, fontSize: 11 }}>
              <Phone size={10} style={{ verticalAlign: 'middle' }} /> Real 112
            </a>
          </span>
        </div>

        {/* Header */}
        <header
          className="neon-glass"
          style={{
            padding: '12px 20px',
            marginBottom: 16,
            display: 'flex',
            flexWrap: 'wrap',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: 10,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            {role && (
              <button
                onClick={() => setRole(null)}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: 4,
                  padding: '7px 11px',
                  borderRadius: 10,
                  border: '1px solid #cbd5e1',
                  background: '#fff',
                  fontWeight: 700,
                  fontSize: 12,
                  cursor: 'pointer',
                }}
              >
                <ArrowLeft size={13} /> Home
              </button>
            )}
            <img src="/golden_hour_logo.png" alt="Golden Hour AI Health" style={{ height: 40, width: 'auto', borderRadius: 9 }} />
            <div>
              <div className="display-font" style={{ fontSize: 19, fontWeight: 800 }}>
                Golden<span style={{ color: '#d97706' }}>Hour</span> AI <span style={{ fontSize: 11, color: '#0b6e65', fontWeight: 800 }}>v2.0</span>
              </div>
              <div style={{ fontSize: 11, color: '#57534e', fontWeight: 600 }}>
                Expiring Readiness · Atomic Offers · NEWS2 Telemetry · Handover Recovery
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
            {ROLES.map((r) => (
              <button
                key={r.id}
                onClick={() => setRole(r.id)}
                className={role === r.id ? 'btn-neon-primary' : ''}
                style={{
                  padding: '7px 12px',
                  borderRadius: 10,
                  border: role === r.id ? 'none' : '1px solid #cbd5e1',
                  background: role === r.id ? undefined : '#fff',
                  color: role === r.id ? '#fff' : '#0f172a',
                  fontWeight: 700,
                  fontSize: 12,
                  cursor: 'pointer',
                }}
              >
                {r.navLabel}
              </button>
            ))}
            <button
              onClick={() => setShowApiConfig((v) => !v)}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 4,
                padding: '7px 10px',
                borderRadius: 10,
                border: '1px solid #d97706',
                background: '#fffbeb',
                color: '#92400e',
                fontSize: 11.5,
                fontWeight: 700,
                cursor: 'pointer',
              }}
            >
              <Server size={13} /> API
            </button>
          </div>
        </header>

        {showApiConfig && (
          <div className="neon-glass" style={{ padding: 12, marginBottom: 14, display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
            <span style={{ fontSize: 12, fontWeight: 700 }}>Backend FastAPI URL:</span>
            <input value={apiUrlInput} onChange={(e) => setApiUrlInput(e.target.value)} style={{ flex: 1, minWidth: 240, padding: '8px 11px', borderRadius: 9, border: '1px solid #cbd5e1' }} />
            <button onClick={saveApiUrl} className="btn-neon-primary" style={{ padding: '8px 14px', borderRadius: 9, fontWeight: 700, cursor: 'pointer' }}>Save URL</button>
          </div>
        )}

        {!role ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
            <section className="neon-glass" style={{ padding: '28px 32px', background: 'linear-gradient(135deg, #ffffff 0%, #ecf7f5 55%, #fff8eb 100%)' }}>
              <div className="gold-pill" style={{ display: 'inline-flex', alignItems: 'center', gap: 6, padding: '5px 12px', borderRadius: 999, fontSize: 11, fontWeight: 800 }}>
                <Sparkles size={13} /> PS 22 · HYDERABAD PILOT · FAILURE-RESILIENT COORDINATION
              </div>
              <h1 style={{ margin: '12px 0 10px', fontSize: 34, fontWeight: 800, lineHeight: 1.15 }}>
                When a Hospital Stays Silent, <span style={{ color: '#0b6e65' }}>GoldenHour AI</span> Recovers the Handoff.
              </h1>
              <p style={{ margin: '0 0 18px', maxWidth: 820, fontSize: 14.5, lineHeight: 1.55, color: '#334155' }}>
                Built around the <strong>5-workspace PS 22 specification</strong>: atomic unit dispatch (never blocked by hospital replies),
                expiring 4-layer readiness (fictional <strong>SIM-A / SIM-B / SIM-C</strong> separate from read-only Telangana directory names),
                separate <strong>Pilot vs. EMT</strong> permissions with live repeated <strong>NEWS2</strong> telemetry, mid-trip withdrawal recovery,
                and explicit clinical handover acknowledgement.
              </p>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
                <button onClick={() => setRole('dispatcher')} className="btn-neon-primary" style={{ padding: '11px 18px', borderRadius: 12, fontWeight: 800, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                  Launch Dispatcher Command <ArrowRight size={15} />
                </button>
                <button onClick={() => setRole('public')} className="btn-gold" style={{ padding: '11px 18px', borderRadius: 12, fontWeight: 800, cursor: 'pointer' }}>
                  Send Test SOS (B1–B4)
                </button>
              </div>
            </section>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(245px, 1fr))', gap: 14 }}>
              {ROLES.map((r) => {
                const Icon = r.icon;
                return (
                  <button
                    key={r.id}
                    onClick={() => setRole(r.id)}
                    className="neon-glass neon-glass-hover"
                    style={{ textAlign: 'left', padding: 20, cursor: 'pointer', display: 'flex', flexDirection: 'column', gap: 10 }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <div style={{ width: 44, height: 44, borderRadius: 13, background: r.gradient, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#fff' }}>
                        <Icon size={22} />
                      </div>
                      <span className="gold-pill" style={{ fontSize: 10, fontWeight: 800, padding: '3px 8px', borderRadius: 999 }}>{r.badge}</span>
                    </div>
                    <div style={{ fontWeight: 800, fontSize: 16, color: '#0f172a' }}>{r.title}</div>
                    <div style={{ fontSize: 12.5, color: '#475569', lineHeight: 1.45 }}>{r.subtitle}</div>
                    <div style={{ marginTop: 'auto', fontSize: 12, fontWeight: 800, color: '#0b6e65' }}>Open Workspace →</div>
                  </button>
                );
              })}
            </div>
          </div>
        ) : role === 'public' ? (
          <PublicSosPanel />
        ) : role === 'dispatcher' ? (
          <DispatcherPanel />
        ) : role === 'crew' ? (
          <CrewPanel />
        ) : role === 'hospital' ? (
          <HospitalPanel />
        ) : (
          <AdminPanel />
        )}
      </div>
    </div>
  );
}
