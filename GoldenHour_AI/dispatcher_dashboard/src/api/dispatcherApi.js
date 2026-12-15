const API_BASE_URL =
  (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8010').replace(/\/+$/, '');

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE_URL}${path}`, {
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
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return res.json();
}

export function fetchEmergencies() {
  return request('/emergency?limit=50');
}

export function fetchHospitals(lat, lng) {
  const params =
    lat != null && lng != null ? `?lat=${encodeURIComponent(lat)}&lng=${encodeURIComponent(lng)}` : '';
  return request(`/dispatcher/hospitals${params}`);
}

export function fetchAmbulances() {
  return request('/dispatcher/ambulances');
}

export function fetchRecommendations(emergencyId) {
  return request(`/dispatcher/emergencies/${emergencyId}/recommendations`);
}

export function confirmDispatch(emergencyId, hospitalId, ambulanceId) {
  return request(`/dispatcher/emergencies/${emergencyId}/dispatch`, {
    method: 'POST',
    body: JSON.stringify({
      hospital_id: hospitalId,
      ambulance_id: ambulanceId,
    }),
  });
}

export function fetchSummaryReport(emergencyId) {
  return request(`/dispatcher/emergencies/${emergencyId}/summary`);
}
