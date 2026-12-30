import { useCallback, useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  HeartPulse,
  Lock,
  RefreshCw,
  ShieldAlert,
} from 'lucide-react';
import {
  ackHandover,
  connectLiveEvents,
  fetchDirectory,
  fetchIncidents,
  loginTestRole,
  receiveHandover,
  replyReadiness,
  updateFacilityResource,
  updatePreparation,
} from '../../api/v2Client';

const SIM_ACCOUNTS = [
  { id: 'SIM-A', user: 'hosp_a', pin: '3301', label: 'SIM-A · North Response (Stale 800s)' },
  { id: 'SIM-B', user: 'hosp_b', pin: '3302', label: 'SIM-B · West Trauma (Fresh)' },
  { id: 'SIM-C', user: 'hosp_c', pin: '3303', label: 'SIM-C · Central Medical (Fresh)' },
];

export default function HospitalPanel() {
  const [selectedSim, setSelectedSim] = useState(SIM_ACCOUNTS[1]); // default SIM-B
  const [session, setSession] = useState(null);
  const [directory, setDirectory] = useState([]);
  const [incidents, setIncidents] = useState([]);
  const [clinicianName, setClinicianName] = useState('Dr. Anitha (ER Lead)');
  const [verbalFallback, setVerbalFallback] = useState(false);
  const [simOffsetMs, setSimOffsetMs] = useState(0);
  const [tickNow, setTickNow] = useState(Date.now());
  const [liveMode, setLiveMode] = useState('polling_fallback');
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    const t = setInterval(() => setTickNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);

  const remainingSec = (deadlineIso) => {
    if (!deadlineIso) return null;
    const ms = new Date(deadlineIso).getTime() - (tickNow + simOffsetMs);
    return Math.max(0, Math.ceil(ms / 1000));
  };

  useEffect(() => {
    loginTestRole(`hosp_${selectedSim.id}`, selectedSim.user, selectedSim.pin)
      .then((res) => setSession({ token: res.access_token, user: res.user }))
      .catch((err) => setError(err.message));
  }, [selectedSim]);

  const refresh = useCallback(async () => {
    if (!session?.token) return;
    try {
      const [dirRes, incRes] = await Promise.all([
        fetchDirectory(),
        fetchIncidents(session.token),
      ]);
      setDirectory(dirRes.fictional_test_facilities || []);
      setIncidents(incRes.incidents || []);
      if (incRes.sim_now) {
        setSimOffsetMs(new Date(incRes.sim_now).getTime() - Date.now());
      }
      setError('');
    } catch (err) {
      setError(err.message);
    }
  }, [session?.token]);

  const refreshRef = useRef(refresh);
  refreshRef.current = refresh;

  useEffect(() => {
    if (!session?.token) return;
    refreshRef.current();
    const disconnect = connectLiveEvents(
      session.token,
      (ev) => {
        if (ev?.type === 'state_changed') refreshRef.current();
      },
      setLiveMode
    );
    return () => disconnect();
  }, [session?.token]);

  useEffect(() => {
    if (!session?.token) return;
    const timer = setInterval(() => refreshRef.current(), liveMode === 'ws_connected' ? 15000 : 6000);
    return () => clearInterval(timer);
  }, [session?.token, liveMode]);

  const myFacility = directory.find((d) => d.facility_id === selectedSim.id) || null;

  // Live P0.3 Proof: Try reading a fake/other facility resource update → 403!
  const testCrossHospitalWriteForbidden = async () => {
    const other = selectedSim.id === 'SIM-B' ? 'SIM-C' : 'SIM-B';
    try {
      await updateFacilityResource(session.token, other, {
        resource_type: 'ICU',
        status_value: '0 available',
        freshness_seconds: 300,
      });
    } catch (err) {
      setNotice(`Isolation check passed (${err.status}): ${err.message}`);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      {/* Facility Selector */}
      <div className="neon-glass" style={{ padding: '10px 16px', display: 'flex', flexWrap: 'wrap', gap: 8, justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
          {SIM_ACCOUNTS.map((s) => (
            <button
              key={s.id}
              onClick={() => setSelectedSim(s)}
              className={selectedSim.id === s.id ? 'btn-neon-primary' : ''}
              style={{
                padding: '7px 12px',
                borderRadius: 10,
                border: selectedSim.id === s.id ? 'none' : '1px solid #cbd5e1',
                background: selectedSim.id === s.id ? undefined : '#fff',
                fontWeight: 700,
                fontSize: 11.5,
                cursor: 'pointer',
              }}
            >
              {s.label}
            </button>
          ))}
        </div>
        <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
          <span style={{ fontSize: 10.5, fontWeight: 800, padding: '3px 8px', borderRadius: 999, background: liveMode === 'ws_connected' ? '#dcfce7' : '#f1f5f9', color: liveMode === 'ws_connected' ? '#166534' : '#475569' }}>
            {liveMode === 'ws_connected' ? '● LIVE WS' : '○ POLL 4S'}
          </span>
          <button onClick={testCrossHospitalWriteForbidden} style={{ padding: '6px 10px', borderRadius: 9, border: '1px solid #991b1b', background: '#fef2f2', color: '#991b1b', fontSize: 11, fontWeight: 700, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 4 }}>
            <Lock size={12} /> Test Cross-Hospital 403
          </button>
          <button onClick={refresh} style={{ padding: '6px 9px', borderRadius: 9, border: '1px solid #cbd5e1', background: '#fff', cursor: 'pointer' }}>
            <RefreshCw size={13} />
          </button>
        </div>
      </div>

      {notice && <div style={{ background: '#ecf7f5', border: '1px solid #0b6e65', color: '#0b6e65', padding: '8px 12px', borderRadius: 10, fontSize: 12.5, fontWeight: 700 }}>{notice}</div>}
      {error && <div style={{ background: '#fef2f2', border: '1px solid #ef4444', color: '#991b1b', padding: '8px 12px', borderRadius: 10, fontSize: 12.5, fontWeight: 700 }}>{error}</div>}

      {/* H1: Facility & Resource Board (expiring availability separate from permanent capability!) */}
      {myFacility && (
        <div className="neon-glass" style={{ padding: 16 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8, marginBottom: 10 }}>
            <div>
              <h3 style={{ margin: 0, fontSize: 15, fontWeight: 800 }}>H1 · {myFacility.name} (FICTIONAL TEST NODE)</h3>
              <div style={{ fontSize: 11, color: '#64748b' }}>
                Permanent capability: <strong>{(myFacility.permanent_capabilities || []).join(', ')}</strong>
              </div>
            </div>
            <button onClick={async () => { await updateFacilityResource(session.token, selectedSim.id, { resource_type: 'ICU', status_value: '4 available (refreshed)', freshness_seconds: 300 }); setNotice(`${selectedSim.id} ICU availability refreshed (300s expiry).`); await refresh(); }} className="btn-gold" style={{ padding: '6px 12px', borderRadius: 9, fontSize: 11.5, fontWeight: 800, cursor: 'pointer' }}>
              Refresh ICU Availability (300s TTL)
            </button>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))', gap: 8 }}>
            {Object.entries(myFacility.resources || {}).map(([rtype, info]) => (
              <div key={rtype} style={{ padding: '9px 11px', borderRadius: 10, border: info.expired ? '1.5px solid #dc2626' : '1px solid #cbd5e1', background: info.expired ? '#fef2f2' : '#fff' }}>
                <div style={{ fontWeight: 800, fontSize: 12 }}>{rtype}</div>
                <div style={{ fontSize: 11.5, color: info.expired ? '#991b1b' : '#0b6e65', fontWeight: 700 }}>{info.value}</div>
                <div style={{ fontSize: 9.5, color: '#64748b' }}>Age: {info.age_seconds}s · By: {info.verified_by}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* H2–H4: Incoming Requests, Prep Board & Handover Passport */}
      {incidents.length === 0 ? (
        <div className="neon-glass" style={{ padding: 28, textAlign: 'center', color: '#64748b' }}>
          <Building2 size={32} color="#d97706" style={{ marginBottom: 8 }} />
          <div style={{ fontWeight: 800, color: '#1c1917' }}>No incoming readiness requests for {selectedSim.id}</div>
          <div style={{ fontSize: 12, marginTop: 4 }}>Note: {selectedSim.id} only sees patients where it received a request or is confirmed (org-isolated).</div>
        </div>
      ) : (
        incidents.map((inc) => {
          const reqs = inc.readiness_requests || [];
          const handovers = inc.handovers || [];
          const pat = inc.patients?.[0];
          return (
            <div key={inc.incident_id} className="neon-glass" style={{ padding: 16 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8, marginBottom: 10 }}>
                <div>
                  <h3 style={{ margin: 0, fontSize: 15, fontWeight: 800 }}>H2–H4 · Case {inc.incident_id} ({pat?.alias || 'Patient'})</h3>
                  {pat && (
                    <div style={{ fontSize: 11.5, color: '#334155' }}>
                      Needs v{pat.needs_version}: <strong>{(pat.required_capabilities || []).join(', ')}</strong> · NEWS2: <strong>{pat.latest_news2_score ?? 'Pending'}</strong> ({pat.latest_news2_label || '—'})
                    </div>
                  )}
                </div>
                {inc.medication_alert && (
                  <span style={{ background: '#fff7ed', border: '1px solid #ea580c', color: '#9a3412', fontSize: 11, fontWeight: 800, padding: '4px 9px', borderRadius: 8 }}>
                    <ShieldAlert size={12} style={{ verticalAlign: 'middle' }} /> {inc.medication_alert.generic_name}
                  </span>
                )}
              </div>

              {reqs.map((r) => {
                const isBackup = r.request_kind === 'warm_backup';
                const secs = ['pending', 'reconfirm_pending'].includes(r.status) ? remainingSec(r.deadline_at) : null;
                return (
                <div key={r.request_id} style={{ border: r.status === 'reconfirm_pending' ? '2px solid #dc2626' : isBackup ? '2px solid #d97706' : '1px solid #cbd5e1', borderRadius: 12, padding: 13, marginBottom: 10, background: r.status === 'reconfirm_pending' ? '#fef2f2' : isBackup ? '#fffbeb' : '#fff' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8, marginBottom: 8, alignItems: 'center' }}>
                    <div style={{ fontSize: 12.5 }}>
                      {isBackup && (
                        <span style={{ background: '#d97706', color: '#fff', fontSize: 10.5, fontWeight: 800, padding: '2px 8px', borderRadius: 999, marginRight: 6 }}>
                          WARM BACKUP STANDBY — NOT A RESERVED BED
                        </span>
                      )}
                      {r.status === 'reconfirm_pending' && (
                        <span style={{ background: '#dc2626', color: '#fff', fontSize: 10.5, fontWeight: 800, padding: '2px 8px', borderRadius: 999, marginRight: 6 }}>
                          PRIMARY WITHDREW — RECONFIRM NOW
                        </span>
                      )}
                      <strong>{r.request_id}</strong> · Status: <strong>{r.status.toUpperCase()}</strong> (needs v{r.needs_version}) · Prep: <strong>{r.preparation_state}</strong>
                      {r.reason && <div style={{ fontSize: 11.5, color: '#64748b', marginTop: 2 }}>{r.reason}</div>}
                    </div>
                    {secs != null && (
                      <div style={{ background: secs <= 10 ? '#dc2626' : '#0e2433', color: '#fde68a', fontWeight: 900, fontSize: 14, padding: '5px 11px', borderRadius: 10 }}>
                        {secs}s left
                      </div>
                    )}
                  </div>
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                    <button onClick={async () => { try { await replyReadiness(session.token, r.request_id, { decision: 'accepted', reason: isBackup ? 'Warm backup standby confirmed (NOT a reserved bed)' : 'ER & team confirmed', needs_version: pat?.needs_version }); setNotice(isBackup ? `${selectedSim.id} ACCEPTED warm backup standby.` : `${selectedSim.id} ACCEPTED ${r.request_id}.`); await refresh(); } catch (e) { setError(e.message); } }} style={{ padding: '9px 14px', borderRadius: 10, border: 'none', background: '#0b6e65', color: '#fff', fontSize: 12.5, fontWeight: 800, cursor: 'pointer' }}>
                      {r.status === 'reconfirm_pending' ? 'Reconfirm Accept' : isBackup ? 'Accept Standby' : 'Accept'}
                    </button>
                    <button onClick={async () => { try { await replyReadiness(session.token, r.request_id, { decision: 'need_info', reason: 'Need updated vitals and ETA', needs_version: pat?.needs_version }); setNotice(`${selectedSim.id} requested more information.`); await refresh(); } catch (e) { setError(e.message); } }} style={{ padding: '9px 12px', borderRadius: 10, border: '1px solid #0284c7', background: '#e0f2fe', color: '#075985', fontSize: 12, fontWeight: 700, cursor: 'pointer' }}>
                      Need Info
                    </button>
                    <button onClick={async () => { try { await replyReadiness(session.token, r.request_id, { decision: 'limited', reason: 'Blood Bank temporarily unavailable', constraints: ['Blood Bank'], needs_version: pat?.needs_version }); setNotice(`${selectedSim.id} replied LIMITED (missing Blood Bank).`); await refresh(); } catch (e) { setError(e.message); } }} style={{ padding: '9px 12px', borderRadius: 10, border: '1px solid #d97706', background: '#fffbeb', color: '#92400e', fontSize: 12, fontWeight: 700, cursor: 'pointer' }}>
                      Limited (No Blood Bank)
                    </button>
                    <button onClick={async () => { try { await replyReadiness(session.token, r.request_id, { decision: 'declined', reason: 'All trauma bays occupied' }); setNotice(`${selectedSim.id} DECLINED.`); await refresh(); } catch (e) { setError(e.message); } }} style={{ padding: '9px 12px', borderRadius: 10, border: '1px solid #cbd5e1', background: '#fff', fontSize: 12, fontWeight: 700, cursor: 'pointer' }}>
                      Decline
                    </button>
                    {!isBackup && (
                      <>
                        <button onClick={async () => { try { await updatePreparation(session.token, r.request_id, { preparation_state: 'ready', prep_owner: `${selectedSim.id} Trauma Lead` }); setNotice('Preparation confirmed independently.'); await refresh(); } catch (e) { setError(e.message); } }} style={{ padding: '9px 12px', borderRadius: 10, border: '1px solid #0b6e65', background: '#ecf7f5', color: '#0b6e65', fontSize: 12, fontWeight: 700, cursor: 'pointer' }}>
                          Confirm Prep Ready
                        </button>
                        <button onClick={async () => { try { const res = await replyReadiness(session.token, r.request_id, { decision: 'withdrawn', reason: 'Critical CT/ICU outage mid-trip!' }); setNotice(res.backup_reconfirm_triggered ? `${selectedSim.id} WITHDREW — Warm backup ${res.backup_reconfirm_triggered} asked to RECONFIRM!` : `${selectedSim.id} WITHDREW mid-trip — no warm backup, search again!`); await refresh(); } catch (e) { setError(e.message); } }} style={{ padding: '9px 12px', borderRadius: 10, border: '1px solid #b91c1c', background: '#fef2f2', color: '#991b1b', fontSize: 12, fontWeight: 800, cursor: 'pointer' }}>
                          <AlertTriangle size={12} style={{ verticalAlign: 'middle' }} /> Withdraw Mid-Trip
                        </button>
                      </>
                    )}
                  </div>
                </div>
                );
              })}

              {/* H4: Handover Passport */}
              {handovers.map((h) => (
                <div key={h.handover_id} style={{ border: '1.5px solid #0b6e65', borderRadius: 12, padding: 11, background: '#ecf7f5', marginTop: 8 }}>
                  <div style={{ fontWeight: 800, fontSize: 12.5, color: '#0b6e65', marginBottom: 4 }}>
                    <HeartPulse size={13} style={{ verticalAlign: 'middle' }} /> H4 · Handover Passport {h.handover_id} (v{h.packet_version}) — {h.status.toUpperCase()}
                  </div>
                  <div style={{ fontSize: 11, color: '#0f172a', marginBottom: 6 }}>
                    NEWS2: <strong>{h.packet_json?.latest_news2_score ?? '—'}</strong> · Interventions: {(h.packet_json?.interventions || []).join('; ') || 'None'}
                    {h.receiving_clinician && <div><CheckCircle2 size={12} style={{ verticalAlign: 'middle' }} /> Handover acknowledged by <strong>{h.receiving_clinician}</strong> {h.verbal_fallback ? '(verified verbal fallback)' : ''}</div>}
                  </div>
                  {h.status !== 'acknowledged' && (
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center' }}>
                      <button onClick={async () => { await receiveHandover(session.token, h.handover_id); setNotice('Packet receipt recorded (clinical handover still pending!).'); await refresh(); }} style={{ padding: '5px 9px', borderRadius: 8, border: '1px solid #0b6e65', background: '#fff', fontSize: 11, fontWeight: 700, cursor: 'pointer' }}>
                        1. Mark Received
                      </button>
                      <input value={clinicianName} onChange={(e) => setClinicianName(e.target.value)} placeholder="Receiving clinician" style={{ padding: '5px 8px', borderRadius: 7, border: '1px solid #cbd5e1', fontSize: 11.5 }} />
                      <label style={{ fontSize: 11, display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                        <input type="checkbox" checked={verbalFallback} onChange={(e) => setVerbalFallback(e.target.checked)} /> Verbal fallback
                      </label>
                      <button onClick={async () => { await ackHandover(session.token, h.handover_id, { receiving_clinician: clinicianName, verbal_fallback: verbalFallback }); setNotice('Clinical handover acknowledged — vehicle can now be released!'); await refresh(); }} style={{ padding: '5px 10px', borderRadius: 8, border: 'none', background: '#0b6e65', color: '#fff', fontSize: 11, fontWeight: 800, cursor: 'pointer' }}>
                        2. Ack Clinical Handover
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          );
        })
      )}
    </div>
  );
}
