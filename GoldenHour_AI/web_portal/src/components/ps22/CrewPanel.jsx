import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Activity,
  Ambulance,
  CheckCircle2,
  HeartPulse,
  Lock,
  Mic,
  Navigation,
  RefreshCw,
  Send,
  ShieldAlert,
  Stethoscope,
  WifiOff,
} from 'lucide-react';
import {
  connectLiveEvents,
  fetchIncidents,
  getRoleSession,
  loginTestRole,
  parseEmtVitals,
  recordObservation,
  replyAssignment,
  sendHandover,
  updateTripProgress,
} from '../../api/v2Client';
import {
  enqueueObservation,
  loadQueuedObservations,
  removeQueuedObservation,
} from '../../utils/offlineCrewQueue';

const DEMO_FRAMES = [
  { systolic_bp: 112, spo2: 96, heart_rate: 94, resp_rate: 18, temp_c: 37.0, consciousness: 'Alert' },
  { systolic_bp: 102, spo2: 93, heart_rate: 108, resp_rate: 22, temp_c: 37.1, consciousness: 'Alert' },
  { systolic_bp: 92, spo2: 91, heart_rate: 118, resp_rate: 25, temp_c: 37.2, consciousness: 'Voice' },
  { systolic_bp: 84, spo2: 88, heart_rate: 132, resp_rate: 29, temp_c: 36.8, consciousness: 'Pain' },
];

export default function CrewPanel() {
  const [subRole, setSubRole] = useState('pilot'); // 'pilot' | 'emt'
  const [unitKey, setUnitKey] = useState('1'); // '1' => 101, '2' => 102
  const [pilotSession, setPilotSession] = useState(() => getRoleSession('pilot1'));
  const [emtSession, setEmtSession] = useState(() => getRoleSession('emt1'));
  const [incidents, setIncidents] = useState([]);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [stoppageNote, setStoppageNote] = useState('');
  const [declineReason, setDeclineReason] = useState('Mechanical check required');

  // EMT vitals form + 5s demo stream toggle
  const [vitals, setVitals] = useState(DEMO_FRAMES[0]);
  const [interventions, setInterventions] = useState('Direct pressure dressing, high-flow O2');
  const [emtNotes, setEmtNotes] = useState('');
  const [voiceInput, setVoiceInput] = useState('');
  const [autoStream, setAutoStream] = useState(false);
  const [offlineSim, setOfflineSim] = useState(false);
  const [queuedObs, setQueuedObs] = useState(() => loadQueuedObservations());
  const [liveMode, setLiveMode] = useState('polling_fallback');
  const [simOffsetMs, setSimOffsetMs] = useState(0);
  const [tickNow, setTickNow] = useState(Date.now());
  const demoStepRef = useRef(0);

  useEffect(() => {
    const t = setInterval(() => setTickNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);

  const remainingSec = (iso) => {
    if (!iso) return null;
    return Math.max(0, Math.ceil((new Date(iso).getTime() - (tickNow + simOffsetMs)) / 1000));
  };

  const activeSession = subRole === 'pilot' ? pilotSession : emtSession;

  const ensureLogin = useCallback(async () => {
    try {
      const pSlot = `pilot${unitKey}`;
      const eSlot = `emt${unitKey}`;
      const pinMap = { '1': ['2201', '2202'], '2': ['2203', '2204'], '3': ['2205', '2206'] };
      const [pPin, ePin] = pinMap[unitKey] || pinMap['1'];
      const [pRes, eRes] = await Promise.all([
        loginTestRole(pSlot, pSlot, pPin),
        loginTestRole(eSlot, eSlot, ePin),
      ]);
      setPilotSession({ token: pRes.access_token, user: pRes.user });
      setEmtSession({ token: eRes.access_token, user: eRes.user });
    } catch (err) {
      setError(err.message);
    }
  }, [unitKey]);

  useEffect(() => {
    ensureLogin();
  }, [ensureLogin]);

  const refresh = useCallback(async () => {
    if (!activeSession?.token) return;
    try {
      const res = await fetchIncidents(activeSession.token);
      setIncidents(res.incidents || []);
      if (res.sim_now) {
        setSimOffsetMs(new Date(res.sim_now).getTime() - Date.now());
      }
      setError('');
    } catch (err) {
      setError(err.message);
    }
  }, [activeSession?.token]);

  const refreshRef = useRef(refresh);
  refreshRef.current = refresh;

  useEffect(() => {
    if (!activeSession?.token) return;
    refreshRef.current();
    const disconnect = connectLiveEvents(
      activeSession.token,
      (ev) => {
        if (ev?.type === 'state_changed') refreshRef.current();
      },
      setLiveMode
    );
    return () => disconnect();
  }, [activeSession?.token]);

  useEffect(() => {
    if (!activeSession?.token) return;
    const timer = setInterval(() => refreshRef.current(), liveMode === 'ws_connected' ? 15000 : 6000);
    return () => clearInterval(timer);
  }, [activeSession?.token, liveMode]);

  const flushOfflineQueue = useCallback(async () => {
    if (!emtSession?.token) return;
    const items = loadQueuedObservations();
    if (items.length === 0) return;
    let synced = 0;
    for (const item of items) {
      try {
        await recordObservation(emtSession.token, item.patient_id, item.payload);
        removeQueuedObservation(item.client_obs_id);
        synced += 1;
      } catch {
        break;
      }
    }
    setQueuedObs(loadQueuedObservations());
    if (synced > 0) {
      setNotice(`Synced ${synced} offline EMT observation(s) exact-once on reconnect.`);
      await refresh();
    }
  }, [emtSession?.token, refresh]);

  useEffect(() => {
    const onOnline = () => { if (!offlineSim) flushOfflineQueue(); };
    window.addEventListener('online', onOnline);
    return () => window.removeEventListener('online', onOnline);
  }, [offlineSim, flushOfflineQueue]);

  const handleVoiceParse = async () => {
    if (!activePatient || !emtSession?.token || !voiceInput.trim()) return;
    try {
      const res = await parseEmtVitals(emtSession.token, activePatient.patient_id, voiceInput.trim());
      const p = res.parsed || {};
      setVitals((prev) => ({
        systolic_bp: p.systolic_bp ?? prev.systolic_bp,
        spo2: p.spo2 ?? prev.spo2,
        heart_rate: p.heart_rate ?? prev.heart_rate,
        resp_rate: p.resp_rate ?? prev.resp_rate,
        temp_c: p.temp_c ?? prev.temp_c,
        consciousness: p.consciousness && p.consciousness !== 'Unknown' ? p.consciousness : prev.consciousness,
      }));
      setNotice(`Parsed vitals (${p.vitals_extracted || 0} fields) → Preview NEWS2 ${res.news2_preview?.news2_score} (${res.news2_preview?.risk_label}). Review & click Send Update.`);
    } catch (e) {
      setError(e.message);
    }
  };

  const handleBrowserMic = () => {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
      setNotice('Browser speech recognition unavailable — type vitals in the box and click Parse Vitals.');
      return;
    }
    const rec = new SR();
    rec.lang = 'en-IN';
    rec.onresult = (evt) => {
      const text = evt.results?.[0]?.[0]?.transcript || '';
      setVoiceInput(text);
    };
    rec.onerror = () => setNotice('Mic capture unavailable — type vitals manually.');
    rec.start();
  };

  const myUnitId = activeSession?.user?.unit_id;
  const rankOffer = (st) => (st === 'offered' ? 0 : st === 'accepted' ? 1 : st === 'completed' ? 2 : 3);
  const picked = incidents
    .flatMap((inc) =>
      (inc.assignments || [])
        .filter((a) => a.unit_id === myUnitId)
        .map((a) => ({ inc, offer: a }))
    )
    .sort((x, y) => rankOffer(x.offer.offer_status) - rankOffer(y.offer.offer_status))[0] || null;
  const activeIncident = picked?.inc || incidents[0] || null;
  const activeOffer = picked?.offer || activeIncident?.assignments?.find((a) => a.unit_id === myUnitId) || null;
  const activePatient = activeIncident?.patients?.[0] || null;

  const sendVitalsNow = useCallback(async (override) => {
    if (!activePatient || !emtSession?.token) return;
    const frame = override || vitals;
    const payload = {
      ...frame,
      client_obs_id: `OBS-${Date.now()}-${Math.floor(Math.random() * 1000)}`,
      source: 'emt_verified',
      interventions,
      notes: emtNotes || null,
      measured_at: new Date().toISOString(),
    };
    if (offlineSim) {
      const updated = enqueueObservation(activePatient.patient_id, payload);
      setQueuedObs(updated);
      setNotice(`NOT SENT — Saved offline in localStorage (${updated.length} pending). Click Sync Now when online.`);
      return;
    }
    try {
      const res = await recordObservation(emtSession.token, activePatient.patient_id, payload);
      setNotice(
        `Vitals recorded → NEWS2 ${res.news2.news2_score} (${res.news2.risk_label})` +
          (res.needs_bumped ? ` · needs v${res.needs_version} BUMPED! (${res.superseded_requests} prior replies marked superseded)` : '')
      );
      await refresh();
    } catch (err) {
      const updated = enqueueObservation(activePatient.patient_id, payload);
      setQueuedObs(updated);
      setError(`NOT SENT — Queued offline (${updated.length} pending): ${err.message}`);
    }
  }, [activePatient, emtSession?.token, vitals, interventions, emtNotes, offlineSim, refresh]);

  useEffect(() => {
    if (!autoStream || !activePatient || subRole !== 'emt') return;
    const tick = () => {
      const frame = DEMO_FRAMES[demoStepRef.current % DEMO_FRAMES.length];
      demoStepRef.current += 1;
      setVitals(frame);
      sendVitalsNow(frame);
    };
    tick();
    const timer = setInterval(tick, 5000);
    return () => clearInterval(timer);
  }, [autoStream, activePatient, subRole, sendVitalsNow]);

  // Live P0.3 Proof: Pilot token attempts to sign clinical EMT assessment → 403!
  const testPilotClinicalForbidden = async () => {
    if (!activePatient || !pilotSession?.token) return;
    try {
      await recordObservation(pilotSession.token, activePatient.patient_id, {
        ...vitals,
        source: 'emt_verified',
      });
    } catch (err) {
      setNotice(`RBAC check passed (${err.status}): ${err.message}`);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      {/* Role & Unit Switcher */}
      <div className="neon-glass" style={{ padding: '10px 16px', display: 'flex', flexWrap: 'wrap', gap: 8, justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center' }}>
          <button onClick={() => setSubRole('pilot')} className={subRole === 'pilot' ? 'btn-neon-primary' : ''} style={{ padding: '7px 14px', borderRadius: 10, border: subRole === 'pilot' ? 'none' : '1px solid #cbd5e1', background: subRole === 'pilot' ? undefined : '#fff', fontWeight: 700, fontSize: 12, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 5 }}>
            <Navigation size={13} /> Pilot Tab (No Clinical Sign-off)
          </button>
          <button onClick={() => setSubRole('emt')} className={subRole === 'emt' ? 'btn-gold' : ''} style={{ padding: '7px 14px', borderRadius: 10, border: subRole === 'emt' ? 'none' : '1px solid #cbd5e1', background: subRole === 'emt' ? undefined : '#fff', fontWeight: 700, fontSize: 12, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 5 }}>
            <Stethoscope size={13} /> EMT Tab (Separate Clinical Auth)
          </button>
        </div>
        <div style={{ display: 'flex', gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>
          <span style={{ fontSize: 10.5, fontWeight: 800, padding: '3px 8px', borderRadius: 999, background: liveMode === 'ws_connected' ? '#dcfce7' : '#f1f5f9', color: liveMode === 'ws_connected' ? '#166534' : '#475569' }}>
            {liveMode === 'ws_connected' ? '● LIVE WS' : '○ POLL 6S'}
          </span>
          <label style={{ fontSize: 11, fontWeight: 700, color: offlineSim ? '#b91c1c' : '#334155', display: 'inline-flex', alignItems: 'center', gap: 4 }}>
            <input type="checkbox" checked={offlineSim} onChange={(e) => setOfflineSim(e.target.checked)} /> Offline Queue Sim
          </label>
          <span style={{ fontSize: 11.5, fontWeight: 700, color: '#475569' }}>Unit:</span>
          <select value={unitKey} onChange={(e) => { setAutoStream(false); setUnitKey(e.target.value); }} style={{ padding: '6px 10px', borderRadius: 9, border: '1px solid #cbd5e1', fontWeight: 700 }}>
            <option value="1">AMB-HYD-101 (ALS Central)</option>
            <option value="2">AMB-HYD-102 (ALS West)</option>
            <option value="3">AMB-HYD-103 (BLS North)</option>
          </select>
        </div>
      </div>

      {notice && <div style={{ background: '#ecf7f5', border: '1px solid #0b6e65', color: '#0b6e65', padding: '8px 12px', borderRadius: 10, fontSize: 12.5, fontWeight: 700 }}>{notice}</div>}
      {error && <div style={{ background: '#fef2f2', border: '1px solid #ef4444', color: '#991b1b', padding: '8px 12px', borderRadius: 10, fontSize: 12.5, fontWeight: 700 }}>{error}</div>}

      {!activeIncident ? (
        <div className="neon-glass" style={{ padding: 28, textAlign: 'center', color: '#64748b' }}>
          <Ambulance size={34} color="#d97706" style={{ marginBottom: 8 }} />
          <div style={{ fontWeight: 800, color: '#1c1917', fontSize: 15 }}>No active offer for {activeSession?.user?.unit_id}</div>
          <div style={{ fontSize: 12.5, marginTop: 4 }}>Open <strong>Dispatcher</strong> and click <strong>Assign Unit</strong> on <strong>{activeSession?.user?.unit_id}</strong> (offers last 90 seconds).</div>
          <div style={{ fontSize: 11.5, marginTop: 6, color: '#92400e' }}>If you assigned a different ambulance, switch the <strong>Unit</strong> dropdown above.</div>
          <button onClick={refresh} style={{ marginTop: 12, padding: '6px 12px', borderRadius: 9, border: '1px solid #0b6e65', background: '#ecf7f5', color: '#0b6e65', fontWeight: 700, fontSize: 12, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 5 }}>
            <RefreshCw size={12} /> Check Offers Now
          </button>
        </div>
      ) : subRole === 'pilot' ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 14 }}>
          <div className="neon-glass" style={{ padding: 18 }}>
            <h3 style={{ margin: '0 0 8px', fontSize: 15, fontWeight: 800 }}>C1 · Assignment Inbox ({activeOffer?.assignment_id})</h3>
            <div style={{ fontSize: 12.5, color: '#334155', marginBottom: 10 }}>
              Case: <strong>{activeIncident.incident_id}</strong> · {activeIncident.area}<br />
              Offer Status: <strong>{activeOffer?.offer_status}</strong> (v{activeOffer?.version})<br />
              Destination: <strong>{activePatient?.confirmed_facility_id ? `${activePatient.confirmed_facility_id} (v${activePatient.destination_version})` : 'UNRESOLVED — proceed to scene first!'}</strong>
            </div>

            {activeOffer?.offer_status === 'offered' && (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                <button onClick={async () => { try { await replyAssignment(pilotSession.token, activeOffer.assignment_id, { decision: 'accept', version: activeOffer.version }); setNotice('Offer accepted — en route to scene.'); await refresh(); } catch (e) { setError(e.message); } }} className="btn-neon-primary" style={{ padding: '10px 14px', borderRadius: 10, fontWeight: 800, cursor: 'pointer' }}>
                  Accept Offer (v{activeOffer.version}) · {remainingSec(activeOffer.expires_at)}s left
                </button>
                <div style={{ display: 'flex', gap: 6 }}>
                  <input value={declineReason} onChange={(e) => setDeclineReason(e.target.value)} placeholder="Decline reason" style={{ flex: 1, padding: '8px 10px', borderRadius: 9, border: '1px solid #cbd5e1' }} />
                  <button onClick={async () => { try { await replyAssignment(pilotSession.token, activeOffer.assignment_id, { decision: 'decline', version: activeOffer.version, reason: declineReason }); setNotice('Offer declined & unit released.'); await refresh(); } catch (e) { setError(e.message); } }} style={{ padding: '8px 12px', borderRadius: 9, border: '1px solid #b91c1c', background: '#fef2f2', color: '#991b1b', fontWeight: 700, cursor: 'pointer' }}>
                    Decline
                  </button>
                </div>
              </div>
            )}

            <button onClick={async () => { try { await replyAssignment(pilotSession.token, activeOffer.assignment_id, { decision: 'accept', version: 1 }); } catch (e) { setNotice(`Stale replay check (${e.status}): ${e.message}`); } }} style={{ marginTop: 12, padding: '6px 10px', borderRadius: 8, border: '1px solid #d97706', background: '#fffbeb', color: '#92400e', fontSize: 11, fontWeight: 700, cursor: 'pointer' }}>
              Test Late/Stale Accept (Expect 409)
            </button>
          </div>

          <div className="neon-glass" style={{ padding: 18 }}>
            <h3 style={{ margin: '0 0 8px', fontSize: 15, fontWeight: 800 }}>C2 · Trip Stage &amp; Verified Stoppage</h3>
            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 10 }}>
              {['en_route', 'at_scene', 'patient_onboard', 'transporting', 'at_hospital', 'crew_ready'].map((st) => (
                <button
                  key={st}
                  onClick={async () => { try { await updateTripProgress(pilotSession.token, activeOffer.assignment_id, { stage: st, stoppage_reason: stoppageNote || null }); setNotice(`Stage updated: ${st}`); await refresh(); } catch (e) { setError(e.message); } }}
                  style={{
                    padding: '7px 11px',
                    borderRadius: 9,
                    border: activeOffer?.trip_stage === st ? '2px solid #0b6e65' : '1px solid #cbd5e1',
                    background: activeOffer?.trip_stage === st ? '#ecf7f5' : '#fff',
                    fontSize: 11.5,
                    fontWeight: 700,
                    cursor: 'pointer',
                  }}
                >
                  {st.replaceAll('_', ' ')}
                </button>
              ))}
            </div>
            <input value={stoppageNote} onChange={(e) => setStoppageNote(e.target.value)} placeholder="Verified stoppage / blocked road note (never inferred from stale GPS)" style={{ width: '100%', padding: '8px 10px', borderRadius: 9, border: '1px solid #cbd5e1', marginBottom: 10 }} />
            <button onClick={testPilotClinicalForbidden} style={{ padding: '7px 11px', borderRadius: 9, border: '1px solid #991b1b', background: '#fef2f2', color: '#991b1b', fontSize: 11, fontWeight: 700, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 5 }}>
              <Lock size={12} /> Test Pilot Signing Clinical Vitals (Expect 403)
            </button>
          </div>
        </div>
      ) : (
        <div className="neon-glass" style={{ padding: 18 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10, marginBottom: 12 }}>
            <div>
              <h3 style={{ margin: 0, fontSize: 16, fontWeight: 800 }}>C3 · EMT Clinical Assessment — {activePatient?.alias}</h3>
              <div style={{ fontSize: 11.5, color: '#64748b' }}>
                Signed in as <strong>{emtSession?.user?.display_name}</strong> · Needs v{activePatient?.needs_version} · Required: <strong>{(activePatient?.required_capabilities || []).join(', ')}</strong>
              </div>
            </div>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <button
                onClick={() => setAutoStream((v) => !v)}
                className={autoStream ? 'btn-neon-primary' : 'btn-gold'}
                style={{ padding: '7px 13px', borderRadius: 10, fontWeight: 800, fontSize: 12, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 5 }}
              >
                <Activity size={14} /> {autoStream ? 'Stop Demo Stream (5s)' : 'Demo Auto-Stream (every 5s)'}
              </button>
              <button
                onClick={async () => { try { const r = await sendHandover(emtSession.token, activePatient.patient_id, true); setNotice(`Handover Passport ${r.handover_id} sent to ${r.facility_id} (awaiting clinician ack).`); await refresh(); } catch (e) { setError(e.message); } }}
                style={{ padding: '7px 12px', borderRadius: 10, border: '1px solid #0b6e65', background: '#ecf7f5', color: '#0b6e65', fontWeight: 800, fontSize: 12, cursor: 'pointer' }}
              >
                Send Handover Passport
              </button>
            </div>
          </div>

          {activeIncident.medication_alert && (
            <div style={{ background: '#fff7ed', border: '1.5px solid #ea580c', borderRadius: 10, padding: '8px 11px', fontSize: 12, color: '#9a3412', fontWeight: 700, marginBottom: 12 }}>
              <ShieldAlert size={14} style={{ verticalAlign: 'middle' }} /> {activeIncident.medication_alert.relay_message}
            </div>
          )}

          {queuedObs.length > 0 && (
            <div style={{ background: '#fff7ed', border: '1.5px solid #ea580c', borderRadius: 10, padding: '8px 11px', fontSize: 12, color: '#9a3412', fontWeight: 700, marginBottom: 12, display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
              <span><WifiOff size={14} style={{ verticalAlign: 'middle' }} /> NOT SENT — {queuedObs.length} observation(s) persisted offline (localStorage)</span>
              <button onClick={() => { setOfflineSim(false); flushOfflineQueue(); }} style={{ padding: '5px 10px', borderRadius: 8, border: 'none', background: '#ea580c', color: '#fff', fontSize: 11, fontWeight: 800, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                <RefreshCw size={12} /> Sync Now (Exact-Once)
              </button>
            </div>
          )}

          {/* Voice / Text Vitals Parser */}
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 10, background: '#f8fafc', padding: 8, borderRadius: 10, border: '1px solid #e2e8f0' }}>
            <button onClick={handleBrowserMic} style={{ padding: '6px 10px', borderRadius: 8, border: '1px solid #0b6e65', background: '#ecf7f5', color: '#0b6e65', fontSize: 11.5, fontWeight: 700, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 4 }}>
              <Mic size={13} /> Speak Vitals
            </button>
            <input value={voiceInput} onChange={(e) => setVoiceInput(e.target.value)} placeholder='e.g. "BP 86/55, SpO2 90%, pulse 128, drowsy"' style={{ flex: 1, minWidth: 220, padding: '6px 9px', borderRadius: 8, border: '1px solid #cbd5e1', fontSize: 12 }} />
            <button onClick={handleVoiceParse} style={{ padding: '6px 11px', borderRadius: 8, border: 'none', background: '#0e2433', color: '#fde68a', fontSize: 11.5, fontWeight: 800, cursor: 'pointer' }}>
              Parse Vitals
            </button>
          </div>

          {/* Quick Numeric Vitals Bar */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(115px, 1fr))', gap: 8, marginBottom: 10 }}>
            {[
              { key: 'systolic_bp', label: 'Systolic BP (mmHg)' },
              { key: 'spo2', label: 'SpO₂ (%)' },
              { key: 'heart_rate', label: 'Pulse (bpm)' },
              { key: 'resp_rate', label: 'Resp Rate (/min)' },
              { key: 'temp_c', label: 'Temp (°C)', step: '0.1' },
            ].map((f) => (
              <label key={f.key} style={{ display: 'flex', flexDirection: 'column', fontSize: 10.5, fontWeight: 700, color: '#475569' }}>
                {f.label}
                <input
                  type="number"
                  step={f.step || '1'}
                  value={vitals[f.key]}
                  onChange={(e) => setVitals({ ...vitals, [f.key]: Number(e.target.value) })}
                  style={{ marginTop: 3, padding: '7px 9px', borderRadius: 9, border: '1px solid #cbd5e1', fontSize: 13.5, fontWeight: 800 }}
                />
              </label>
            ))}
            <label style={{ display: 'flex', flexDirection: 'column', fontSize: 10.5, fontWeight: 700, color: '#475569' }}>
              AVPU
              <select
                value={vitals.consciousness}
                onChange={(e) => setVitals({ ...vitals, consciousness: e.target.value })}
                style={{ marginTop: 3, padding: '7px 9px', borderRadius: 9, border: '1px solid #cbd5e1', fontSize: 13, fontWeight: 700 }}
              >
                {['Alert', 'Voice', 'Pain', 'Unresponsive'].map((v) => <option key={v} value={v}>{v}</option>)}
              </select>
            </label>
          </div>

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginBottom: 14 }}>
            <input value={interventions} onChange={(e) => setInterventions(e.target.value)} placeholder="Interventions" style={{ flex: 1, minWidth: 200, padding: '8px 10px', borderRadius: 9, border: '1px solid #cbd5e1' }} />
            <input value={emtNotes} onChange={(e) => setEmtNotes(e.target.value)} placeholder="Notes (e.g. mentions warfarin / ecosprin)" style={{ flex: 1, minWidth: 200, padding: '8px 10px', borderRadius: 9, border: '1px solid #cbd5e1' }} />
            <button onClick={() => sendVitalsNow()} className="btn-neon-primary" style={{ padding: '8px 16px', borderRadius: 10, fontWeight: 800, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 5 }}>
              <Send size={14} /> Send Update
            </button>
          </div>

          {/* Recorded Observation Trend */}
          <div style={{ background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 12, padding: 12 }}>
            <div style={{ fontSize: 11.5, fontWeight: 800, color: '#0f172a', marginBottom: 6 }}>
              <HeartPulse size={14} style={{ verticalAlign: 'middle' }} /> TIME-SERIES VITALS HISTORY ({activePatient?.observations?.length || 0})
            </div>
            {(activePatient?.observations || []).length === 0 ? (
              <div style={{ fontSize: 12, color: '#64748b' }}>No observations yet — click <strong>Send Update</strong> or toggle <strong>Demo Auto-Stream (every 5s)</strong>.</div>
            ) : (
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                {activePatient.observations.slice(0, 6).map((o) => (
                  <div key={o.obs_id} style={{ background: '#fff', border: o.news2_score >= 5 ? '1.5px solid #dc2626' : '1px solid #cbd5e1', borderRadius: 10, padding: '7px 10px', fontSize: 11 }}>
                    <strong style={{ color: o.news2_score >= 5 ? '#b91c1c' : '#0b6e65' }}>NEWS2 {o.news2_score} ({o.news2_label})</strong>
                    <div>BP {o.systolic_bp} · SpO₂ {o.spo2}% · HR {o.heart_rate} · RR {o.resp_rate}</div>
                    <div style={{ fontSize: 9.5, color: '#64748b' }}>{o.consciousness} · {new Date(o.measured_at).toLocaleTimeString()}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
