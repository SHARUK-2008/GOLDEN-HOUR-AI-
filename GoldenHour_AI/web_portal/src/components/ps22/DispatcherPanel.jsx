import { useCallback, useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Ambulance,
  Building2,
  CheckCircle2,
  Clock,
  Link2,
  PhoneCall,
  PlusCircle,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  TimerReset,
  Users,
} from 'lucide-react';
import {
  ackTask,
  addPatientSlot,
  advanceSimClock,
  claimIncident,
  closePatient,
  confirmDestination,
  connectLiveEvents,
  createAssignment,
  createFamilyLink,
  createManualPhoneReport,
  fetchIncidents,
  fetchTasks,
  fetchUnits,
  getRoleSession,
  linkReports,
  loginTestRole,
  resetSimulation,
  resolveTask,
  revokeFamilyLink,
  sendReadinessRequests,
  sendWarmBackup,
  simulateHospitalCall,
  updateFamilyDelivery,
} from '../../api/v2Client';
import HyderabadLiveMap from './HyderabadLiveMap';

const badgeStyle = (bg, color, border) => ({
  display: 'inline-block',
  padding: '2px 8px',
  borderRadius: 999,
  fontSize: 10.5,
  fontWeight: 800,
  background: bg,
  color,
  border: `1px solid ${border}`,
  textTransform: 'uppercase',
  letterSpacing: 0.4,
});

export default function DispatcherPanel() {
  const [session, setSession] = useState(() => getRoleSession('dispatcher'));
  const [incidents, setIncidents] = useState([]);
  const [units, setUnits] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [simNow, setSimNow] = useState('');
  const [simOffsetMs, setSimOffsetMs] = useState(0);
  const [tickNow, setTickNow] = useState(Date.now());
  const [autoBackup, setAutoBackup] = useState(true);
  const [liveMode, setLiveMode] = useState('polling_fallback');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    const t = setInterval(() => setTickNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);

  const remainingSec = (iso) => {
    if (!iso) return null;
    return Math.max(0, Math.ceil((new Date(iso).getTime() - (tickNow + simOffsetMs)) / 1000));
  };
  const [error, setError] = useState('');
  const [familyLinkOut, setFamilyLinkOut] = useState(null);

  // Manual phone report state (D1 — works even if ASR/AI is disabled!)
  const [showPhoneForm, setShowPhoneForm] = useState(false);
  const [phoneText, setPhoneText] = useState('Bike crash near Punjagutta flyover, two injured, bleeding, patient on warfarin');
  const [phoneLandmark, setPhoneLandmark] = useState('Punjagutta flyover');
  const [phoneCarriageway, setPhoneCarriageway] = useState('Eastbound');
  const [phoneVictims, setPhoneVictims] = useState(2);

  useEffect(() => {
    if (!session) {
      loginTestRole('dispatcher', 'dispatcher1', '1122')
        .then((res) => setSession({ token: res.access_token, user: res.user }))
        .catch((err) => setError(err.message));
    }
  }, [session]);

  const refresh = useCallback(async () => {
    if (!session?.token) return;
    try {
      const [incRes, unitRes, taskRes] = await Promise.all([
        fetchIncidents(session.token),
        fetchUnits(session.token),
        fetchTasks(session.token),
      ]);
      setIncidents(incRes.incidents || []);
      setSimNow(incRes.sim_now || '');
      if (incRes.sim_now) {
        setSimOffsetMs(new Date(incRes.sim_now).getTime() - Date.now());
      }
      setUnits(unitRes.units || []);
      setTasks(taskRes.tasks || []);
      setSelectedId((prev) => prev || ((incRes.incidents || []).length > 0 ? incRes.incidents[0].incident_id : null));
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
    // WebSocket pushes instant updates; slow fallback poll prevents saturating remote DB.
    const timer = setInterval(() => refreshRef.current(), liveMode === 'ws_connected' ? 15000 : 6000);
    return () => clearInterval(timer);
  }, [session?.token, liveMode]);

  const active = incidents.find((i) => i.incident_id === selectedId) || incidents[0] || null;
  const openTasks = tasks.filter((t) => t.status !== 'resolved');

  const flash = (msg) => {
    setNotice(msg);
    setTimeout(() => setNotice(''), 5500);
  };

  const handleCreatePhoneReport = async (e) => {
    e.preventDefault();
    try {
      const res = await createManualPhoneReport(session.token, {
        client_event_id: `PHONE-${Date.now()}`,
        source: 'phone_manual',
        language: 'en',
        raw_transcript: phoneText,
        latitude: 17.4235,
        longitude: 78.4508,
        accuracy_m: 18,
        landmark: phoneLandmark,
        carriageway: phoneCarriageway,
        travel_direction: 'Toward Secunderabad',
        victim_count_reported: Number(phoneVictims) || 1,
      });
      setSelectedId(res.incident_id);
      setShowPhoneForm(false);
      flash(`Phone report created ${res.incident_id} (Safety Gate: ${res.safety_gate?.verdict})`);
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleAssignUnit = async (unitId) => {
    if (!active) return;
    try {
      const res = await createAssignment(session.token, {
        incident_id: active.incident_id,
        unit_id: unitId,
        ttl_seconds: 90,
      });
      flash(`Offer ${res.assignment_id} sent to ${unitId} (90s timer) — switch to Crew → select ${unitId} → Accept.`);
      await refresh();
    } catch (err) {
      setError(`Assignment blocked: ${err.message}`);
    }
  };

  // Live P0.2 Proof: fire 2 simultaneous assignments to the SAME unit!
  const handleDoubleAssignRaceTest = async (unitId) => {
    if (!active) return;
    const results = await Promise.allSettled([
      createAssignment(session.token, { incident_id: active.incident_id, unit_id: unitId, ttl_seconds: 90 }),
      createAssignment(session.token, { incident_id: active.incident_id, unit_id: unitId, ttl_seconds: 90 }),
    ]);
    const ok = results.filter((r) => r.status === 'fulfilled').length;
    const blocked = results.filter((r) => r.status === 'rejected').map((r) => `${r.reason.status || ''} ${r.reason.message}`);
    flash(`Race test on ${unitId}: ${ok} succeeded, ${blocked.length} blocked (${blocked.join('; ')})`);
    await refresh();
  };

  const handleParallelHospitalRequests = async (patientId) => {
    try {
      const res = await sendReadinessRequests(session.token, {
        patient_id: patientId,
        facility_ids: ['SIM-A', 'SIM-B', 'SIM-C'],
        ttl_seconds: 45,
      });
      flash(`Sent ${res.created.length} capped parallel requests (SIM-A stale, SIM-B fresh, SIM-C fresh).`);
      await refresh();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleVoiceSpoofTest = async (patientId) => {
    try {
      await confirmDestination(session.token, patientId, {
        facility_id: 'SIM-C',
        reason: 'Caller voice asked to reroute',
        voice_only_origin: true,
      });
    } catch (err) {
      flash(`Security check passed (${err.status}): ${err.message}`);
    }
  };

  const handleCreateFamilyLink = async () => {
    if (!active) return;
    try {
      const res = await createFamilyLink(session.token, {
        incident_id: active.incident_id,
        recipient_label: 'Verified Family Contact (Test)',
        verified_contact: '+91-TEST-000000',
        ttl_minutes: 60,
      });
      setFamilyLinkOut(res);
      flash(`Family link queued (${res.link_id}) — delivery NOT yet confirmed!`);
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      {/* Simulation Clock & Quick Demo Bar */}
      <div className="neon-glass" style={{ padding: '10px 16px', display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
          <span style={badgeStyle('#fef3c7', '#92400e', '#f59e0b')}>DISPATCHER SESSION</span>
          <span style={badgeStyle(liveMode === 'ws_connected' ? '#dcfce7' : '#f1f5f9', liveMode === 'ws_connected' ? '#166534' : '#475569', '#cbd5e1')}>
            {liveMode === 'ws_connected' ? '● LIVE WS' : '○ POLL 6S'}
          </span>
          <span style={{ fontSize: 12, fontWeight: 700, color: '#1c1917' }}>
            {session?.user?.display_name || 'Signing in...'}
          </span>
          {simNow && (
            <span style={{ fontSize: 11, color: '#57534e' }}>
              <Clock size={12} style={{ verticalAlign: 'middle' }} /> Sim Clock: {new Date(simNow).toLocaleTimeString()}
            </span>
          )}
        </div>
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
          <button onClick={() => setShowPhoneForm((v) => !v)} className="btn-neon-primary" style={{ padding: '6px 12px', borderRadius: 10, fontSize: 11.5, fontWeight: 700, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 5 }}>
            <PhoneCall size={13} /> New Phone Report
          </button>
          <button onClick={async () => { const r = await advanceSimClock(session.token, 95); flash(`Clock +95s → expired offers: ${r.expired_offers}, expired requests: ${r.expired_requests}`); await refresh(); }} style={{ padding: '6px 10px', borderRadius: 10, border: '1px solid #d97706', background: '#fffbeb', color: '#92400e', fontSize: 11.5, fontWeight: 700, cursor: 'pointer' }}>
            +95s (Crew Expiry)
          </button>
          <button onClick={async () => { const r = await advanceSimClock(session.token, 50); flash(`Clock +50s → expired offers: ${r.expired_offers}, expired requests: ${r.expired_requests}`); await refresh(); }} style={{ padding: '6px 10px', borderRadius: 10, border: '1px solid #d97706', background: '#fffbeb', color: '#92400e', fontSize: 11.5, fontWeight: 700, cursor: 'pointer' }}>
            +50s (Hosp Timeout)
          </button>
          <button onClick={async () => { const r = await resetSimulation(session.token, true); setSelectedId(r.sample_incident_id || null); flash(`Demo reset! Loaded sample case ${r.sample_incident_id} with fictional SIM-A/B/C.`); await refresh(); }} style={{ padding: '7px 12px', borderRadius: 10, border: '1px solid #0b6e65', background: '#ecf7f5', color: '#0b6e65', fontSize: 11.5, fontWeight: 800, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 4 }}>
            <TimerReset size={13} /> Reset + Sample Demo
          </button>
          <button onClick={refresh} style={{ padding: '6px 9px', borderRadius: 10, border: '1px solid #cbd5e1', background: '#fff', cursor: 'pointer' }} title="Refresh">
            <RefreshCw size={13} />
          </button>
        </div>
      </div>

      {/* Persistent Overdue / Escalation Strip (Decision 04) */}
      {openTasks.length > 0 && (
        <div style={{ background: '#fef2f2', border: '1.5px solid #ef4444', borderRadius: 14, padding: '10px 14px' }}>
          <div style={{ fontSize: 11.5, fontWeight: 800, color: '#991b1b', marginBottom: 6, display: 'flex', alignItems: 'center', gap: 6 }}>
            <AlertTriangle size={15} /> OVERDUE &amp; ESCALATION ACTION QUEUE ({openTasks.length}) — Acknowledge Logged Separately From Resolve
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            {openTasks.slice(0, 5).map((t) => (
              <div key={t.task_id} style={{ background: '#fff', border: '1px solid #fecaca', borderRadius: 10, padding: '7px 10px', display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center', justifyContent: 'space-between', fontSize: 11.5 }}>
                <div>
                  <strong>{t.task_type.replaceAll('_', ' ').toUpperCase()}</strong> · <span style={{ color: '#64748b' }}>Owner: {t.owner}</span> · <span style={{ color: '#b91c1c' }}>{t.backup_action}</span>
                  <div><span style={badgeStyle(t.status === 'acknowledged' ? '#fef3c7' : '#fee2e2', t.status === 'acknowledged' ? '#92400e' : '#991b1b', '#fca5a5')}>{t.status}</span> <span style={{ color: '#475569' }}>Case {t.incident_id}</span></div>
                </div>
                <div style={{ display: 'flex', gap: 6 }}>
                  {t.status === 'open' && (
                    <button onClick={async () => { await ackTask(session.token, t.task_id, 'Dispatcher reviewing'); await refresh(); }} style={{ padding: '4px 9px', borderRadius: 8, border: '1px solid #d97706', background: '#fffbeb', fontSize: 11, fontWeight: 700, cursor: 'pointer' }}>
                      Acknowledge
                    </button>
                  )}
                  <button onClick={async () => { await resolveTask(session.token, t.task_id, 'Handled'); await refresh(); }} style={{ padding: '4px 9px', borderRadius: 8, border: '1px solid #0b6e65', background: '#ecf7f5', color: '#0b6e65', fontSize: 11, fontWeight: 700, cursor: 'pointer' }}>
                    Resolve
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {notice && <div style={{ background: '#ecf7f5', border: '1px solid #0b6e65', color: '#0b6e65', padding: '8px 12px', borderRadius: 10, fontSize: 12.5, fontWeight: 700 }}>{notice}</div>}
      {error && <div style={{ background: '#fef2f2', border: '1px solid #ef4444', color: '#991b1b', padding: '8px 12px', borderRadius: 10, fontSize: 12.5, fontWeight: 700 }}>{error}</div>}

      {/* Manual Phone Report Form (D1) */}
      {showPhoneForm && (
        <form onSubmit={handleCreatePhoneReport} className="neon-glass" style={{ padding: 14, display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 10 }}>
          <div style={{ gridColumn: '1 / -1', fontWeight: 800, fontSize: 13 }}>Simulated Incoming Phone Call (Manual Entry — works with AI/ASR disabled)</div>
          <input value={phoneText} onChange={(e) => setPhoneText(e.target.value)} placeholder="Caller's words..." style={{ gridColumn: '1 / -1', padding: '8px 10px', borderRadius: 9, border: '1px solid #cbd5e1' }} />
          <input value={phoneLandmark} onChange={(e) => setPhoneLandmark(e.target.value)} placeholder="Landmark" style={{ padding: '8px 10px', borderRadius: 9, border: '1px solid #cbd5e1' }} />
          <input value={phoneCarriageway} onChange={(e) => setPhoneCarriageway(e.target.value)} placeholder="Carriageway / Side" style={{ padding: '8px 10px', borderRadius: 9, border: '1px solid #cbd5e1' }} />
          <input type="number" min={1} max={10} value={phoneVictims} onChange={(e) => setPhoneVictims(e.target.value)} placeholder="Reported victims" style={{ padding: '8px 10px', borderRadius: 9, border: '1px solid #cbd5e1' }} />
          <button type="submit" className="btn-gold" style={{ padding: '8px 14px', borderRadius: 10, fontWeight: 800, cursor: 'pointer' }}>Create Case</button>
        </form>
      )}

      {/* Live Hyderabad Test Corridor Map (unified inside v2 Dispatcher) */}
      <HyderabadLiveMap
        incident={active}
        units={units}
        hospitals={active?.patients?.[0]?.hospital_comparison || []}
      />

      {/* 3-Column Dispatcher Workspace (D1 | D2+D5 | D3) */}
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(240px, 0.85fr) minmax(360px, 1.5fr) minmax(260px, 0.95fr)', gap: 14, alignItems: 'start' }}>
        {/* Left: D1 Queue */}
        <div className="neon-glass" style={{ padding: 14 }}>
          <h3 style={{ margin: '0 0 10px', fontSize: 14, fontWeight: 800 }}>D1 · Incoming Queue ({incidents.length})</h3>
          {incidents.length === 0 ? (
            <div style={{ fontSize: 12.5, color: '#64748b', padding: 14, textAlign: 'center', border: '1px dashed #cbd5e1', borderRadius: 12 }}>
              No cases yet. Click <strong>New Phone Report</strong> above or submit from the Flutter Public SOS app.
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {incidents.map((inc) => (
                <button
                  key={inc.incident_id}
                  onClick={() => setSelectedId(inc.incident_id)}
                  style={{
                    textAlign: 'left',
                    padding: 10,
                    borderRadius: 12,
                    border: active?.incident_id === inc.incident_id ? '2px solid #d97706' : '1px solid #e2e8f0',
                    background: active?.incident_id === inc.incident_id ? '#fffbeb' : '#fff',
                    cursor: 'pointer',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', gap: 6, marginBottom: 3 }}>
                    <strong style={{ fontSize: 12 }}>{inc.incident_id}</strong>
                    <span style={badgeStyle(inc.safety_verdict === 'ESCALATE' ? '#fee2e2' : '#ecf7f5', inc.safety_verdict === 'ESCALATE' ? '#991b1b' : '#0b6e65', '#e2e8f0')}>{inc.safety_verdict}</span>
                  </div>
                  <div style={{ fontSize: 11.5, color: '#1e293b', fontWeight: 600, marginBottom: 4 }}>{inc.title}</div>
                  <div style={{ fontSize: 10.5, color: '#64748b' }}>
                    Loc: <strong>{inc.location_confidence}</strong> · Owner: {inc.owner_name || 'Unclaimed'} · Patients: {inc.patients.length}
                  </div>
                  {inc.missing_fields?.length > 0 && (
                    <div style={{ fontSize: 10, color: '#b45309', marginTop: 3 }}>Missing: {inc.missing_fields.join(', ')}</div>
                  )}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Center: D2 Verify + D5 Hospital Comparison */}
        <div className="neon-glass" style={{ padding: 14, display: 'flex', flexDirection: 'column', gap: 12 }}>
          {!active ? (
            <div style={{ color: '#64748b', fontSize: 13 }}>Select an incident to inspect verification, patients, and parallel hospital matching.</div>
          ) : (
            <>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
                <div>
                  <h3 style={{ margin: 0, fontSize: 15, fontWeight: 800 }}>D2 · {active.incident_id} — {active.area}</h3>
                  <div style={{ fontSize: 11.5, color: '#64748b' }}>
                    {active.landmark && `Landmark: ${active.landmark} · `}{active.carriageway && `${active.carriageway} · `}Status: <strong>{active.status}</strong> · v{active.version}
                  </div>
                </div>
                <div style={{ display: 'flex', gap: 6 }}>
                  <button onClick={async () => { await claimIncident(session.token, active.incident_id); flash('Incident claimed.'); await refresh(); }} style={{ padding: '5px 10px', borderRadius: 8, border: '1px solid #0b6e65', background: '#ecf7f5', color: '#0b6e65', fontSize: 11.5, fontWeight: 700, cursor: 'pointer' }}>
                    Claim Owner
                  </button>
                  <button onClick={async () => { await addPatientSlot(session.token, active.incident_id, { alias: `Patient ${active.patients.length + 1} (${active.incident_id.slice(-4)})`, required_capabilities: ['ICU'] }); await refresh(); }} style={{ padding: '5px 10px', borderRadius: 8, border: '1px solid #cbd5e1', background: '#fff', fontSize: 11.5, fontWeight: 700, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                    <PlusCircle size={12} /> Add Patient
                  </button>
                </div>
              </div>

              {active.medication_alert && (
                <div style={{ background: '#fff7ed', border: '1.5px solid #ea580c', borderRadius: 10, padding: '8px 11px', fontSize: 11.5, color: '#9a3412', fontWeight: 700 }}>
                  <ShieldAlert size={13} style={{ verticalAlign: 'middle' }} /> {active.medication_alert.relay_message}
                </div>
              )}

              {/* Source Reports (preserved verbatim, never averaged) */}
              <div style={{ background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 10, padding: 10 }}>
                <div style={{ fontSize: 11, fontWeight: 800, color: '#475569', marginBottom: 4 }}>SOURCE REPORTS ({active.reports.length})</div>
                {active.reports.map((r) => (
                  <div key={r.report_id} style={{ fontSize: 11.5, marginBottom: 4 }}>
                    <span style={badgeStyle('#e0f2fe', '#075985', '#bae6fd')}>{r.source}</span>{' '}
                    <span style={{ color: '#0f172a' }}>{r.raw_transcript || '(empty transcript — human review)'}</span>
                    {r.uncertain_fields?.length > 0 && <span style={{ color: '#b45309', fontSize: 10.5 }}> [Uncertain: {r.uncertain_fields.join(', ')}]</span>}
                  </div>
                ))}
              </div>

              {/* Related Candidates (Link / Separate / Undo) */}
              {active.related_candidates?.length > 0 && (
                <div style={{ background: '#fffbeb', border: '1px solid #f59e0b', borderRadius: 10, padding: 10 }}>
                  <div style={{ fontSize: 11, fontWeight: 800, color: '#92400e', marginBottom: 4 }}>
                    <Link2 size={12} style={{ verticalAlign: 'middle' }} /> RELATED REPORT SUGGESTIONS (Never auto-merged)
                  </div>
                  {active.related_candidates.map((c) => (
                    <div key={c.incident_id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 11.5, gap: 8, marginTop: 4 }}>
                      <span><strong>{c.incident_id}</strong>: {c.reason} (score {c.similarity_score})</span>
                      <button onClick={async () => { await linkReports(session.token, active.incident_id, { action: 'link', target_incident_id: c.incident_id, reason: 'Operator verified same crash' }); flash(`Linked ${c.incident_id} (all source reports preserved).`); await refresh(); }} style={{ padding: '3px 8px', borderRadius: 7, border: '1px solid #b45309', background: '#fff', fontSize: 11, fontWeight: 700, cursor: 'pointer' }}>
                        Link
                      </button>
                    </div>
                  ))}
                </div>
              )}

              {/* Per-Patient Hospital Comparison (D5) */}
              {active.patients.map((p) => (
                <div key={p.patient_id} style={{ border: '1px solid #cbd5e1', borderRadius: 12, padding: 10, background: '#fff' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 6, marginBottom: 6 }}>
                    <div>
                      <strong style={{ fontSize: 12.5 }}><Users size={13} style={{ verticalAlign: 'middle' }} /> {p.alias}</strong>{' '}
                      <span style={badgeStyle('#f1f5f9', '#334155', '#cbd5e1')}>needs v{p.needs_version}</span>{' '}
                      <span style={badgeStyle(p.status === 'closed' ? '#dcfce7' : '#fef3c7', p.status === 'closed' ? '#166534' : '#92400e', '#cbd5e1')}>{p.status}</span>
                      {p.latest_news2_score != null && (
                        <> <span style={badgeStyle(p.latest_news2_score >= 5 ? '#fee2e2' : '#ecf7f5', p.latest_news2_score >= 5 ? '#991b1b' : '#0b6e65', '#e2e8f0')}>NEWS2 {p.latest_news2_score} ({p.latest_news2_label}) {p.news2_delta > 0 ? `+${p.news2_delta}↑` : ''}</span></>
                      )}
                      <div style={{ fontSize: 10.5, color: '#475569', marginTop: 2 }}>
                        Required: <strong>{(p.required_capabilities || []).join(', ') || 'None'}</strong> · Destination: <strong>{p.confirmed_facility_id ? `${p.confirmed_facility_id} (v${p.destination_version})` : 'UNRESOLVED'}</strong>
                      </div>
                    </div>
                    <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap', alignItems: 'center' }}>
                      <label style={{ fontSize: 10.5, fontWeight: 700, color: '#92400e', display: 'inline-flex', alignItems: 'center', gap: 4, background: '#fffbeb', padding: '3px 7px', borderRadius: 8, border: '1px solid #f59e0b' }}>
                        <input type="checkbox" checked={autoBackup} onChange={(e) => setAutoBackup(e.target.checked)} /> Warm Backup
                      </label>
                      <button onClick={() => handleParallelHospitalRequests(p.patient_id)} className="btn-gold" style={{ padding: '6px 10px', borderRadius: 8, fontSize: 11, fontWeight: 800, cursor: 'pointer' }}>
                        <Building2 size={12} style={{ verticalAlign: 'middle' }} /> Send Parallel (SIM-A/B/C)
                      </button>
                      {p.confirmed_facility_id && (
                        <button onClick={async () => { try { const r = await sendWarmBackup(session.token, p.patient_id, {}); flash(`Warm backup standby sent to ${r.facility_id} (NOT a reserved bed).`); await refresh(); } catch (e) { setError(e.message); } }} style={{ padding: '6px 9px', borderRadius: 8, border: '1px solid #d97706', background: '#fffbeb', color: '#92400e', fontSize: 11, fontWeight: 800, cursor: 'pointer' }}>
                          Send Warm Backup
                        </button>
                      )}
                      <button onClick={() => handleVoiceSpoofTest(p.patient_id)} style={{ padding: '5px 8px', borderRadius: 8, border: '1px solid #991b1b', background: '#fef2f2', color: '#991b1b', fontSize: 10.5, fontWeight: 700, cursor: 'pointer' }}>
                        Test Voice-Only Block
                      </button>
                      {p.status !== 'closed' && (
                        <button onClick={async () => { try { await closePatient(session.token, p.patient_id); flash(`Closed ${p.alias}.`); await refresh(); } catch (e) { setError(e.message); } }} style={{ padding: '5px 8px', borderRadius: 8, border: '1px solid #0b6e65', background: '#ecf7f5', color: '#0b6e65', fontSize: 10.5, fontWeight: 700, cursor: 'pointer' }}>
                          Close Patient
                        </button>
                      )}
                    </div>
                  </div>

                  {/* 4-Layer Hospital Comparison Table */}
                  <div style={{ overflowX: 'auto' }}>
                    <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 11 }}>
                      <thead>
                        <tr style={{ background: '#0e2433', color: '#fff' }}>
                          <th style={{ padding: '5px 6px', textAlign: 'left' }}>Fictional Node</th>
                          <th style={{ padding: '5px 6px', textAlign: 'left' }}>Fit Status</th>
                          <th style={{ padding: '5px 6px', textAlign: 'left' }}>ETA / Age</th>
                          <th style={{ padding: '5px 6px', textAlign: 'left' }}>Request / Prep</th>
                          <th style={{ padding: '5px 6px', textAlign: 'left' }}>Action</th>
                        </tr>
                      </thead>
                      <tbody>
                        {(p.hospital_comparison || []).map((h) => (
                          <tr key={h.facility_id} style={{ borderBottom: '1px solid #e2e8f0' }}>
                            <td style={{ padding: '5px 6px' }}><strong>{h.facility_id}</strong><div style={{ fontSize: 9.5, color: '#64748b' }}>{h.name}</div></td>
                            <td style={{ padding: '5px 6px' }}>
                              <span style={badgeStyle(
                                h.fit_status === 'confirmed_match' ? '#dcfce7' : h.fit_status === 'excluded_mismatch' ? '#fee2e2' : '#fef3c7',
                                h.fit_status === 'confirmed_match' ? '#166534' : h.fit_status === 'excluded_mismatch' ? '#991b1b' : '#92400e',
                                '#e2e8f0'
                              )}>
                                {h.fit_status.replaceAll('_', ' ')}
                              </span>
                              {h.missing_confirmed_essential?.length > 0 && <div style={{ fontSize: 9.5, color: '#991b1b' }}>Missing: {h.missing_confirmed_essential.join(', ')}</div>}
                              {h.unknown_essential?.length > 0 && <div style={{ fontSize: 9.5, color: '#b45309' }}>Unknown: {h.unknown_essential.join(', ')}</div>}
                            </td>
                            <td style={{ padding: '5px 6px' }}>
                              {h.eta_minutes ?? '—'}m · {h.distance_km ?? '—'}km
                              <div style={{ fontSize: 9, color: h.routing_source === 'osrm_live' ? '#0b6e65' : '#64748b', fontWeight: 700 }}>
                                {h.routing_source === 'osrm_live' ? 'OSRM road' : 'Est. air'} · {h.max_update_age_seconds}s {h.any_expired ? '(STALE)' : ''}
                              </div>
                            </td>
                            <td style={{ padding: '5px 6px' }}>
                              {h.active_request ? (
                                <>
                                  {h.active_request.request_kind === 'warm_backup' && (
                                    <span style={{ background: '#d97706', color: '#fff', fontSize: 9, fontWeight: 800, padding: '1px 5px', borderRadius: 999, marginRight: 4 }}>BACKUP</span>
                                  )}
                                  <strong>{h.active_request.status}</strong> (v{h.active_request.needs_version})
                                  {h.active_request.is_stale_needs && <span style={{ color: '#b91c1c', fontWeight: 700 }}> RECHECK</span>}
                                  {['pending', 'reconfirm_pending'].includes(h.active_request.status) && (
                                    <span style={{ marginLeft: 4, background: '#0e2433', color: '#fde68a', fontSize: 9.5, fontWeight: 800, padding: '1px 5px', borderRadius: 6 }}>
                                      {remainingSec(h.active_request.deadline_at)}s
                                    </span>
                                  )}
                                  <div style={{ fontSize: 9.5, color: '#475569' }}>
                                    {h.active_request.request_kind === 'warm_backup' ? 'Standby — NOT a reserved bed' : `Prep: ${h.active_request.preparation_state}`}
                                  </div>
                                </>
                              ) : 'Not sent'}
                            </td>
                            <td style={{ padding: '5px 6px' }}>
                              <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                                {h.active_request?.status === 'accepted' && !h.active_request?.is_stale_needs && (
                                  <button onClick={async () => { try { const res = await confirmDestination(session.token, p.patient_id, { facility_id: h.facility_id, reason: 'Coordinator confirmed fresh match', send_warm_backup: autoBackup }); flash(`Confirmed ${h.facility_id}.` + (res.warm_backup_sent ? ` Warm backup sent to ${res.warm_backup_sent.facility_id} (NOT reserved).` : res.no_valid_backup ? ' No valid backup found — search again.' : '')); await refresh(); } catch (e) { setError(e.message); } }} style={{ padding: '5px 9px', borderRadius: 7, border: 'none', background: '#0b6e65', color: '#fff', fontSize: 10.5, fontWeight: 800, cursor: 'pointer' }}>
                                    Confirm Dest
                                  </button>
                                )}
                                {h.active_request && (
                                  <button onClick={async () => { try { const r = await simulateHospitalCall(session.token, h.active_request.request_id, 'no_answer'); flash(`SIMULATED call logged for ${r.facility_id}: ${r.simulated_outcome} (never accepts bed).`); await refresh(); } catch (e) { setError(e.message); } }} style={{ padding: '3px 7px', borderRadius: 6, border: '1px solid #64748b', background: '#f8fafc', color: '#334155', fontSize: 9.5, fontWeight: 700, cursor: 'pointer' }}>
                                    Sim Call
                                  </button>
                                )}
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              ))}

              {/* Clear Vertical Case Timeline (Item 8) */}
              {active.timeline?.length > 0 && (
                <div style={{ background: '#f8fafc', border: '1px solid #cbd5e1', borderRadius: 10, padding: 10, maxHeight: 190, overflowY: 'auto' }}>
                  <div style={{ fontSize: 11, fontWeight: 800, color: '#0e2433', marginBottom: 6 }}>
                    CASE TIMELINE ({active.timeline.length} events)
                  </div>
                  {active.timeline.map((ev) => (
                    <div key={ev.seq_id} style={{ display: 'flex', gap: 8, alignItems: 'baseline', fontSize: 11, padding: '3px 0', borderLeft: '2px solid #0b6e65', paddingLeft: 8, marginLeft: 4 }}>
                      <span style={{ color: '#64748b', fontSize: 10, whiteSpace: 'nowrap' }}>{new Date(ev.created_at).toLocaleTimeString()}</span>
                      <span><strong>{ev.action.replaceAll('_', ' ')}</strong> · {ev.actor_role} {ev.next_state ? `→ ${ev.next_state}` : ''}</span>
                    </div>
                  ))}
                </div>
              )}

              {/* S2 Family Share Link */}
              <div style={{ background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 10, padding: 9, fontSize: 11.5 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                  <strong>S2 · Optional Family Logistics Link (Never blocks care)</strong>
                  <button onClick={handleCreateFamilyLink} style={{ padding: '4px 9px', borderRadius: 8, border: '1px solid #cbd5e1', background: '#fff', fontSize: 11, fontWeight: 700, cursor: 'pointer' }}>
                    Create Expiring Link
                  </button>
                </div>
                {familyLinkOut && (
                  <div style={{ marginTop: 6, display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center' }}>
                    <span>{familyLinkOut.link_id} · Status: <strong>{familyLinkOut.delivery_status}</strong></span>
                    <button onClick={async () => { const r = await updateFamilyDelivery(session.token, familyLinkOut.link_id, { delivery_status: 'failed', detail: 'Simulated SMS gateway outage' }); setFamilyLinkOut({ ...familyLinkOut, delivery_status: r.delivery_status }); await refresh(); }} style={{ padding: '2px 7px', borderRadius: 6, border: '1px solid #b91c1c', background: '#fef2f2', fontSize: 10.5, cursor: 'pointer' }}>Simulate Outage</button>
                    <button onClick={async () => { const r = await updateFamilyDelivery(session.token, familyLinkOut.link_id, { delivery_status: 'delivered', detail: 'Verified callback' }); setFamilyLinkOut({ ...familyLinkOut, delivery_status: r.delivery_status }); await refresh(); }} style={{ padding: '2px 7px', borderRadius: 6, border: '1px solid #0b6e65', background: '#ecf7f5', fontSize: 10.5, cursor: 'pointer' }}>Simulate Delivered</button>
                    <button onClick={async () => { await revokeFamilyLink(session.token, familyLinkOut.link_id); flash('Family link revoked.'); }} style={{ padding: '2px 7px', borderRadius: 6, border: '1px solid #475569', background: '#fff', fontSize: 10.5, cursor: 'pointer' }}>Revoke</button>
                  </div>
                )}
              </div>
            </>
          )}
        </div>

        {/* Right: D3 Unit Assignment & Race Test */}
        <div className="neon-glass" style={{ padding: 14 }}>
          <h3 style={{ margin: '0 0 8px', fontSize: 14, fontWeight: 800 }}>D3 · Registered Test Fleet ({units.length})</h3>
          <div style={{ fontSize: 11, color: '#64748b', marginBottom: 10 }}>
            Assign unit <strong>FIRST</strong> (parallel to hospital check). Unique DB lock blocks double booking.
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {units.map((u) => (
              <div key={u.unit_id} style={{ padding: 10, borderRadius: 12, border: '1px solid #e2e8f0', background: '#fff' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <strong style={{ fontSize: 12 }}><Ambulance size={13} style={{ verticalAlign: 'middle' }} /> {u.unit_id}</strong>
                  <span style={badgeStyle(u.status === 'available' ? '#dcfce7' : u.status === 'reserved' ? '#fef3c7' : '#fee2e2', u.status === 'available' ? '#166534' : '#92400e', '#e2e8f0')}>{u.status}</span>
                </div>
                <div style={{ fontSize: 10.5, color: '#475569', marginTop: 2 }}>{u.unit_type} · {u.zone}</div>
                <div style={{ fontSize: 10, color: '#64748b' }}>Crew: {u.crew_names}</div>
                {u.coverage_warning && <div style={{ fontSize: 10, color: '#b45309', fontWeight: 700, marginTop: 2 }}>⚠ Last available unit in {u.zone}</div>}
                {active && (
                  <div style={{ display: 'flex', gap: 5, marginTop: 7 }}>
                    <button onClick={() => handleAssignUnit(u.unit_id)} className="btn-neon-primary" style={{ flex: 1, padding: '5px 8px', borderRadius: 8, fontSize: 11, fontWeight: 700, cursor: 'pointer' }}>
                      Assign Unit
                    </button>
                    <button onClick={() => handleDoubleAssignRaceTest(u.unit_id)} title="Fires 2 simultaneous requests to prove P0.2 atomic lock" style={{ padding: '5px 7px', borderRadius: 8, border: '1px solid #d97706', background: '#fffbeb', color: '#92400e', fontSize: 10, fontWeight: 800, cursor: 'pointer' }}>
                      Race Test
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>

          {active?.assignments?.length > 0 && (
            <div style={{ marginTop: 12, borderTop: '1px solid #e2e8f0', paddingTop: 10 }}>
              <div style={{ fontSize: 11, fontWeight: 800, color: '#475569', marginBottom: 6 }}>OFFER HISTORY</div>
              {active.assignments.map((a) => (
                <div key={a.assignment_id} style={{ fontSize: 10.5, padding: '5px 7px', background: a.offer_status === 'offered' ? '#fffbeb' : a.offer_status === 'accepted' ? '#ecfdf5' : '#f8fafc', border: a.offer_status === 'offered' ? '1px solid #f59e0b' : 'none', borderRadius: 8, marginBottom: 4 }}>
                  <strong>{a.unit_id}</strong> · {a.offer_status} (v{a.version})
                  {a.offer_status === 'offered' && (
                    <span style={{ marginLeft: 5, background: '#0e2433', color: '#fde68a', fontSize: 9.5, fontWeight: 800, padding: '1px 5px', borderRadius: 6 }}>
                      {remainingSec(a.expires_at)}s left
                    </span>
                  )}
                  {a.trip_stage ? ` · ${a.trip_stage}` : ''}
                  {a.offer_status === 'offered' && <div style={{ color: '#92400e', fontWeight: 700 }}>Open Crew tab → Unit: {a.unit_id} → Accept Offer</div>}
                  {a.decline_reason && <div style={{ color: '#991b1b' }}>Reason: {a.decline_reason}</div>}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
