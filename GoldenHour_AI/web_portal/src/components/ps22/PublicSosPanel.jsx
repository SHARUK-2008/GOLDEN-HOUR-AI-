import { useState } from 'react';
import { Phone, ShieldAlert, Sparkles, WifiOff } from 'lucide-react';
import { createPublicSos, extractEditableAi, v2Request } from '../../api/v2Client';

export default function PublicSosPanel() {
  const [language, setLanguage] = useState('te');
  const [transcript, setTranscript] = useState('Punjagutta flyover bike accident, iddaru injured, unconscious and bleeding, takes warfarin');
  const [location, setLocation] = useState('Punjagutta flyover, other side');
  const [incidentType, setIncidentType] = useState('road_accident');
  const [victimCount, setVictimCount] = useState(2);
  const [symptoms, setSymptoms] = useState('unconscious, bleeding');
  const [uncertainFields, setUncertainFields] = useState([]);
  const [extractionSource, setExtractionSource] = useState('');

  const [includeGps, setIncludeGps] = useState(true);
  const [offlineMode, setOfflineMode] = useState(false);
  const [queuedDraft, setQueuedDraft] = useState(null);
  const [result, setResult] = useState(null);
  const [publicStatus, setPublicStatus] = useState(null);
  const [extracting, setExtracting] = useState(false);
  const [error, setError] = useState('');

  const handleAiExtract = async () => {
    setExtracting(true);
    setError('');
    try {
      const res = await extractEditableAi(transcript, language);
      if (res.location != null) setLocation(res.location);
      if (res.incident_type) setIncidentType(res.incident_type);
      if (res.victim_count != null) setVictimCount(res.victim_count);
      if (res.symptoms != null) setSymptoms(res.symptoms);
      setUncertainFields(res.uncertain_fields || []);
      setExtractionSource(res.extraction_source || 'deterministic_fallback');
    } catch (err) {
      setError(`AI extraction failed — manual fields remain editable. (${err.message})`);
    } finally {
      setExtracting(false);
    }
  };

  const sendSos = async (overrideEventId = null, overrideOffline = offlineMode) => {
    setError('');
    const eventId = overrideEventId || queuedDraft?.client_event_id || `WEB-SOS-${Date.now()}`;
    const payload = {
      client_event_id: eventId,
      source: 'app_sos',
      language,
      raw_transcript: transcript,
      edited_transcript: `${incidentType}: ${symptoms || transcript}`,
      latitude: includeGps ? 17.4235 : null,
      longitude: includeGps ? 78.4508 : null,
      accuracy_m: includeGps ? 16 : null,
      landmark: location,
      victim_count_reported: Number(victimCount) || null,
    };
    if (overrideOffline) {
      setQueuedDraft(payload);
      setResult(null);
      return;
    }
    try {
      const res = await createPublicSos(payload);
      setResult(res);
      setQueuedDraft(null);
      const st = await v2Request(`/reports/${res.report_id}/public-status?token=${encodeURIComponent(res.public_status_token)}`);
      setPublicStatus(st);
    } catch (err) {
      setQueuedDraft(payload);
      setError(`Not sent — network error. Queued offline with ID ${eventId}.`);
    }
  };

  const fieldStyle = (field) => ({
    padding: '9px 11px',
    borderRadius: 10,
    border: uncertainFields.includes(field) ? '2px solid #d97706' : '1px solid #cbd5e1',
    background: uncertainFields.includes(field) ? '#fffbeb' : '#fff',
    fontSize: 13,
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div className="neon-glass" style={{ padding: 18 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 10, marginBottom: 12 }}>
          <div>
            <h3 style={{ margin: 0, fontSize: 17, fontWeight: 800 }}>Public Test SOS — Test network</h3>
            <div style={{ fontSize: 12, color: '#64748b' }}>No login, mic, or GPS required. AI fills editable fields only; manual entry always works.</div>
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <a href="tel:108" style={{ padding: '10px 15px', borderRadius: 12, background: '#991b1b', color: '#fff', textDecoration: 'none', fontWeight: 800, fontSize: 13, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
              <Phone size={15} /> Dial 108
            </a>
            <a href="tel:112" style={{ padding: '10px 15px', borderRadius: 12, background: '#0e2433', color: '#fff', textDecoration: 'none', fontWeight: 800, fontSize: 13, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
              <Phone size={15} /> Dial 112
            </a>
          </div>
        </div>

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 10, alignItems: 'center' }}>
          <select value={language} onChange={(e) => setLanguage(e.target.value)} style={{ padding: '9px 12px', borderRadius: 10, border: '1px solid #cbd5e1', fontWeight: 700 }}>
            <option value="te">Telugu-English</option>
            <option value="hi">Hindi</option>
            <option value="en">English</option>
            <option value="ta">Tamil</option>
          </select>
          <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12.5, fontWeight: 700 }}>
            <input type="checkbox" checked={includeGps} onChange={(e) => setIncludeGps(e.target.checked)} /> Include GPS
          </label>
          <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12.5, fontWeight: 700, color: offlineMode ? '#b91c1c' : '#334155' }}>
            <input type="checkbox" checked={offlineMode} onChange={(e) => setOfflineMode(e.target.checked)} /> Simulate Offline
          </label>
        </div>

        <textarea value={transcript} onChange={(e) => setTranscript(e.target.value)} rows={2} placeholder="Type Telugu-English, Hindi, or English report..." style={{ width: '100%', padding: '10px 12px', borderRadius: 10, border: '1px solid #cbd5e1', marginBottom: 10, fontSize: 13.5 }} />

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 14, alignItems: 'center' }}>
          <button onClick={handleAiExtract} disabled={extracting} className="btn-gold" style={{ padding: '10px 16px', borderRadius: 12, fontWeight: 800, fontSize: 13, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <Sparkles size={15} /> {extracting ? 'Extracting...' : 'Extract Editable Fields (AI)'}
          </button>
          {extractionSource && (
            <span style={{ fontSize: 11.5, color: '#475569', fontWeight: 700 }}>
              Source: <strong>{extractionSource}</strong>
              {uncertainFields.length > 0 ? ` · Uncertain: ${uncertainFields.join(', ')}` : ' · All fields present'}
            </span>
          )}
        </div>

        {/* Editable Intake Fields (Amber outline marks uncertain fields!) */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 10, marginBottom: 14 }}>
          <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 11.5, fontWeight: 700 }}>
            Location {uncertainFields.includes('location') && <span style={{ color: '#b45309' }}>⚠ Uncertain</span>}
            <input value={location} onChange={(e) => setLocation(e.target.value)} style={fieldStyle('location')} />
          </label>
          <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 11.5, fontWeight: 700 }}>
            Incident Type {uncertainFields.includes('incident_type') && <span style={{ color: '#b45309' }}>⚠ Uncertain</span>}
            <input value={incidentType} onChange={(e) => setIncidentType(e.target.value)} style={fieldStyle('incident_type')} />
          </label>
          <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 11.5, fontWeight: 700 }}>
            Victim Count {uncertainFields.includes('victim_count') && <span style={{ color: '#b45309' }}>⚠ Uncertain</span>}
            <input type="number" min={1} max={20} value={victimCount} onChange={(e) => setVictimCount(e.target.value)} style={fieldStyle('victim_count')} />
          </label>
          <label style={{ display: 'flex', flexDirection: 'column', gap: 4, fontSize: 11.5, fontWeight: 700 }}>
            Observed Symptoms {uncertainFields.includes('symptoms') && <span style={{ color: '#b45309' }}>⚠ Uncertain</span>}
            <input value={symptoms} onChange={(e) => setSymptoms(e.target.value)} style={fieldStyle('symptoms')} />
          </label>
        </div>

        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          <button onClick={() => sendSos()} className="btn-neon-primary" style={{ padding: '13px 22px', borderRadius: 12, fontWeight: 800, fontSize: 14.5, cursor: 'pointer' }}>
            Send TEST SOS
          </button>
          {queuedDraft && (
            <button onClick={() => { setOfflineMode(false); sendSos(queuedDraft.client_event_id, false); }} className="btn-gold" style={{ padding: '13px 18px', borderRadius: 12, fontWeight: 800, fontSize: 13.5, cursor: 'pointer' }}>
              Reconnect &amp; Send Once (Same ID)
            </button>
          )}
          {result && (
            <button onClick={() => sendSos(result.client_event_id, false)} style={{ padding: '12px 16px', borderRadius: 12, border: '1px solid #0b6e65', background: '#ecf7f5', color: '#0b6e65', fontWeight: 700, fontSize: 13, cursor: 'pointer' }}>
              Test Duplicate Retry (Same ID)
            </button>
          )}
        </div>
      </div>

      {error && <div style={{ background: '#fef2f2', border: '1px solid #ef4444', color: '#991b1b', padding: 11, borderRadius: 10, fontWeight: 700 }}>{error}</div>}

      {queuedDraft && (
        <div style={{ background: '#fff7ed', border: '2px solid #ea580c', color: '#9a3412', padding: 13, borderRadius: 12, fontWeight: 800 }}>
          <WifiOff size={16} style={{ verticalAlign: 'middle' }} /> Not sent — Saved offline ({queuedDraft.client_event_id}). Will deliver exactly once on reconnect.
        </div>
      )}

      {result && (
        <div className="neon-glass" style={{ padding: 16 }}>
          <div style={{ fontWeight: 800, fontSize: 15, color: '#0b6e65', marginBottom: 6 }}>
            {result.idempotent_replay ? 'Delivered once (idempotent replay — 0 duplicates!)' : 'Received by Test network'} · {result.incident_id}
          </div>
          <div style={{ fontSize: 12.5, marginBottom: 8 }}>
            <strong>Safety Gate:</strong> {result.safety_gate?.verdict} (floor: {result.safety_gate?.enforced_severity}) — {result.safety_gate?.reason}
          </div>
          {result.safety_gate?.refusal_message && (
            <div style={{ background: '#fef2f2', border: '1px solid #ef4444', padding: 9, borderRadius: 9, fontSize: 12, color: '#991b1b', marginBottom: 8 }}>
              {result.safety_gate.refusal_message}
            </div>
          )}
          {result.safety_gate?.medication_alert && (
            <div style={{ background: '#fff7ed', border: '1px solid #ea580c', padding: 9, borderRadius: 9, fontSize: 12, color: '#9a3412', marginBottom: 8 }}>
              <ShieldAlert size={13} style={{ verticalAlign: 'middle' }} /> {result.safety_gate.medication_alert.relay_message}
            </div>
          )}
          <div style={{ background: '#ecf7f5', border: '1px solid #b8ded9', borderRadius: 10, padding: 12, marginBottom: 8 }}>
            <strong>{result.first_aid?.title}</strong> <span style={{ fontSize: 10.5, color: '#475569' }}>({result.first_aid?.source} · {result.first_aid?.match_reason})</span>
            <ul style={{ margin: '6px 0 0', paddingLeft: 18, fontSize: 12.5 }}>
              {(result.first_aid?.steps || []).map((s, idx) => <li key={idx}>{s}</li>)}
            </ul>
          </div>
          {publicStatus && (
            <div style={{ fontSize: 12, color: '#334155', background: '#f8fafc', padding: 9, borderRadius: 8 }}>
              <strong>Public Status:</strong> {publicStatus.stage_label} — <em>{publicStatus.privacy_note}</em>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
