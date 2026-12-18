import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Ambulance,
  BedDouble,
  Building2,
  CheckCircle2,
  Compass,
  LogOut,
  MapPin,
  Phone,
  Stethoscope,
} from 'lucide-react';
import {
  fetchHospitalIncoming,
  fetchHospitals,
  loginHospital,
  updateHospitalResources,
} from '../api/client';
import LocationPickerMap from './LocationPickerMap';

const SPECIALTY_OPTIONS = ['cardiac', 'neurology', 'trauma', 'burns', 'orthopedics', 'general_emergency'];
const EQUIPMENT_OPTIONS = ['Cath Lab', 'CT Scan', 'MRI', 'Ventilator', 'Trauma OT', 'Blood Bank', 'Burn Unit', 'Defibrillator'];

export default function HospitalDashboard() {
  const [name, setName] = useState('');
  const [area, setArea] = useState('Kundrathur, Chennai');
  const [phone, setPhone] = useState('+91-44-4000-0108');
  const [latitude, setLatitude] = useState(12.9718);
  const [longitude, setLongitude] = useState(80.0431);
  const [icuBeds, setIcuBeds] = useState(8);
  const [generalBeds, setGeneralBeds] = useState(25);
  const [doctors, setDoctors] = useState(10);
  const [selectedSpecialties, setSelectedSpecialties] = useState(['trauma', 'cardiac', 'general_emergency']);
  const [selectedEquipment, setSelectedEquipment] = useState(['Ventilator', 'Defibrillator', 'CT Scan', 'Blood Bank']);

  const [existingHospitals, setExistingHospitals] = useState([]);
  const [hospitalSession, setHospitalSession] = useState(null);
  const [incomingData, setIncomingData] = useState(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    fetchHospitals()
      .then((res) => setExistingHospitals(res.hospitals || []))
      .catch(() => {});
  }, []);

  const toggleItem = (list, setList, value) => {
    setList(list.includes(value) ? list.filter((x) => x !== value) : [...list, value]);
  };

  const handleUseBrowserGps = () => {
    if (!navigator.geolocation) {
      setError('Browser geolocation not supported.');
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLatitude(Number(pos.coords.latitude.toFixed(5)));
        setLongitude(Number(pos.coords.longitude.toFixed(5)));
        setError('');
      },
      () => setError('Unable to read GPS; click the map or use default CIT Kundrathur coordinates.')
    );
  };

  const handleLogin = async (e) => {
    e.preventDefault();
    if (!name.trim()) {
      setError('Please enter your Hospital Name.');
      return;
    }
    setSaving(true);
    setError('');
    try {
      const hosp = await loginHospital({
        name: name.trim(),
        area: area.trim() || 'Chennai',
        latitude: Number(latitude),
        longitude: Number(longitude),
        er_available: true,
        icu_beds_available: Number(icuBeds),
        general_beds_available: Number(generalBeds),
        doctors_on_duty: Number(doctors),
        specialties: selectedSpecialties,
        equipment: selectedEquipment,
        specialists_on_duty: selectedSpecialties.map((s) => `${s.toUpperCase()} Specialist`),
        phone: phone.trim() || '+91-44-0000-0108',
      });
      setHospitalSession(hosp);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const loadIncoming = useCallback(async () => {
    if (!hospitalSession?.hospital_id) return;
    try {
      const data = await fetchHospitalIncoming(hospitalSession.hospital_id);
      setIncomingData(data);
      setHospitalSession(data.hospital);
      setError('');
    } catch (err) {
      setError(err.message);
    }
  }, [hospitalSession?.hospital_id]);

  useEffect(() => {
    if (!hospitalSession?.hospital_id) return;
    loadIncoming();
    const timer = setInterval(loadIncoming, 4000);
    return () => clearInterval(timer);
  }, [hospitalSession?.hospital_id, loadIncoming]);

  const handleResourcePatch = async (patch) => {
    if (!hospitalSession?.hospital_id) return;
    setSaving(true);
    try {
      const updated = await updateHospitalResources(hospitalSession.hospital_id, patch);
      setHospitalSession(updated);
      await loadIncoming();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  if (!hospitalSession) {
    return (
      <div style={{ maxWidth: 960, margin: '0 auto', display: 'grid', gridTemplateColumns: 'minmax(320px, 1.3fr) minmax(260px, 0.9fr)', gap: 18 }}>
        <form onSubmit={handleLogin} className="neon-glass" style={{ padding: 24 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 14 }}>
            <div style={{ width: 42, height: 42, borderRadius: 12, background: 'linear-gradient(135deg, #0d9488, #0f766e)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#fff' }}>
              <Building2 size={22} />
            </div>
            <div>
              <h2 style={{ margin: 0, fontSize: 19, fontWeight: 900 }}>Register / Open Hospital Portal</h2>
              <p style={{ margin: 0, fontSize: 12, color: '#64748b' }}>
                Enter hospital details and pick your location on the map or via GPS
              </p>
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, marginBottom: 10 }}>
            <div>
              <label style={{ display: 'block', fontSize: 12, fontWeight: 700, marginBottom: 4 }}>Hospital Name</label>
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g., CIT Trauma & Heart Center"
                style={{ width: '100%', padding: '10px 12px', borderRadius: 10, border: '1px solid #cbd5e1', fontSize: 13.5 }}
              />
            </div>
            <div>
              <label style={{ display: 'block', fontSize: 12, fontWeight: 700, marginBottom: 4 }}>Area / City</label>
              <input
                value={area}
                onChange={(e) => setArea(e.target.value)}
                style={{ width: '100%', padding: '10px 12px', borderRadius: 10, border: '1px solid #cbd5e1', fontSize: 13.5 }}
              />
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr 1fr', gap: 8, marginBottom: 12 }}>
            <div>
              <label style={{ display: 'block', fontSize: 11.5, fontWeight: 700, marginBottom: 4 }}>ICU Beds</label>
              <input type="number" min="0" value={icuBeds} onChange={(e) => setIcuBeds(e.target.value)} style={{ width: '100%', padding: '8px 10px', borderRadius: 10, border: '1px solid #cbd5e1' }} />
            </div>
            <div>
              <label style={{ display: 'block', fontSize: 11.5, fontWeight: 700, marginBottom: 4 }}>General Beds</label>
              <input type="number" min="0" value={generalBeds} onChange={(e) => setGeneralBeds(e.target.value)} style={{ width: '100%', padding: '8px 10px', borderRadius: 10, border: '1px solid #cbd5e1' }} />
            </div>
            <div>
              <label style={{ display: 'block', fontSize: 11.5, fontWeight: 700, marginBottom: 4 }}>Doctors</label>
              <input type="number" min="0" value={doctors} onChange={(e) => setDoctors(e.target.value)} style={{ width: '100%', padding: '8px 10px', borderRadius: 10, border: '1px solid #cbd5e1' }} />
            </div>
            <div>
              <label style={{ display: 'block', fontSize: 11.5, fontWeight: 700, marginBottom: 4 }}>Emergency Phone</label>
              <input value={phone} onChange={(e) => setPhone(e.target.value)} style={{ width: '100%', padding: '8px 10px', borderRadius: 10, border: '1px solid #cbd5e1' }} />
            </div>
          </div>

          <div style={{ marginBottom: 10 }}>
            <div style={{ fontSize: 12, fontWeight: 700, marginBottom: 5 }}>Specialties</div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
              {SPECIALTY_OPTIONS.map((sp) => {
                const active = selectedSpecialties.includes(sp);
                return (
                  <button
                    type="button"
                    key={sp}
                    onClick={() => toggleItem(selectedSpecialties, setSelectedSpecialties, sp)}
                    style={{
                      padding: '4px 10px',
                      borderRadius: 999,
                      border: active ? '1.5px solid #0d9488' : '1px solid #cbd5e1',
                      background: active ? '#ccfbf1' : '#fff',
                      color: active ? '#0f766e' : '#475569',
                      fontSize: 11.5,
                      fontWeight: 700,
                      cursor: 'pointer',
                    }}
                  >
                    {sp}
                  </button>
                );
              })}
            </div>
          </div>

          <div style={{ marginBottom: 12 }}>
            <div style={{ fontSize: 12, fontWeight: 700, marginBottom: 5 }}>Available Equipment</div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
              {EQUIPMENT_OPTIONS.map((eq) => {
                const active = selectedEquipment.includes(eq);
                return (
                  <button
                    type="button"
                    key={eq}
                    onClick={() => toggleItem(selectedEquipment, setSelectedEquipment, eq)}
                    style={{
                      padding: '4px 10px',
                      borderRadius: 999,
                      border: active ? '1.5px solid #0284c7' : '1px solid #cbd5e1',
                      background: active ? '#e0f2fe' : '#fff',
                      color: active ? '#0369a1' : '#475569',
                      fontSize: 11.5,
                      fontWeight: 700,
                      cursor: 'pointer',
                    }}
                  >
                    {eq}
                  </button>
                );
              })}
            </div>
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
            <span style={{ fontSize: 12, fontWeight: 700 }}>
              Location: {latitude}, {longitude}
            </span>
            <div style={{ display: 'flex', gap: 6 }}>
              <button type="button" onClick={handleUseBrowserGps} style={{ display: 'inline-flex', alignItems: 'center', gap: 4, border: 'none', background: '#ccfbf1', color: '#0f766e', padding: '5px 10px', borderRadius: 999, fontSize: 11.5, fontWeight: 700, cursor: 'pointer' }}>
                <Compass size={13} /> Browser GPS
              </button>
              <button
                type="button"
                onClick={() => { setLatitude(12.9718); setLongitude(80.0431); }}
                style={{ border: '1px solid #cbd5e1', background: '#fff', padding: '5px 10px', borderRadius: 999, fontSize: 11.5, fontWeight: 600, cursor: 'pointer' }}
              >
                Default CIT
              </button>
            </div>
          </div>

          <LocationPickerMap
            latitude={latitude}
            longitude={longitude}
            onPick={(lat, lng) => {
              setLatitude(lat);
              setLongitude(lng);
            }}
          />

          {error && (
            <div style={{ marginTop: 10, background: '#ffe4e6', color: '#9f1239', padding: '8px 12px', borderRadius: 10, fontSize: 12.5, fontWeight: 600 }}>
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={saving}
            className="btn-neon-primary"
            style={{
              marginTop: 14,
              width: '100%',
              padding: '13px 16px',
              borderRadius: 14,
              fontWeight: 800,
              fontSize: 14.5,
              cursor: 'pointer',
            }}
          >
            {saving ? 'Registering Hospital...' : 'Open Hospital Command Dashboard'}
          </button>
        </form>

        <div className="neon-glass" style={{ padding: 20 }}>
          <h3 style={{ margin: '0 0 8px', fontSize: 15, fontWeight: 800 }}>Or Open Existing Hospital</h3>
          <p style={{ margin: '0 0 12px', fontSize: 12, color: '#64748b' }}>
            Click any Chennai hospital below to monitor its incoming ambulance & 1 km alerts:
          </p>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8, maxHeight: 540, overflowY: 'auto' }}>
            {existingHospitals.map((h) => (
              <button
                key={h.hospital_id}
                onClick={() => setHospitalSession(h)}
                style={{
                  textAlign: 'left',
                  padding: 11,
                  borderRadius: 12,
                  border: '1px solid #e2e8f0',
                  background: '#fff',
                  cursor: 'pointer',
                }}
              >
                <div style={{ fontWeight: 800, fontSize: 13 }}>{h.name}</div>
                <div style={{ fontSize: 11.5, color: '#64748b' }}>
                  {h.area} • ICU: {h.icu_beds_available} {!h.is_simulated && '• LIVE'}
                </div>
              </button>
            ))}
          </div>
        </div>
      </div>
    );
  }

  const alerts = incomingData?.pre_arrival_alerts || [];
  const patients = incomingData?.incoming_patients || [];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {/* Hospital Header */}
      <div className="neon-glass" style={{ padding: '16px 22px', display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <div style={{ width: 42, height: 42, borderRadius: 12, background: 'linear-gradient(135deg, #0d9488, #0f766e)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#fff' }}>
            <Building2 size={22} />
          </div>
          <div>
            <div style={{ fontSize: 19, fontWeight: 900 }}>{hospitalSession.name}</div>
            <div style={{ fontSize: 12, color: '#64748b', fontWeight: 600 }}>
              {hospitalSession.hospital_id} • {hospitalSession.area} • GPS: {hospitalSession.latitude.toFixed(4)}, {hospitalSession.longitude.toFixed(4)}
            </div>
          </div>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, background: '#ccfbf1', color: '#0f766e', padding: '6px 12px', borderRadius: 999, fontSize: 12, fontWeight: 700 }}>
            <Activity size={14} /> 1 km Proximity Radar (4s)
          </span>
          <button
            onClick={() => { setHospitalSession(null); setIncomingData(null); }}
            style={{ display: 'inline-flex', alignItems: 'center', gap: 6, padding: '8px 12px', borderRadius: 10, border: '1px solid #cbd5e1', background: '#fff', fontWeight: 700, cursor: 'pointer' }}
          >
            <LogOut size={14} /> Switch Hospital
          </button>
        </div>
      </div>

      {/* 1 KM PRE-ARRIVAL ALERTS */}
      {alerts.map((al) => (
        <div
          key={al.emergency_id}
          className="alert-pulse"
          style={{
            background: 'linear-gradient(135deg, #e11d48, #be123c)',
            color: '#fff',
            padding: '16px 22px',
            borderRadius: 18,
            display: 'flex',
            alignItems: 'center',
            gap: 14,
            fontWeight: 800,
            fontSize: 15,
          }}
        >
          <AlertTriangle size={28} />
          <div>
            <div style={{ fontSize: 11, letterSpacing: 1.2, opacity: 0.9 }}>
              IMMEDIATE PRE-ARRIVAL ALERT (&le; 1 KM)
            </div>
            <div>{al.message}</div>
          </div>
        </div>
      ))}

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(300px, 0.9fr) minmax(360px, 1.4fr)', gap: 18 }}>
        {/* Resource Availability Editor */}
        <div className="neon-glass" style={{ padding: 20 }}>
          <h3 style={{ margin: '0 0 14px', fontSize: 16, fontWeight: 800 }}>Live Resource Availability</h3>

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: 12, borderRadius: 12, background: '#f8fafc', border: '1px solid #e2e8f0', marginBottom: 10 }}>
            <span style={{ fontWeight: 700, fontSize: 13.5 }}>Emergency Room (ER)</span>
            <button
              onClick={() => handleResourcePatch({ er_available: !hospitalSession.er_available })}
              style={{
                padding: '6px 14px',
                borderRadius: 999,
                border: 'none',
                background: hospitalSession.er_available ? '#0d9488' : '#e11d48',
                color: '#fff',
                fontWeight: 800,
                cursor: 'pointer',
              }}
            >
              {hospitalSession.er_available ? 'OPEN' : 'FULL'}
            </button>
          </div>

          {[
            { label: 'ICU Beds Available', key: 'icu_beds_available', val: hospitalSession.icu_beds_available, icon: BedDouble },
            { label: 'General Beds Available', key: 'general_beds_available', val: hospitalSession.general_beds_available, icon: BedDouble },
            { label: 'Doctors On Duty', key: 'doctors_on_duty', val: hospitalSession.doctors_on_duty, icon: Stethoscope },
          ].map((row) => (
            <div key={row.key} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: 12, borderRadius: 12, background: '#fff', border: '1px solid #e2e8f0', marginBottom: 10 }}>
              <span style={{ fontWeight: 700, fontSize: 13.5 }}>{row.label}</span>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <button
                  onClick={() => handleResourcePatch({ [row.key]: Math.max(0, row.val - 1) })}
                  style={{ width: 30, height: 30, borderRadius: 8, border: '1px solid #cbd5e1', background: '#f8fafc', fontWeight: 800, cursor: 'pointer' }}
                >
                  -
                </button>
                <span style={{ minWidth: 26, textAlign: 'center', fontWeight: 900, fontSize: 16 }}>{row.val}</span>
                <button
                  onClick={() => handleResourcePatch({ [row.key]: row.val + 1 })}
                  style={{ width: 30, height: 30, borderRadius: 8, border: 'none', background: '#0d9488', color: '#fff', fontWeight: 800, cursor: 'pointer' }}
                >
                  +
                </button>
              </div>
            </div>
          ))}

          <div style={{ fontSize: 12, color: '#64748b', marginTop: 8 }}>
            <strong>Equipment:</strong> {(hospitalSession.equipment || []).join(', ')}
          </div>
          <div style={{ fontSize: 12, color: '#64748b', marginTop: 4, display: 'flex', alignItems: 'center', gap: 5 }}>
            <Phone size={13} /> {hospitalSession.phone}
          </div>
        </div>

        {/* Incoming Patients */}
        <div className="neon-glass" style={{ padding: 20 }}>
          <h3 style={{ margin: '0 0 14px', fontSize: 16, fontWeight: 800 }}>
            Incoming Emergency Patients ({patients.length})
          </h3>

          {patients.length === 0 ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              <div style={{ padding: 18, borderRadius: 16, background: '#fffbeb', border: '1px solid rgba(245,158,11,0.35)' }}>
                <div style={{ fontWeight: 800, fontSize: 14.5, color: '#92400e', marginBottom: 4 }}>
                  1 km Pre-Arrival Radar Active
                </div>
                <p style={{ margin: 0, color: '#57534e', fontSize: 13, lineHeight: 1.5 }}>
                  No ambulances are currently routed to <strong>{hospitalSession.name}</strong>. As soon as a Dispatcher assigns an incoming patient—or an ambulance enters within <strong>1.0 km</strong>—this panel will flash an immediate ER preparation alert.
                </p>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
                <div style={{ padding: 14, borderRadius: 14, border: '1px solid #fde68a', background: '#fff' }}>
                  <div style={{ fontSize: 11.5, fontWeight: 800, color: '#b45309', marginBottom: 4 }}>ACTIVE SPECIALTIES</div>
                  <div style={{ fontSize: 12.5, fontWeight: 600 }}>
                    {(hospitalSession.specialties || []).join(', ') || 'General Emergency'}
                  </div>
                </div>
                <div style={{ padding: 14, borderRadius: 14, border: '1px solid #fde68a', background: '#fff' }}>
                  <div style={{ fontSize: 11.5, fontWeight: 800, color: '#b45309', marginBottom: 4 }}>ER READINESS PROTOCOL</div>
                  <div style={{ fontSize: 12.5, color: '#57534e' }}>
                    Keep ICU &amp; General bed counts updated on the left so Dispatchers route accurately.
                  </div>
                </div>
              </div>
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {patients.map(({ emergency, ambulance, clinical_requirements: reqs, ambulance_distance_km, eta_minutes, pre_arrival_alert }) => (
                <div
                  key={emergency.emergency_id}
                  style={{
                    padding: 16,
                    borderRadius: 16,
                    border: pre_arrival_alert ? '2px solid #e11d48' : '1px solid #cbd5e1',
                    background: pre_arrival_alert ? '#fff1f2' : '#ffffff',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                    <span style={{ fontWeight: 900, fontSize: 15 }}>
                      Emergency #{emergency.emergency_id} — {emergency.emergency_type.replaceAll('_', ' ')}
                    </span>
                    <span style={{ fontSize: 11, fontWeight: 800, padding: '4px 10px', borderRadius: 999, background: pre_arrival_alert ? '#e11d48' : '#ccfbf1', color: pre_arrival_alert ? '#fff' : '#0f766e' }}>
                      {pre_arrival_alert ? 'ARRIVING <= 1 KM!' : emergency.status.toUpperCase()}
                    </span>
                  </div>
                  <p style={{ margin: '4px 0', fontSize: 13 }}>
                    <strong>Condition:</strong> {emergency.patient_condition} ({emergency.severity.toUpperCase()})
                  </p>
                  <p style={{ margin: '4px 0', fontSize: 13 }}>
                    <strong>Prepare Equipment:</strong> {reqs.required_equipment.join(', ')} {reqs.requires_icu ? '• ICU BED NEEDED' : ''}
                  </p>
                  {ambulance && (
                    <p style={{ margin: '6px 0 0', fontSize: 12.5, color: '#4c1d95', fontWeight: 700, display: 'flex', alignItems: 'center', gap: 6 }}>
                      <Ambulance size={15} />
                      {ambulance.ambulance_id} ({ambulance.driver_name}) • Distance to Hospital:{' '}
                      <strong>{ambulance_distance_km ?? '—'} km</strong> (ETA ~{eta_minutes ?? '—'} min)
                    </p>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
