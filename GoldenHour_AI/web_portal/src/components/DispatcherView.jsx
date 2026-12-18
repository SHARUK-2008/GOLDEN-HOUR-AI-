import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  Ambulance,
  Building2,
  CheckCircle2,
  FileText,
  MapPin,
  RefreshCw,
  Search,
  Sparkles,
  Stethoscope,
} from 'lucide-react';
import {
  confirmDispatch,
  fetchAmbulances,
  fetchEmergencies,
  fetchHospitals,
  fetchRecommendations,
  fetchSummaryReport,
} from '../api/client';
import EmergencyMap from './EmergencyMap';
import SummaryReportModal from './SummaryReportModal';

const SEVERITY_COLORS = {
  critical: { bg: '#ffe4e6', text: '#be123c', border: '#fda4af' },
  high: { bg: '#ffedd5', text: '#c2410c', border: '#fdba74' },
  medium: { bg: '#fef3c7', text: '#b45309', border: '#fcd34d' },
  low: { bg: '#ccfbf1', text: '#0f766e', border: '#5eead4' },
};

export default function DispatcherView() {
  const [emergencies, setEmergencies] = useState([]);
  const [filterMode, setFilterMode] = useState('ALL');
  const [searchText, setSearchText] = useState('');
  const [selectedId, setSelectedId] = useState(null);
  const [recommendations, setRecommendations] = useState(null);
  const [fallbackHospitals, setFallbackHospitals] = useState([]);
  const [fallbackAmbulances, setFallbackAmbulances] = useState([]);
  const [selectedHospitalId, setSelectedHospitalId] = useState(null);
  const [selectedAmbulanceId, setSelectedAmbulanceId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [dispatching, setDispatching] = useState(false);
  const [error, setError] = useState('');
  const [summaryReport, setSummaryReport] = useState(null);

  const loadEmergencies = useCallback(async () => {
    try {
      const list = await fetchEmergencies();
      setEmergencies(list);
      setSelectedId((prev) => prev ?? (list[0]?.emergency_id || null));
      setError('');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadEmergencies();
    const timer = setInterval(loadEmergencies, 5000);
    return () => clearInterval(timer);
  }, [loadEmergencies]);

  useEffect(() => {
    Promise.all([fetchHospitals(12.9718, 80.0431), fetchAmbulances()])
      .then(([hRes, aRes]) => {
        setFallbackHospitals(hRes.hospitals || []);
        setFallbackAmbulances(aRes.ambulances || []);
      })
      .catch(() => {});
  }, []);

  const loadRecommendations = useCallback(async (id) => {
    if (!id) return;
    try {
      const data = await fetchRecommendations(id);
      setRecommendations(data);
      const em = data.emergency;
      setSelectedHospitalId(
        em.assigned_hospital_id || data.recommended_hospitals[0]?.hospital_id || null
      );
      setSelectedAmbulanceId(
        em.assigned_ambulance_id || data.recommended_ambulances[0]?.ambulance_id || null
      );
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    if (selectedId) loadRecommendations(selectedId);
  }, [selectedId, loadRecommendations]);

  const handleDispatch = async () => {
    if (!selectedId || !selectedHospitalId || !selectedAmbulanceId) return;
    setDispatching(true);
    try {
      const report = await confirmDispatch(selectedId, selectedHospitalId, selectedAmbulanceId);
      setSummaryReport(report);
      await loadEmergencies();
      await loadRecommendations(selectedId);
    } catch (err) {
      setError(err.message);
    } finally {
      setDispatching(false);
    }
  };

  const handleViewSummary = async () => {
    if (!selectedId) return;
    try {
      setSummaryReport(await fetchSummaryReport(selectedId));
    } catch (err) {
      setError(err.message);
    }
  };

  const activeEmergency =
    recommendations?.emergency || emergencies.find((e) => e.emergency_id === selectedId) || null;
  const hospitals = recommendations?.recommended_hospitals || fallbackHospitals;
  const ambulances = recommendations?.recommended_ambulances || fallbackAmbulances;
  const requirements = recommendations?.requirements;

  const filteredEmergencies = emergencies.filter((em) => {
    const matchesFilter =
      filterMode === 'ALL' ||
      (filterMode === 'CRITICAL' && ['critical', 'high'].includes(em.severity?.toLowerCase())) ||
      em.status?.toUpperCase() === filterMode;
    const q = searchText.trim().toLowerCase();
    const matchesSearch =
      !q ||
      em.emergency_type.toLowerCase().includes(q) ||
      em.patient_condition.toLowerCase().includes(q) ||
      String(em.emergency_id).includes(q);
    return matchesFilter && matchesSearch;
  });

  const totalIcu = hospitals.reduce((s, h) => s + (h.icu_beds_available || 0), 0);
  const criticalCount = emergencies.filter((e) => ['critical', 'high'].includes(e.severity?.toLowerCase())).length;
  const dispatchedCount = emergencies.filter((e) => e.status !== 'reported').length;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {/* KPI Metrics Strip */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))', gap: 12 }}>
        {[
          { label: 'Total Phone Reports', value: emergencies.length, pill: 'LIVE FEED', cls: 'purple-pill' },
          { label: 'Critical / High Priority', value: criticalCount, pill: 'URGENT', cls: 'gold-pill' },
          { label: 'Dispatched / Active', value: dispatchedCount, pill: 'EN ROUTE', cls: 'purple-pill' },
          { label: 'Network ICU Beds', value: totalIcu, pill: `${hospitals.length} HOSPITALS`, cls: 'gold-pill' },
        ].map((kpi) => (
          <div key={kpi.label} className="neon-glass" style={{ padding: '14px 18px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div>
              <div style={{ fontSize: 11.5, fontWeight: 700, color: '#5b5470' }}>{kpi.label}</div>
              <div className="display-font" style={{ fontSize: 26, fontWeight: 800 }}>{kpi.value}</div>
            </div>
            <span className={kpi.cls} style={{ fontSize: 10, fontWeight: 800, padding: '4px 9px', borderRadius: 999 }}>
              {kpi.pill}
            </span>
          </div>
        ))}
      </div>

      {error && (
        <div style={{ background: '#ffe4e6', border: '1px solid #fda4af', color: '#9f1239', padding: '10px 14px', borderRadius: 12, fontSize: 13, fontWeight: 600 }}>
          {error}
        </div>
      )}

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(270px, 315px) minmax(400px, 1.35fr) minmax(350px, 1fr)', gap: 18, alignItems: 'start' }}>
        <section className="neon-glass" style={{ padding: 16 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
            <h3 style={{ margin: 0, fontSize: 15.5, fontWeight: 800 }}>Incoming Emergencies</h3>
            <button onClick={loadEmergencies} className="btn-neon-primary" style={{ borderRadius: 9, padding: '5px 9px', fontSize: 11, fontWeight: 700, cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 4 }}>
              <RefreshCw size={12} /> {emergencies.length}
            </button>
          </div>

          <div style={{ position: 'relative', marginBottom: 8 }}>
            <Search size={14} color="#6b6382" style={{ position: 'absolute', left: 10, top: 10 }} />
            <input
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
              placeholder="Search ID, type, condition..."
              style={{ width: '100%', padding: '8px 10px 8px 30px', borderRadius: 10, border: '1px solid rgba(168,85,247,0.25)', fontSize: 12.5, background: '#fff' }}
            />
          </div>

          <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap', marginBottom: 10 }}>
            {['ALL', 'REPORTED', 'CRITICAL', 'DISPATCHED'].map((mode) => (
              <button
                key={mode}
                onClick={() => setFilterMode(mode)}
                style={{
                  padding: '4px 9px',
                  borderRadius: 999,
                  border: filterMode === mode ? 'none' : '1px solid rgba(168,85,247,0.25)',
                  background: filterMode === mode ? '#7c3aed' : '#fff',
                  color: filterMode === mode ? '#fff' : '#5b5470',
                  fontSize: 10.5,
                  fontWeight: 800,
                  cursor: 'pointer',
                }}
              >
                {mode}
              </button>
            ))}
          </div>

          {loading ? (
            <p style={{ fontSize: 13, color: '#5b5470' }}>Loading...</p>
          ) : filteredEmergencies.length === 0 ? (
            <p style={{ fontSize: 13, color: '#5b5470' }}>
              No matching emergencies. Waiting for live reports from the Bystander Phone App...
            </p>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 9, maxHeight: '62vh', overflowY: 'auto' }}>
              {filteredEmergencies.map((em) => {
                const active = em.emergency_id === selectedId;
                const sev = SEVERITY_COLORS[em.severity?.toLowerCase()] || SEVERITY_COLORS.medium;
                return (
                  <button
                    key={em.emergency_id}
                    onClick={() => setSelectedId(em.emergency_id)}
                    style={{
                      textAlign: 'left',
                      padding: 12,
                      borderRadius: 14,
                      border: active ? '2px solid #7c3aed' : '1px solid rgba(168,85,247,0.18)',
                      background: active ? '#f5f3ff' : '#ffffff',
                      cursor: 'pointer',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 5 }}>
                      <span style={{ fontWeight: 800, fontSize: 13 }}>#{em.emergency_id} • {em.emergency_type.replaceAll('_', ' ')}</span>
                      <span style={{ fontSize: 10, fontWeight: 800, padding: '2px 7px', borderRadius: 999, background: sev.bg, color: sev.text }}>{em.severity.toUpperCase()}</span>
                    </div>
                    <div style={{ fontSize: 12, color: '#4c4563', marginBottom: 4 }}>{em.patient_condition}</div>
                    <div style={{ fontSize: 11, color: '#7c3aed', fontWeight: 700 }}>Status: {em.status.toUpperCase()}</div>
                  </button>
                );
              })}
            </div>
          )}
        </section>

        <section style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div className="neon-glass" style={{ padding: 16 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
              <span style={{ fontWeight: 800, fontSize: 15.5, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                <MapPin size={16} color="#7c3aed" /> Live Incident & Hospital Map
              </span>
              <span className="purple-pill" style={{ display: 'inline-flex', alignItems: 'center', gap: 5, fontSize: 11, fontWeight: 800, padding: '4px 10px', borderRadius: 999 }}>
                <Activity size={13} /> Live Sync (5s)
              </span>
            </div>
            <EmergencyMap
              emergency={activeEmergency}
              hospitals={hospitals}
              ambulances={ambulances}
              selectedHospitalId={selectedHospitalId}
              selectedAmbulanceId={selectedAmbulanceId}
              onSelectHospital={setSelectedHospitalId}
            />
          </div>

          {activeEmergency ? (
            <div className="neon-glass" style={{ padding: 18 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                <h3 style={{ margin: 0, fontSize: 16, fontWeight: 800 }}>Incident #{activeEmergency.emergency_id} Triage</h3>
                <button onClick={handleViewSummary} className="btn-gold" style={{ display: 'inline-flex', alignItems: 'center', gap: 5, padding: '7px 12px', borderRadius: 10, fontWeight: 800, fontSize: 12, cursor: 'pointer' }}>
                  <FileText size={13} /> Summary Report
                </button>
              </div>
              <div style={{ fontSize: 13 }}><strong>Condition:</strong> {activeEmergency.patient_condition}</div>
              <div style={{ fontSize: 13, marginTop: 3 }}><strong>Injuries:</strong> {activeEmergency.injury_details || 'None specified'}</div>
              {requirements && (
                <div style={{ marginTop: 10, display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                  <span className="purple-pill" style={{ fontSize: 11, fontWeight: 800, padding: '3px 10px', borderRadius: 999 }}>
                    {requirements.required_specialty}
                  </span>
                  {requirements.required_equipment.map((eq) => (
                    <span key={eq} className="gold-pill" style={{ fontSize: 11, fontWeight: 700, padding: '3px 10px', borderRadius: 999 }}>{eq}</span>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="neon-glass" style={{ padding: 18 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                <h3 style={{ margin: 0, fontSize: 16, fontWeight: 800 }}>Command Network Ready</h3>
                <span className="gold-pill" style={{ fontSize: 10.5, fontWeight: 800, padding: '3px 9px', borderRadius: 999 }}>
                  AWAITING SOS
                </span>
              </div>
              <p style={{ margin: '0 0 12px', fontSize: 13, color: '#57534e', lineHeight: 1.5 }}>
                All <strong>{hospitals.length}</strong> Chennai hospitals and <strong>{ambulances.length}</strong> ambulance units are plotted on the live map above. Any emergency submitted from the Bystander App will appear automatically in 5 seconds.
              </p>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div style={{ padding: 10, borderRadius: 12, background: '#fffbeb', border: '1px solid rgba(245,158,11,0.3)', fontSize: 12 }}>
                  <strong>Hospital Matching:</strong> Weighted by ICU beds, Cath Lab/Trauma OT, specialists &amp; ETA.
                </div>
                <div style={{ padding: 10, borderRadius: 12, background: '#fffbeb', border: '1px solid rgba(245,158,11,0.3)', fontSize: 12 }}>
                  <strong>Human-in-the-Loop:</strong> Dispatcher reviews AI triage and approves final hospital &amp; van.
                </div>
              </div>
            </div>
          )}
        </section>

        <section className="neon-glass" style={{ padding: 16 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 7, marginBottom: 10 }}>
            <Building2 size={17} color="#7c3aed" />
            <h3 style={{ margin: 0, fontSize: 15.5, fontWeight: 800 }}>Ranked Hospitals ({hospitals.length})</h3>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 9, maxHeight: '42vh', overflowY: 'auto', marginBottom: 12 }}>
            {hospitals.map((h) => {
              const isSelected = h.hospital_id === selectedHospitalId;
              const scorePct = Math.min(100, Math.round(h.match_score || 75));
              return (
                <div
                  key={h.hospital_id}
                  onClick={() => setSelectedHospitalId(h.hospital_id)}
                  style={{
                    padding: 12,
                    borderRadius: 14,
                    border: isSelected ? '2px solid #7c3aed' : '1px solid rgba(168,85,247,0.18)',
                    background: isSelected ? '#f5f3ff' : '#ffffff',
                    cursor: 'pointer',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6 }}>
                    <span style={{ fontWeight: 800, fontSize: 13 }}>{h.name}</span>
                    {h.recommended && (
                      <span className="gold-pill" style={{ display: 'inline-flex', alignItems: 'center', gap: 3, fontSize: 10, fontWeight: 800, padding: '2px 8px', borderRadius: 999 }}>
                        <Sparkles size={10} /> BEST
                      </span>
                    )}
                    {!h.is_simulated && (
                      <span className="purple-pill" style={{ fontSize: 10, fontWeight: 800, padding: '2px 7px', borderRadius: 999 }}>LIVE</span>
                    )}
                  </div>
                  <div style={{ fontSize: 11.5, color: '#5b5470', marginTop: 2 }}>
                    {h.area} • <strong>{h.distance_km ?? '—'} km</strong> (~{h.eta_minutes ?? '—'} min)
                  </div>
                  {h.match_score != null && (
                    <div style={{ marginTop: 6 }}>
                      <div style={{ height: 5, borderRadius: 999, background: '#ede9fe', overflow: 'hidden' }}>
                        <div style={{ width: `${scorePct}%`, height: '100%', background: 'linear-gradient(90deg, #7c3aed, #f59e0b)' }} />
                      </div>
                    </div>
                  )}
                  <div style={{ display: 'flex', gap: 10, fontSize: 11.5, marginTop: 5, fontWeight: 700 }}>
                    <span style={{ color: '#7c3aed' }}>ICU: {h.icu_beds_available}</span>
                    <span>Gen: {h.general_beds_available}</span>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 3 }}>
                      <Stethoscope size={11} /> {h.doctors_on_duty}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 7, marginBottom: 6 }}>
            <Ambulance size={17} color="#d97706" />
            <h3 style={{ margin: 0, fontSize: 14.5, fontWeight: 800 }}>Assign Ambulance</h3>
          </div>
          <select
            value={selectedAmbulanceId || ''}
            onChange={(e) => setSelectedAmbulanceId(e.target.value)}
            style={{ width: '100%', padding: '9px 11px', borderRadius: 10, border: '1px solid rgba(168,85,247,0.3)', background: '#fff', fontSize: 12.5, fontWeight: 600, marginBottom: 12 }}
          >
            {ambulances.map((a) => (
              <option key={a.ambulance_id} value={a.ambulance_id}>
                {a.ambulance_id} ({a.driver_name}) — {a.is_simulated ? 'SIMULATED' : 'LIVE DRIVER'} ({a.distance_km ?? '—'} km)
              </option>
            ))}
          </select>

          <button
            onClick={handleDispatch}
            disabled={dispatching || !selectedId || !selectedHospitalId || !selectedAmbulanceId}
            className="btn-neon-primary"
            style={{
              width: '100%',
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: 7,
              padding: '12px 14px',
              borderRadius: 13,
              fontWeight: 800,
              fontSize: 13.5,
              cursor: 'pointer',
            }}
          >
            <CheckCircle2 size={17} />
            {dispatching ? 'Dispatching...' : 'Approve Hospital & Dispatch Ambulance'}
          </button>
        </section>
      </div>

      <SummaryReportModal report={summaryReport} onClose={() => setSummaryReport(null)} />
    </div>
  );
}
