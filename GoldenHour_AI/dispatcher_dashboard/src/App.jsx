import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  Ambulance,
  Building2,
  CheckCircle2,
  FileText,
  MapPin,
  RefreshCw,
  ShieldAlert,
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
} from './api/dispatcherApi';
import EmergencyMap from './components/EmergencyMap';
import SummaryReportModal from './components/SummaryReportModal';

const SEVERITY_COLORS = {
  critical: { bg: '#ffe4e6', text: '#be123c', border: '#fda4af' },
  high: { bg: '#ffedd5', text: '#c2410c', border: '#fdba74' },
  medium: { bg: '#fef3c7', text: '#b45309', border: '#fcd34d' },
  low: { bg: '#ccfbf1', text: '#0f766e', border: '#5eead4' },
};

export default function App() {
  const [emergencies, setEmergencies] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [recommendations, setRecommendations] = useState(null);
  const [fallbackHospitals, setFallbackHospitals] = useState([]);
  const [fallbackAmbulances, setFallbackAmbulances] = useState([]);

  const [selectedHospitalId, setSelectedHospitalId] = useState(null);
  const [selectedAmbulanceId, setSelectedAmbulanceId] = useState(null);

  const [loadingList, setLoadingList] = useState(true);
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
      setError(err.message || 'Unable to reach FastAPI backend on port 8010.');
    } finally {
      setLoadingList(false);
    }
  }, []);

  useEffect(() => {
    loadEmergencies();
    const interval = setInterval(loadEmergencies, 5000);
    return () => clearInterval(interval);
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
    if (selectedId) {
      loadRecommendations(selectedId);
    }
  }, [selectedId, loadRecommendations]);

  const handleDispatch = async () => {
    if (!selectedId || !selectedHospitalId || !selectedAmbulanceId) return;
    setDispatching(true);
    setError('');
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
      const report = await fetchSummaryReport(selectedId);
      setSummaryReport(report);
    } catch (err) {
      setError(err.message);
    }
  };

  const activeEmergency =
    recommendations?.emergency || emergencies.find((e) => e.emergency_id === selectedId) || null;
  const hospitals = recommendations?.recommended_hospitals || fallbackHospitals;
  const ambulances = recommendations?.recommended_ambulances || fallbackAmbulances;
  const requirements = recommendations?.requirements;

  return (
    <div style={{ minHeight: '100vh', padding: '16px 20px 28px' }}>
      <div style={{ maxWidth: 1440, margin: '0 auto' }}>
        {/* Top Command Header */}
        <header
          className="glass-card"
          style={{
            padding: '14px 22px',
            marginBottom: 18,
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 12,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <div
              style={{
                width: 42,
                height: 42,
                borderRadius: 12,
                background: 'linear-gradient(135deg, #e11d48, #be123c)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#fff',
                boxShadow: '0 8px 18px rgba(225, 29, 72, 0.25)',
              }}
            >
              <ShieldAlert size={22} />
            </div>
            <div>
              <div style={{ fontSize: 20, fontWeight: 900, letterSpacing: '-0.4px' }}>
                GoldenHour <span style={{ color: '#e11d48' }}>AI</span> — Dispatcher Command
              </div>
              <div style={{ fontSize: 12, color: '#64748b', fontWeight: 500 }}>
                Live Bystander Triage • 10 Chennai Hospitals • Human-in-the-Loop Dispatch
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
            <span
              style={{
                fontSize: 11,
                fontWeight: 700,
                padding: '6px 11px',
                borderRadius: 999,
                background: '#fef3c7',
                color: '#92400e',
                border: '1px solid #fde68a',
              }}
            >
              SIMULATED HOSPITAL & AMBULANCE AVAILABILITY
            </span>

            <span
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
                fontSize: 12,
                fontWeight: 600,
                padding: '6px 12px',
                borderRadius: 999,
                background: '#ccfbf1',
                color: '#0f766e',
              }}
            >
              <Activity size={14} /> Live Sync (5s)
            </span>

            <button
              onClick={loadEmergencies}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
                padding: '8px 12px',
                borderRadius: 12,
                border: 'none',
                background: '#0f172a',
                color: '#fff',
                fontWeight: 700,
                fontSize: 12.5,
                cursor: 'pointer',
              }}
            >
              <RefreshCw size={14} /> Refresh
            </button>
          </div>
        </header>

        {error && (
          <div
            style={{
              background: '#ffe4e6',
              border: '1px solid #fda4af',
              color: '#9f1239',
              padding: '10px 16px',
              borderRadius: 12,
              marginBottom: 16,
              fontSize: 13,
              fontWeight: 600,
            }}
          >
            {error}
          </div>
        )}

        {/* 3-Column Command Grid */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'minmax(270px, 310px) minmax(420px, 1.35fr) minmax(350px, 1fr)',
            gap: 18,
            alignItems: 'start',
          }}
        >
          {/* LEFT: Live Emergency Feed */}
          <section className="glass-card" style={{ padding: 18 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
              <h3 style={{ margin: 0, fontSize: 15, fontWeight: 800 }}>Incoming Emergencies</h3>
              <span
                style={{
                  fontSize: 11,
                  fontWeight: 800,
                  background: '#e2e8f0',
                  padding: '2px 8px',
                  borderRadius: 999,
                }}
              >
                {emergencies.length}
              </span>
            </div>

            {loadingList ? (
              <p style={{ fontSize: 13, color: '#64748b' }}>Loading emergencies...</p>
            ) : emergencies.length === 0 ? (
              <p style={{ fontSize: 13, color: '#64748b' }}>
                No emergencies reported yet. Waiting for live reports from the Bystander App...
              </p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10, maxHeight: '72vh', overflowY: 'auto' }}>
                {emergencies.map((em) => {
                  const active = em.emergency_id === selectedId;
                  const sev = SEVERITY_COLORS[em.severity?.toLowerCase()] || SEVERITY_COLORS.medium;
                  return (
                    <button
                      key={em.emergency_id}
                      onClick={() => setSelectedId(em.emergency_id)}
                      style={{
                        textAlign: 'left',
                        padding: 13,
                        borderRadius: 14,
                        border: active ? '2px solid #0d9488' : '1px solid #e2e8f0',
                        background: active ? '#f0fdfa' : '#ffffff',
                        cursor: 'pointer',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                        <span style={{ fontWeight: 800, fontSize: 13.5, color: '#0f172a' }}>
                          #{em.emergency_id} • {em.emergency_type.replaceAll('_', ' ')}
                        </span>
                        <span
                          style={{
                            fontSize: 10,
                            fontWeight: 800,
                            padding: '2px 7px',
                            borderRadius: 999,
                            background: sev.bg,
                            color: sev.text,
                            border: `1px solid ${sev.border}`,
                          }}
                        >
                          {em.severity.toUpperCase()}
                        </span>
                      </div>
                      <div style={{ fontSize: 12, color: '#475569', marginBottom: 6 }}>
                        {em.patient_condition}
                      </div>
                      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11, color: '#64748b', fontWeight: 600 }}>
                        <span>Status: {em.status.toUpperCase()}</span>
                        <span>{em.latitude.toFixed(3)}, {em.longitude.toFixed(3)}</span>
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </section>

          {/* CENTER: Live Map & Selected Triage */}
          <section style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <div className="glass-card" style={{ padding: 16 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <MapPin size={18} color="#e11d48" />
                  <h3 style={{ margin: 0, fontSize: 15.5, fontWeight: 800 }}>
                    Live Incident & Hospital Map
                  </h3>
                </div>
                {activeEmergency && (
                  <span style={{ fontSize: 12, fontWeight: 600, color: '#475569' }}>
                    GPS: {activeEmergency.latitude.toFixed(4)}, {activeEmergency.longitude.toFixed(4)}
                  </span>
                )}
              </div>

              <EmergencyMap
                emergency={activeEmergency}
                hospitals={hospitals}
                ambulances={ambulances}
                selectedHospitalId={selectedHospitalId}
                selectedAmbulanceId={selectedAmbulanceId}
                onSelectHospital={(id) => setSelectedHospitalId(id)}
              />
            </div>

            {activeEmergency && (
              <div className="glass-card" style={{ padding: 18 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
                  <h3 style={{ margin: 0, fontSize: 16, fontWeight: 800 }}>
                    Incident #{activeEmergency.emergency_id} Triage & Requirements
                  </h3>
                  <button
                    onClick={handleViewSummary}
                    style={{
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: 6,
                      padding: '7px 12px',
                      borderRadius: 10,
                      border: '1px solid #cbd5e1',
                      background: '#ffffff',
                      fontWeight: 700,
                      fontSize: 12,
                      cursor: 'pointer',
                    }}
                  >
                    <FileText size={14} color="#0d9488" /> Summary Report
                  </button>
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, fontSize: 13 }}>
                  <div>
                    <strong>Condition:</strong> {activeEmergency.patient_condition}
                  </div>
                  <div>
                    <strong>Injuries:</strong> {activeEmergency.injury_details || 'None specified'}
                  </div>
                </div>

                {requirements && (
                  <div style={{ marginTop: 12, display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
                    <span style={{ fontSize: 12, fontWeight: 700, color: '#475569' }}>
                      Required Resources:
                    </span>
                    <span
                      style={{
                        fontSize: 11.5,
                        fontWeight: 700,
                        background: '#ccfbf1',
                        color: '#0f766e',
                        padding: '4px 10px',
                        borderRadius: 999,
                      }}
                    >
                      Specialty: {requirements.required_specialty}
                    </span>
                    {requirements.requires_icu && (
                      <span
                        style={{
                          fontSize: 11.5,
                          fontWeight: 700,
                          background: '#ffe4e6',
                          color: '#be123c',
                          padding: '4px 10px',
                          borderRadius: 999,
                        }}
                      >
                        ICU Bed Required
                      </span>
                    )}
                    {requirements.required_equipment.map((eq) => (
                      <span
                        key={eq}
                        style={{
                          fontSize: 11.5,
                          fontWeight: 600,
                          background: '#f1f5f9',
                          color: '#0f172a',
                          padding: '4px 10px',
                          borderRadius: 999,
                          border: '1px solid #e2e8f0',
                        }}
                      >
                        {eq}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}
          </section>

          {/* RIGHT: Hospital Recommendations & Ambulance Dispatch */}
          <section className="glass-card" style={{ padding: 18 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 10 }}>
              <Building2 size={18} color="#0d9488" />
              <h3 style={{ margin: 0, fontSize: 15.5, fontWeight: 800 }}>
                Recommended Hospitals ({hospitals.length})
              </h3>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 10, maxHeight: '42vh', overflowY: 'auto', marginBottom: 14 }}>
              {hospitals.map((h) => {
                const isSelected = h.hospital_id === selectedHospitalId;
                return (
                  <div
                    key={h.hospital_id}
                    onClick={() => setSelectedHospitalId(h.hospital_id)}
                    style={{
                      padding: 12,
                      borderRadius: 14,
                      border: isSelected ? '2px solid #0d9488' : '1px solid #e2e8f0',
                      background: isSelected ? '#f0fdfa' : '#ffffff',
                      cursor: 'pointer',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
                      <div style={{ fontWeight: 800, fontSize: 13.5 }}>{h.name}</div>
                      {h.recommended && (
                        <span
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: 4,
                            fontSize: 10,
                            fontWeight: 800,
                            background: '#fef3c7',
                            color: '#b45309',
                            padding: '3px 8px',
                            borderRadius: 999,
                            whiteSpace: 'nowrap',
                          }}
                        >
                          <Sparkles size={11} /> BEST MATCH
                        </span>
                      )}
                    </div>
                    <div style={{ fontSize: 11.5, color: '#64748b', marginTop: 2 }}>
                      {h.area} • <strong>{h.distance_km ?? '—'} km</strong> (~{h.eta_minutes ?? '—'} min)
                    </div>
                    <div style={{ display: 'flex', gap: 10, fontSize: 11.5, marginTop: 6, fontWeight: 600 }}>
                      <span style={{ color: '#0f766e' }}>ICU: {h.icu_beds_available}</span>
                      <span>General: {h.general_beds_available}</span>
                      <span style={{ display: 'inline-flex', alignItems: 'center', gap: 3 }}>
                        <Stethoscope size={12} /> {h.doctors_on_duty} Doctors
                      </span>
                    </div>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4, marginTop: 6 }}>
                      {h.equipment.slice(0, 4).map((eq) => (
                        <span
                          key={eq}
                          style={{
                            fontSize: 10,
                            background: '#f1f5f9',
                            padding: '2px 6px',
                            borderRadius: 6,
                            color: '#334155',
                          }}
                        >
                          {eq}
                        </span>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
              <Ambulance size={18} color="#6366f1" />
              <h3 style={{ margin: 0, fontSize: 15, fontWeight: 800 }}>Assign Ambulance</h3>
            </div>

            <select
              value={selectedAmbulanceId || ''}
              onChange={(e) => setSelectedAmbulanceId(e.target.value)}
              style={{
                width: '100%',
                padding: '10px 12px',
                borderRadius: 12,
                border: '1px solid #cbd5e1',
                background: '#ffffff',
                fontSize: 13,
                fontWeight: 600,
                marginBottom: 14,
              }}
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
              style={{
                width: '100%',
                display: 'inline-flex',
                alignItems: 'center',
                justifyContent: 'center',
                gap: 8,
                padding: '13px 16px',
                borderRadius: 14,
                border: 'none',
                background: 'linear-gradient(135deg, #e11d48, #be123c)',
                color: '#ffffff',
                fontWeight: 800,
                fontSize: 14,
                cursor: 'pointer',
                boxShadow: '0 8px 20px rgba(225, 29, 72, 0.25)',
              }}
            >
              <CheckCircle2 size={18} />
              {dispatching ? 'Dispatching...' : 'Approve Hospital & Dispatch Ambulance'}
            </button>
          </section>
        </div>
      </div>

      <SummaryReportModal report={summaryReport} onClose={() => setSummaryReport(null)} />
    </div>
  );
}
