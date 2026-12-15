import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  Ambulance,
  Building2,
  CheckCircle2,
  Compass,
  LogOut,
  MapPin,
  Navigation,
  Phone,
  ShieldAlert,
} from 'lucide-react';
import {
  fetchAssignment,
  loginAmbulance,
  updateEmergencyStatus,
} from './api/ambulanceApi';
import DriverRouteMap from './components/DriverRouteMap';

const CHENNAI_PRESETS = [
  { label: 'CIT Kundrathur', lat: 12.9718, lng: 80.0431 },
  { label: 'Porur Junction', lat: 13.0358, lng: 80.1588 },
  { label: 'Tambaram', lat: 12.9249, lng: 80.1145 },
  { label: 'Guindy', lat: 13.0067, lng: 80.2206 },
];

const DRIVER_STATUS_FLOW = [
  { value: 'en_route', label: 'Accept & En Route to Patient' },
  { value: 'on_scene', label: 'Arrived On Scene' },
  { value: 'transporting', label: 'Transporting to Hospital' },
  { value: 'arrived', label: 'Arrived at Hospital' },
  { value: 'resolved', label: 'Complete & Available' },
];

export default function App() {
  const [ambulanceName, setAmbulanceName] = useState('');
  const [vanId, setVanId] = useState('');
  const [unitType, setUnitType] = useState('ALS (Advanced Life Support)');
  const [latitude, setLatitude] = useState('12.9718');
  const [longitude, setLongitude] = useState('80.0431');

  const [driverSession, setDriverSession] = useState(null);
  const [assignment, setAssignment] = useState(null);
  const [loggingIn, setLoggingIn] = useState(false);
  const [updatingStatus, setUpdatingStatus] = useState(false);
  const [error, setError] = useState('');

  const handleUseBrowserGps = () => {
    if (!navigator.geolocation) {
      setError('Browser geolocation is not supported.');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLatitude(pos.coords.latitude.toFixed(5));
        setLongitude(pos.coords.longitude.toFixed(5));
        setError('');
      },
      () => setError('Unable to read browser GPS; you can pick a preset or enter coordinates.')
    );
  };

  const handleLogin = async (e) => {
    e.preventDefault();
    if (!ambulanceName.trim() || !vanId.trim()) {
      setError('Please enter both Ambulance Name and Van ID.');
      return;
    }
    setLoggingIn(true);
    setError('');
    try {
      const profile = await loginAmbulance({
        ambulanceName: ambulanceName.trim(),
        vanId: vanId.trim(),
        latitude: parseFloat(latitude),
        longitude: parseFloat(longitude),
        unitType,
      });
      setDriverSession(profile);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoggingIn(false);
    }
  };

  const loadAssignment = useCallback(async () => {
    if (!driverSession?.ambulance_id) return;
    try {
      const data = await fetchAssignment(driverSession.ambulance_id);
      setAssignment(data);
      setError('');
    } catch (err) {
      setError(err.message);
    }
  }, [driverSession]);

  useEffect(() => {
    if (!driverSession) return;
    loadAssignment();
    const timer = setInterval(loadAssignment, 4000);
    return () => clearInterval(timer);
  }, [driverSession, loadAssignment]);

  const handleStatusUpdate = async (newStatus) => {
    const emergencyId = assignment?.emergency?.emergency_id;
    if (!emergencyId) return;
    setUpdatingStatus(true);
    setError('');
    try {
      await updateEmergencyStatus(emergencyId, newStatus);
      await loadAssignment();
    } catch (err) {
      setError(err.message);
    } finally {
      setUpdatingStatus(false);
    }
  };

  if (!driverSession) {
    return (
      <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 20 }}>
        <form
          onSubmit={handleLogin}
          className="glass-card"
          style={{ width: '100%', maxWidth: 480, padding: 30 }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
            <div
              style={{
                width: 44,
                height: 44,
                borderRadius: 12,
                background: 'linear-gradient(135deg, #6d28d9, #4c1d95)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#fff',
              }}
            >
              <Ambulance size={24} />
            </div>
            <div>
              <h1 style={{ margin: 0, fontSize: 21, fontWeight: 900 }}>
                GoldenHour <span style={{ color: '#e11d48' }}>AI</span> — Driver Login
              </h1>
              <p style={{ margin: 0, fontSize: 12.5, color: '#64748b' }}>
                Register your ambulance name, Van ID, and live GPS for dispatch
              </p>
            </div>
          </div>

          <label style={{ display: 'block', fontSize: 12.5, fontWeight: 700, marginBottom: 6 }}>
            Ambulance / Driver Name
          </label>
          <input
            value={ambulanceName}
            onChange={(e) => setAmbulanceName(e.target.value)}
            placeholder="e.g., GoldenHour Rescue 1"
            style={{ width: '100%', padding: '11px 13px', borderRadius: 12, border: '1px solid #cbd5e1', marginBottom: 14, fontSize: 14 }}
          />

          <label style={{ display: 'block', fontSize: 12.5, fontWeight: 700, marginBottom: 6 }}>
            Van ID / Vehicle Number
          </label>
          <input
            value={vanId}
            onChange={(e) => setVanId(e.target.value)}
            placeholder="e.g., TN-01-AMB-777"
            style={{ width: '100%', padding: '11px 13px', borderRadius: 12, border: '1px solid #cbd5e1', marginBottom: 14, fontSize: 14 }}
          />

          <label style={{ display: 'block', fontSize: 12.5, fontWeight: 700, marginBottom: 6 }}>
            Ambulance Unit Type
          </label>
          <select
            value={unitType}
            onChange={(e) => setUnitType(e.target.value)}
            style={{ width: '100%', padding: '11px 13px', borderRadius: 12, border: '1px solid #cbd5e1', marginBottom: 14, fontSize: 14, background: '#fff' }}
          >
            <option>ALS (Advanced Life Support)</option>
            <option>ALS (Cardiac & Trauma)</option>
            <option>BLS (Basic Life Support)</option>
          </select>

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
            <span style={{ fontSize: 12.5, fontWeight: 700 }}>Current Location (GPS)</span>
            <button
              type="button"
              onClick={handleUseBrowserGps}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 5,
                border: 'none',
                background: '#ccfbf1',
                color: '#0f766e',
                padding: '5px 10px',
                borderRadius: 999,
                fontSize: 11.5,
                fontWeight: 700,
                cursor: 'pointer',
              }}
            >
              <Compass size={13} /> Use Browser GPS
            </button>
          </div>

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 10 }}>
            {CHENNAI_PRESETS.map((p) => (
              <button
                key={p.label}
                type="button"
                onClick={() => {
                  setLatitude(String(p.lat));
                  setLongitude(String(p.lng));
                }}
                style={{
                  padding: '5px 9px',
                  borderRadius: 8,
                  border: '1px solid #cbd5e1',
                  background: '#ffffff',
                  fontSize: 11.5,
                  fontWeight: 600,
                  cursor: 'pointer',
                }}
              >
                {p.label}
              </button>
            ))}
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginBottom: 18 }}>
            <input
              value={latitude}
              onChange={(e) => setLatitude(e.target.value)}
              placeholder="Latitude"
              style={{ padding: '10px 12px', borderRadius: 12, border: '1px solid #cbd5e1', fontSize: 13 }}
            />
            <input
              value={longitude}
              onChange={(e) => setLongitude(e.target.value)}
              placeholder="Longitude"
              style={{ padding: '10px 12px', borderRadius: 12, border: '1px solid #cbd5e1', fontSize: 13 }}
            />
          </div>

          {error && (
            <div style={{ background: '#ffe4e6', color: '#9f1239', padding: '9px 12px', borderRadius: 10, fontSize: 12.5, marginBottom: 14, fontWeight: 600 }}>
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loggingIn}
            style={{
              width: '100%',
              padding: '13px 16px',
              borderRadius: 14,
              border: 'none',
              background: 'linear-gradient(135deg, #6d28d9, #4c1d95)',
              color: '#fff',
              fontWeight: 800,
              fontSize: 14.5,
              cursor: 'pointer',
            }}
          >
            {loggingIn ? 'Registering Unit...' : 'Go Online & Register Ambulance'}
          </button>
        </form>
      </div>
    );
  }

  const emergency = assignment?.emergency;
  const hospital = assignment?.hospital;

  return (
    <div style={{ minHeight: '100vh', padding: '16px 20px 28px' }}>
      <div style={{ maxWidth: 1240, margin: '0 auto' }}>
        <header
          className="glass-card"
          style={{
            padding: '14px 22px',
            marginBottom: 18,
            display: 'flex',
            flexWrap: 'wrap',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: 12,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <div
              style={{
                width: 42,
                height: 42,
                borderRadius: 12,
                background: 'linear-gradient(135deg, #6d28d9, #4c1d95)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: '#fff',
              }}
            >
              <Ambulance size={22} />
            </div>
            <div>
              <div style={{ fontSize: 19, fontWeight: 900 }}>
                {driverSession.ambulance_name} • <span style={{ color: '#6d28d9' }}>{driverSession.ambulance_id}</span>
              </div>
              <div style={{ fontSize: 12, color: '#64748b', fontWeight: 600 }}>
                {driverSession.unit_type} • GPS: {driverSession.latitude.toFixed(4)}, {driverSession.longitude.toFixed(4)}
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <span
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
                background: '#ccfbf1',
                color: '#0f766e',
                padding: '6px 12px',
                borderRadius: 999,
                fontSize: 12,
                fontWeight: 700,
              }}
            >
              <Activity size={14} /> Live Dispatch Sync (4s)
            </span>
            <button
              onClick={() => {
                setDriverSession(null);
                setAssignment(null);
              }}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
                padding: '8px 12px',
                borderRadius: 10,
                border: '1px solid #cbd5e1',
                background: '#fff',
                fontWeight: 700,
                cursor: 'pointer',
              }}
            >
              <LogOut size={14} /> Sign Out
            </button>
          </div>
        </header>

        {error && (
          <div style={{ background: '#ffe4e6', color: '#9f1239', padding: '10px 14px', borderRadius: 12, marginBottom: 14, fontWeight: 600 }}>
            {error}
          </div>
        )}

        {!assignment?.has_assignment ? (
          <div className="glass-card" style={{ padding: 36, textAlign: 'center' }}>
            <Ambulance size={48} color="#6d28d9" style={{ marginBottom: 12 }} />
            <h2 style={{ margin: '0 0 8px' }}>Unit {driverSession.ambulance_id} is Online & Standby</h2>
            <p style={{ margin: 0, color: '#475569', fontSize: 14 }}>
              Waiting for Dispatcher to allocate an emergency and target hospital to your unit...
            </p>
          </div>
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: 'minmax(340px, 1.1fr) minmax(320px, 1fr)', gap: 18 }}>
            {/* LEFT: Route Map & Navigation */}
            <div className="glass-card" style={{ padding: 18 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
                <h3 style={{ margin: 0, fontSize: 16, fontWeight: 800 }}>Live Route & Navigation</h3>
                <span style={{ fontSize: 12, fontWeight: 700, color: '#0d9488' }}>
                  Pickup: {assignment.distance_to_patient_km} km (~{assignment.eta_to_patient_minutes} min)
                </span>
              </div>
              <DriverRouteMap
                ambulance={assignment.ambulance}
                emergency={emergency}
                hospital={hospital}
              />

              <div style={{ display: 'flex', gap: 10, marginTop: 14, flexWrap: 'wrap' }}>
                <a
                  href={`https://www.google.com/maps/dir/?api=1&destination=${emergency.latitude},${emergency.longitude}`}
                  target="_blank"
                  rel="noreferrer"
                  style={{
                    flex: 1,
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    gap: 6,
                    padding: '11px 14px',
                    borderRadius: 12,
                    background: '#e11d48',
                    color: '#fff',
                    textDecoration: 'none',
                    fontWeight: 800,
                    fontSize: 13,
                  }}
                >
                  <Navigation size={15} /> Navigate to Patient
                </a>
                {hospital && (
                  <a
                    href={`https://www.google.com/maps/dir/?api=1&destination=${hospital.latitude},${hospital.longitude}`}
                    target="_blank"
                    rel="noreferrer"
                    style={{
                      flex: 1,
                      display: 'inline-flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      gap: 6,
                      padding: '11px 14px',
                      borderRadius: 12,
                      background: '#0d9488',
                      color: '#fff',
                      textDecoration: 'none',
                      fontWeight: 800,
                      fontSize: 13,
                    }}
                  >
                    <Navigation size={15} /> Navigate to Hospital
                  </a>
                )}
              </div>
            </div>

            {/* RIGHT: Full Dispatch Report & Status Updates */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              <div className="glass-card" style={{ padding: 20 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <ShieldAlert size={18} color="#e11d48" />
                    <h3 style={{ margin: 0, fontSize: 16, fontWeight: 800 }}>
                      Emergency #{emergency.emergency_id} Report
                    </h3>
                  </div>
                  <span style={{ background: '#ffe4e6', color: '#be123c', padding: '4px 10px', borderRadius: 999, fontSize: 11, fontWeight: 800 }}>
                    {emergency.severity.toUpperCase()} • {emergency.status.toUpperCase()}
                  </span>
                </div>
                <p style={{ margin: '4px 0', fontSize: 13.5 }}>
                  <strong>Type:</strong> {emergency.emergency_type.replaceAll('_', ' ')}
                </p>
                <p style={{ margin: '4px 0', fontSize: 13.5 }}>
                  <strong>Patient Condition:</strong> {emergency.patient_condition}
                </p>
                <p style={{ margin: '4px 0', fontSize: 13.5 }}>
                  <strong>Injuries:</strong> {emergency.injury_details || 'None specified'}
                </p>
                <p style={{ margin: '4px 0', fontSize: 13.5, display: 'flex', alignItems: 'center', gap: 5 }}>
                  <MapPin size={14} color="#e11d48" />
                  <strong>Pickup GPS:</strong> {emergency.latitude.toFixed(4)}, {emergency.longitude.toFixed(4)}
                </p>
              </div>

              {hospital && (
                <div className="glass-card" style={{ padding: 20, borderColor: '#99f6e4' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
                    <Building2 size={18} color="#0d9488" />
                    <h3 style={{ margin: 0, fontSize: 16, fontWeight: 800 }}>
                      Destination Hospital: {hospital.name}
                    </h3>
                  </div>
                  <p style={{ margin: '4px 0', fontSize: 13, color: '#475569' }}>
                    {hospital.area} • Distance from pickup: <strong>{assignment.distance_to_hospital_km} km</strong> • ETA:{' '}
                    <strong>~{emergency.assigned_eta_minutes} min</strong>
                  </p>
                  <p style={{ margin: '4px 0', fontSize: 13 }}>
                    <strong>ICU Beds:</strong> {hospital.icu_beds_available} | <strong>Equipment:</strong>{' '}
                    {hospital.equipment.join(', ')}
                  </p>
                  <p style={{ margin: '4px 0', fontSize: 13, display: 'flex', alignItems: 'center', gap: 5 }}>
                    <Phone size={13} color="#0d9488" /> <strong>Emergency Desk:</strong> {hospital.phone}
                  </p>
                </div>
              )}

              <div className="glass-card" style={{ padding: 20 }}>
                <h3 style={{ margin: '0 0 10px', fontSize: 15, fontWeight: 800 }}>
                  Update Live Mission Status
                </h3>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  {DRIVER_STATUS_FLOW.map((step) => {
                    const isCurrent = emergency.status === step.value;
                    return (
                      <button
                        key={step.value}
                        disabled={updatingStatus}
                        onClick={() => handleStatusUpdate(step.value)}
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'space-between',
                          padding: '10px 14px',
                          borderRadius: 12,
                          border: isCurrent ? '2px solid #0d9488' : '1px solid #cbd5e1',
                          background: isCurrent ? '#ccfbf1' : '#ffffff',
                          color: isCurrent ? '#0f766e' : '#0f172a',
                          fontWeight: 700,
                          fontSize: 13,
                          cursor: 'pointer',
                        }}
                      >
                        <span>{step.label}</span>
                        {isCurrent && <CheckCircle2 size={16} color="#0d9488" />}
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
