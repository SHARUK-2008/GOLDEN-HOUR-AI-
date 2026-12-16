let customApiUrl = null;

export function getApiBaseUrl() {
  if (customApiUrl) return customApiUrl;
  return (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8010').replace(/\/+$/, '');
}

export function setApiBaseUrl(url) {
  const cleaned = (url || '').trim().replace(/\/+$/, '');
  customApiUrl = cleaned || null;
}

async function request(path, options = {}) {
  const res = await fetch(`${getApiBaseUrl()}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) detail = data.detail;
    } catch {
      // ignore non-json error
    }
    throw new Error(detail);
  }
  return res.json();
}

// Dispatcher
export const fetchEmergencies = () => request('/emergency?limit=50');
export const fetchHospitals = (lat, lng) => {
  const params = lat != null && lng != null ? `?lat=${encodeURIComponent(lat)}&lng=${encodeURIComponent(lng)}` : '';
  return request(`/dispatcher/hospitals${params}`);
};
export const fetchAmbulances = () => request('/dispatcher/ambulances');
export const fetchRecommendations = (id) => request(`/dispatcher/emergencies/${id}/recommendations`);
export const confirmDispatch = (emergencyId, hospitalId, ambulanceId) =>
  request(`/dispatcher/emergencies/${emergencyId}/dispatch`, {
    method: 'POST',
    body: JSON.stringify({ hospital_id: hospitalId, ambulance_id: ambulanceId }),
  });
export const fetchSummaryReport = (id) => request(`/dispatcher/emergencies/${id}/summary`);

// Ambulance Driver
export const loginAmbulance = ({ ambulanceName, vanId, latitude, longitude, unitType }) =>
  request('/ambulance/login', {
    method: 'POST',
    body: JSON.stringify({
      ambulance_name: ambulanceName,
      van_id: vanId,
      latitude,
      longitude,
      unit_type: unitType,
    }),
  });
export const fetchDriverAssignment = (vanId) => request(`/ambulance/${encodeURIComponent(vanId)}/assignment`);
export const updateAmbulanceLocation = (vanId, latitude, longitude) =>
  request(
    `/ambulance/${encodeURIComponent(vanId)}/location?latitude=${encodeURIComponent(latitude)}&longitude=${encodeURIComponent(longitude)}`,
    { method: 'PATCH' }
  );
export const updateEmergencyStatus = (emergencyId, status) =>
  request(`/emergency/${emergencyId}/status`, {
    method: 'PATCH',
    body: JSON.stringify({ status }),
  });

// Hospital Staff
export const loginHospital = (payload) =>
  request('/hospital/login', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
export const updateHospitalResources = (hospitalId, payload) =>
  request(`/hospital/${encodeURIComponent(hospitalId)}/resources`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
export const fetchHospitalIncoming = (hospitalId) =>
  request(`/hospital/${encodeURIComponent(hospitalId)}/incoming`);
