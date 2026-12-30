import { useCallback, useEffect, useState } from 'react';
import { BarChart3, Building2, Download, History, ShieldCheck } from 'lucide-react';
import {
  exportAudit,
  fetchAnalytics,
  fetchDirectory,
  fetchEvents,
  loginTestRole,
} from '../../api/v2Client';

export default function AdminPanel() {
  const [session, setSession] = useState(null);
  const [directory, setDirectory] = useState({ official_directory_readonly: [], fictional_test_facilities: [] });
  const [analytics, setAnalytics] = useState(null);
  const [events, setEvents] = useState([]);
  const [error, setError] = useState('');

  useEffect(() => {
    loginTestRole('admin', 'admin1', '9900')
      .then((res) => setSession({ token: res.access_token, user: res.user }))
      .catch((err) => setError(err.message));
  }, []);

  const refresh = useCallback(async () => {
    if (!session?.token) return;
    try {
      const [dir, an, ev] = await Promise.all([
        fetchDirectory(),
        fetchAnalytics(session.token),
        fetchEvents(session.token, 0),
      ]);
      setDirectory(dir);
      setAnalytics(an);
      setEvents((ev.events || []).slice(-30).reverse());
      setError('');
    } catch (err) {
      setError(err.message);
    }
  }, [session?.token]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const handleExport = async () => {
    try {
      const data = await exportAudit(session.token);
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `goldenhour_audit_${Date.now()}.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      {error && <div style={{ background: '#fef2f2', border: '1px solid #ef4444', color: '#991b1b', padding: 10, borderRadius: 10 }}>{error}</div>}

      {/* A2: Delay & Coverage Analytics (PII-Free) */}
      <div className="neon-glass" style={{ padding: 18 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8, marginBottom: 12 }}>
          <h3 style={{ margin: 0, fontSize: 16, fontWeight: 800 }}>
            <BarChart3 size={16} style={{ verticalAlign: 'middle' }} /> A2 · Stage Delay Analytics (PII-Free Test Metrics)
          </h3>
          <button onClick={handleExport} className="btn-gold" style={{ padding: '7px 12px', borderRadius: 9, fontSize: 11.5, fontWeight: 800, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 5 }}>
            <Download size={13} /> Export Audit JSON
          </button>
        </div>

        {analytics && (
          <>
            {analytics.capabilities && (
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginBottom: 12 }}>
                {Object.entries(analytics.capabilities).map(([k, v]) => (
                  <span key={k} style={{ background: '#0e2433', color: '#fde68a', fontSize: 11, fontWeight: 700, padding: '4px 10px', borderRadius: 999 }}>
                    {k.replaceAll('_', ' ').toUpperCase()}: {String(v)}
                  </span>
                ))}
              </div>
            )}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(145px, 1fr))', gap: 10, marginBottom: 12 }}>
              {Object.entries(analytics.counts || {}).map(([k, v]) => (
                <div key={k} style={{ background: '#fff', border: '1px solid #e2e8f0', borderRadius: 12, padding: 12 }}>
                  <div style={{ fontSize: 10.5, fontWeight: 700, color: '#64748b', textTransform: 'uppercase' }}>{k.replaceAll('_', ' ')}</div>
                  <div style={{ fontSize: 22, fontWeight: 800, color: '#0f172a' }}>{v}</div>
                </div>
              ))}
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 10 }}>
              {Object.entries(analytics.intervals_seconds || {}).map(([k, v]) => (
                <div key={k} style={{ background: '#ecf7f5', border: '1px solid #b8ded9', borderRadius: 12, padding: 11, fontSize: 12 }}>
                  <strong style={{ color: '#0b6e65' }}>{k.replaceAll('_', ' ').toUpperCase()}</strong>
                  <div>Median: <strong>{v.median ?? '—'}s</strong> · P90: <strong>{v.p90 ?? '—'}s</strong> (n={v.n})</div>
                </div>
              ))}
            </div>
          </>
        )}
      </div>

      {/* A1: Directory Hygiene (Real Read-Only vs Fictional SIM-A/B/C) */}
      <div className="neon-glass" style={{ padding: 18 }}>
        <h3 style={{ margin: '0 0 6px', fontSize: 15, fontWeight: 800 }}>
          <Building2 size={15} style={{ verticalAlign: 'middle' }} /> A1 · Hyderabad Facility Directory (Read-Only Official Seed)
        </h3>
        <div style={{ fontSize: 11.5, color: '#64748b', marginBottom: 10 }}>
          Published bed strength is descriptive DME data — <strong>never</strong> live vacancy. Outbound requests are disabled until institutional onboarding.
        </div>
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 11.5 }}>
            <thead>
              <tr style={{ background: '#0e2433', color: '#fff' }}>
                <th style={{ padding: '6px 8px', textAlign: 'left' }}>ID</th>
                <th style={{ padding: '6px 8px', textAlign: 'left' }}>Facility Name</th>
                <th style={{ padding: '6px 8px', textAlign: 'left' }}>Published Beds [10]</th>
                <th style={{ padding: '6px 8px', textAlign: 'left' }}>Outbound</th>
                <th style={{ padding: '6px 8px', textAlign: 'left' }}>Live Capacity</th>
              </tr>
            </thead>
            <tbody>
              {(directory.official_directory_readonly || []).map((f) => (
                <tr key={f.facility_id} style={{ borderBottom: '1px solid #e2e8f0' }}>
                  <td style={{ padding: '5px 8px', fontWeight: 700 }}>{f.facility_id}</td>
                  <td style={{ padding: '5px 8px' }}>{f.name}</td>
                  <td style={{ padding: '5px 8px' }}>{f.published_bed_strength ?? 'Not confirmed'}</td>
                  <td style={{ padding: '5px 8px', color: '#991b1b', fontWeight: 700 }}>DISABLED</td>
                  <td style={{ padding: '5px 8px', color: '#64748b' }}>{f.live_capacity}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Immutable Audit Trail */}
      <div className="neon-glass" style={{ padding: 18 }}>
        <h3 style={{ margin: '0 0 8px', fontSize: 15, fontWeight: 800 }}>
          <History size={15} style={{ verticalAlign: 'middle' }} /> Immutable Append-Only Audit Timeline (Recent 30)
        </h3>
        <div style={{ fontSize: 11, color: '#64748b', marginBottom: 8 }}>
          <ShieldCheck size={12} style={{ verticalAlign: 'middle' }} /> Zero raw clinical text or PII logged in analytics/audit events.
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 5, maxHeight: 280, overflowY: 'auto' }}>
          {events.map((ev) => (
            <div key={ev.event_id} style={{ background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 8, padding: '6px 9px', fontSize: 11 }}>
              <strong>#{ev.seq_id} {ev.action}</strong> · {ev.actor_role} ({ev.org_id}) {ev.incident_id ? `· ${ev.incident_id}` : ''} {ev.next_state ? `→ ${ev.next_state}` : ''}
              <span style={{ color: '#64748b', float: 'right' }}>{new Date(ev.created_at).toLocaleTimeString()}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
