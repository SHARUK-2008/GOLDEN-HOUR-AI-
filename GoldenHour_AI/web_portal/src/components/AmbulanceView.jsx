import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  Ambulance,
  BellRing,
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
  fetchDriverAssignment,
  loginAmbulance,
  updateAmbulanceLocation,
  updateEmergencyStatus,
} from '../api/client';
import DriverRouteMap from './DriverRouteMap';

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

export default function AmbulanceView() {
  const [ambulanceName, setAmbulanceName] = useState('');
  const [vanId, setVanId] = useState('');
  const [unitType, setUnitType] = useState('ALS (Advanced Life Support)');
  const [latitude, setLatitude] = useState('12.9718');
  const [longitude, setLongitude] = useState('80.0431');

  const [driverSession, setDriverSession] = useState(null);
  const [assignment, setAssignment] = useState(null);
  const [loggingIn, setLoggingIn] = useState(false);
  const [updating, setUpdating] = useState(false);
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
      () => setError('Unable to read browser GPS; pick a preset or enter coordinates.')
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
      const data = await fetchDriverAssignment(driverSession.ambulance_id);
      setAssignment(data);
      setError('');
    } catch (err) {
      setError(err.message);
    }
  }, [driverSession?.ambulance_id]);

  useEffect(() => {
    if (!driverSession) return;
    loadAssignment();
    const timer = setInterval(loadAssignment, 4000);
    return () => clearInterval(timer);
  }, [driverSession, loadAssignment]);

  const handleStatusUpdate = async (newStatus) => {
    const emergencyId = assignment?.emergency?.emergency_id;
    if (!emergencyId) return;
    setUpdating(true);
    try {
      await updateEmergencyStatus(emergencyId, newStatus);
      await loadAssignment();
    } catch (err) {
      setError(err.message);
    } finally {
      setUpdating(false);
    }
  };

  const handleMoveNearHospital = async () => {
    const hospital = assignment?.hospital;
    if (!hospital || !driverSession?.ambulance_id) return;
    // Offset ~0.005 deg (~0.55 km) from target hospital to trigger the <= 1 km pre-arrival alert!
    const nearLat = Number((hospital.latitude + 0.0045).toFixed(5));
    const nearLng = Number((hospital.longitude + 0.0025).toFixed(5));
    setUpdating(true);
    try {
      await updateAmbulanceLocation(driverSession.ambulance_id, nearLat, nearLng);
      setDriverSession((prev) => ({ ...prev, latitude: nearLat, longitude: nearLng }));
      await loadAssignment();
    } catch (err) {
      setError(err.message);
    } finally {
      setUpdating(false);
    }
  };

  if (!driverSession) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', paddingTop: 12 }}>
        <form onSubmit={handleLogin} className="neon-glass" style={{ width: '100%', maxWidth: 480, padding: 28 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
            <div style={{ width: 44, height: 44, borderRadius: 12, background: 'linear-gradient(135deg, #6d28d9, #4c1d95)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#fff' }}>
              <Ambulance size={24} />
            </div>
            <div>
              <h2 style={{ margin: 0, fontSize: 20, fontWeight: 900 }}>Ambulance Driver Login</h2>
              <p style={{ margin: 0, fontSize: 12, color: '#64748b' }}>
                Register your Ambulance Name, Van ID, and live GPS
              </p>
            </div>
          </div>

          <label style={{ display: 'block', fontSize: 12.5, fontWeight: 700, marginBottom: 5 }}>Ambulance / Driver Name</label>
          <input value={ambulanceName} onChange={(e) => setAmbulanceName(e.target.value)} placeholder="e.g., GoldenHour Rescue 1" style={{ width: '100%', padding: '10px 12px', borderRadius: 12, border: '1px solid #cbd5e1', marginBottom: 12, fontSize: 14 }} />

          <label style={{ display: 'block', fontSize: 12.5, fontWeight: 700, marginBottom: 5 }}>Van ID / Vehicle Number</label>
          <input value={vanId} onChange={(e) => setVanId(e.target.value)} placeholder="e.g., TN-01-AMB-777" style={{ width: '100%', padding: '10px 12px', borderRadius: 12, border: '1px solid #cbd5e1', marginBottom: 12, fontSize: 14 }} />

          <label style={{ display: 'block', fontSize: 12.5, fontWeight: 700, marginBottom: 5 }}>Unit Type</label>
          <select value={unitType} onChange={(e) => setUnitType(e.target.value)} style={{ width: '100%', padding: '10px 12px', borderRadius: 12, border: '1px solid #cbd5e1', marginBottom: 12, fontSize: 14, background: '#fff' }}>
            <option>ALS (Advanced Life Support)</option>
            <option>ALS (Cardiac & Trauma)</option>
            <option>BLS (Basic Life Support)</option>
          </select>

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
            <span style={{ fontSize: 12.5, fontWeight: 700 }}>Current GPS Location</span>
            <button type="button" onClick={handleUseBrowserGps} style={{ display: 'inline-flex', alignItems: 'center', gap: 5, border: 'none', background: '#ccfbf1', color: '#0f766e', padding: '5px 10px', borderRadius: 999, fontSize: 11.5, fontWeight: 700, cursor: 'pointer' }}>
              <Compass size={13} /> Browser GPS
            </button>
          </div>

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 10 }}>
            {CHENNAI_PRESETS.map((p) => (
              <button key={p.label} type="button" onClick={() => { setLatitude(String(p.lat)); setLongitude(String(p.lng)); }} style={{ padding: '5px 9px', borderRadius: 8, border: '1px solid #cbd5e1', background: '#fff', fontSize: 11.5, fontWeight: 600, cursor: 'pointer' }}>
                {p.label}
              </button>
            ))}
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginBottom: 16 }}>
            <input value={latitude} onChange={(e) => setLatitude(e.target.value)} style={{ padding: '10px 12px', borderRadius: 12, border: '1px solid #cbd5e1', fontSize: 13 }} />
            <input value={longitude} onChange={(e) => setLongitude(e.target.value)} style={{ padding: '10px 12px', borderRadius: 12, border: '1px solid #cbd5e1', fontSize: 13 }} />
          </div>

          {error && <div style={{ background: '#ffe4e6', color: '#9f1239', padding: '9px 12px', borderRadius: 10, fontSize: 12.5, marginBottom: 12, fontWeight: 600 }}>{error}</div>}

          <button type="submit" disabled={loggingIn} className="btn-neon-primary" style={{ width: '100%', padding: '13px 16px', borderRadius: 14, fontWeight: 800, fontSize: 14.5, cursor: 'pointer' }}>
            {loggingIn ? 'Registering...' : 'Go Online & Register Ambulance'}
          </button>
        </form>
      </div>
    );
  }

  const emergency = assignment?.emergency;
  const hospital = assignment?.hospital;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="neon-glass" style={{ padding: '14px 20px', display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <div style={{ width: 40, height: 40, borderRadius: 12, background: 'linear-gradient(135deg, #6d28d9, #4c1d95)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#fff' }}>
            <Ambulance size={20} />
          </div>
          <div>
            <div style={{ fontSize: 18, fontWeight: 900 }}>
              {driverSession.ambulance_name} • <span style={{ color: '#6d28d9' }}>{driverSession.ambulance_id}</span>
            </div>
            <div style={{ fontSize: 12, color: '#64748b', fontWeight: 600 }}>
              GPS: {driverSession.latitude.toFixed(4)}, {driverSession.longitude.toFixed(4)}
            </div>
          </div>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, background: '#ccfbf1', color: '#0f766e', padding: '6px 12px', borderRadius: 999, fontSize: 12, fontWeight: 700 }}>
            <Activity size={14} /> Live Sync (4s)
          </span>
          <button onClick={() => { setDriverSession(null); setAssignment(null); }} style={{ display: 'inline-flex', alignItems: 'center', gap: 6, padding: '8px 12px', borderRadius: 10, border: '1px solid #cbd5e1', background: '#fff', fontWeight: 700, cursor: 'pointer' }}>
            <LogOut size={14} /> Sign Out
          </button>
        </div>
      </div>

      {!assignment?.has_assignment ? (
        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(340px, 1.15fr) minmax(300px, 1fr)', gap: 18 }}>
          <div className="neon-glass" style={{ padding: 18 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
              <h3 style={{ margin: 0, fontSize: 16, fontWeight: 800 }}>Live Unit GPS Position</h3>
              <span className="gold-pill" style={{ fontSize: 11, fontWeight: 800, padding: '4px 10px', borderRadius: 999 }}>
                ONLINE &amp; STANDBY
              </span>
            </div>
            <DriverRouteMap ambulance={driverSession} emergency={null} hospital={null} />
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div className="neon-glass" style={{ padding: 22 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 10 }}>
                <Ambulance size={26} color="#d97706" />
                <div>
                  <h3 style={{ margin: 0, fontSize: 17, fontWeight: 800 }}>Unit {driverSession.ambulance_id} Ready</h3>
                  <div style={{ fontSize: 12, color: '#57534e' }}>Awaiting Dispatcher emergency allocation...</div>
                </div>
              </div>
              <p style={{ margin: '0 0 12px', fontSize: 13, color: '#57534e', lineHeight: 1.5 }}>
                Your ambulance is visible as a <strong>LIVE DRIVER</strong> in the Dispatcher Command portal. Once assigned, the patient pickup route, hospital details, and Google Maps links will appear here automatically.
              </p>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                {['Defibrillator', 'Ventilator', 'Oxygen Supply', 'Trauma Kit', '2 Paramedics'].map((item) => (
                  <span key={item} className="gold-pill" style={{ fontSize: 11.5, fontWeight: 700, padding: '4px 10px', borderRadius: 999 }}>
                    ✓ {item}
                  </span>
                ))}
              </div>
            </div>

            <div className="neon-glass" style={{ padding: 18 }}>
              <h4 style={{ margin: '0 0 8px', fontSize: 14.5, fontWeight: 800 }}>Driver Dispatch Protocol</h4>
              <div style={{ fontSize: 12.5, color: '#57534e', lineHeight: 1.6 }}>
                1. Accept assignment &amp; tap <strong>Patient Pickup</strong> navigation.<br />
                2. Update status to <strong>On Scene</strong> &amp; <strong>Transporting</strong>.<br />
                3. Approaching within <strong>1 km</strong> of hospital triggers the ER Pre-Arrival Alert.
              </div>
            </div>
          </div>
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(340px, 1.1fr) minmax(320px, 1fr)', gap: 18 }}>
          <div className="neon-glass" style={{ padding: 18 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
              <h3 style={{ margin: 0, fontSize: 16, fontWeight: 800 }}>Live Route & Navigation</h3>
              <span style={{ fontSize: 12, fontWeight: 700, color: '#0d9488' }}>
                Pickup: {assignment.distance_to_patient_km} km (~{assignment.eta_to_patient_minutes} min)
              </span>
            </div>
            <DriverRouteMap ambulance={assignment.ambulance} emergency={emergency} hospital={hospital} />

            <div style={{ display: 'flex', gap: 10, marginTop: 12, flexWrap: 'wrap' }}>
              <a href={`https://www.google.com/maps/dir/?api=1&destination=${emergency.latitude},${emergency.longitude}`} target="_blank" rel="noreferrer" style={{ flex: 1, display: 'inline-flex', alignItems: 'center', justifyContent: 'center', gap: 6, padding: '10px 12px', borderRadius: 12, background: '#e11d48', color: '#fff', textDecoration: 'none', fontWeight: 800, fontSize: 12.5 }}>
                <Navigation size={15} /> Patient Pickup
              </a>
              {hospital && (
                <a href={`https://www.google.com/maps/dir/?api=1&destination=${hospital.latitude},${hospital.longitude}`} target="_blank" rel="noreferrer" style={{ flex: 1, display: 'inline-flex', alignItems: 'center', justifyContent: 'center', gap: 6, padding: '10px 12px', borderRadius: 12, background: '#0d9488', color: '#fff', textDecoration: 'none', fontWeight: 800, fontSize: 12.5 }}>
                  <Navigation size={15} /> Target Hospital
                </a>
              )}
              {hospital && (
                <button
                  disabled={updating}
                  onClick={handleMoveNearHospital}
                  style={{ width: '100%', display: 'inline-flex', alignItems: 'center', justifyContent: 'center', gap: 6, padding: '10px 12px', borderRadius: 12, border: '1.5px solid #e11d48', background: '#fff1f2', color: '#be123c', fontWeight: 800, fontSize: 12.5, cursor: 'pointer' }}
                >
                  <BellRing size={15} /> Simulate Approach (&lt; 1 km to Hospital — Trigger Alert)
                </button>
              )}
            </div>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div className="neon-glass" style={{ padding: 18 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                <span style={{ fontWeight: 900, fontSize: 15.5, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                  <ShieldAlert size={17} color="#e11d48" /> Emergency #{emergency.emergency_id}
                </span>
                <span style={{ background: '#ffe4e6', color: '#be123c', padding: '3px 9px', borderRadius: 999, fontSize: 11, fontWeight: 800 }}>
                  {emergency.severity.toUpperCase()} • {emergency.status.toUpperCase()}
                </span>
              </div>
              <p style={{ margin: '4px 0', fontSize: 13 }}><strong>Condition:</strong> {emergency.patient_condition}</p>
              <p style={{ margin: '4px 0', fontSize: 13 }}><strong>Injuries:</strong> {emergency.injury_details || 'None specified'}</p>
              <p style={{ margin: '4px 0', fontSize: 13, display: 'flex', alignItems: 'center', gap: 4 }}>
                <MapPin size={13} color="#e11d48" /> {emergency.latitude.toFixed(4)}, {emergency.longitude.toFixed(4)}
              </p>
            </div>

            {hospital && (
              <div className="neon-glass" style={{ padding: 18 }}>
                <div style={{ fontWeight: 900, fontSize: 15, display: 'flex', alignItems: 'center', gap: 6, marginBottom: 6 }}>
                  <Building2 size={17} color="#0d9488" /> Destination: {hospital.name}
                </div>
                <p style={{ margin: '3px 0', fontSize: 12.5, color: '#475569' }}>
                  {hospital.area} • {assignment.distance_to_hospital_km} km • ICU: {hospital.icu_beds_available}
                </p>
                <p style={{ margin: '3px 0', fontSize: 12.5, display: 'flex', alignItems: 'center', gap: 4 }}>
                  <Phone size={12} color="#0d9488" /> {hospital.phone}
                </p>
              </div>
            )}

            <div className="neon-glass" style={{ padding: 18 }}>
              <h4 style={{ margin: '0 0 8px', fontSize: 14, fontWeight: 800 }}>Update Mission Status</h4>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 7 }}>
                {DRIVER_STATUS_FLOW.map((step) => {
                  const isCurrent = emergency.status === step.value;
                  return (
                    <button
                      key={step.value}
                      disabled={updating}
                      onClick={() => handleStatusUpdate(step.value)}
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        padding: '9px 12px',
                        borderRadius: 10,
                        border: isCurrent ? '2px solid #0d9488' : '1px solid #cbd5e1',
                        background: isCurrent ? '#ccfbf1' : '#fff',
                        color: isCurrent ? '#0f766e' : '#0f172a',
                        fontWeight: 700,
                        fontSize: 12.5,
                        cursor: 'pointer',
                      }}
                    >
                      <span>{step.label}</span>
                      {isCurrent && <CheckCircle2 size={15} color="#0d9488" />}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
