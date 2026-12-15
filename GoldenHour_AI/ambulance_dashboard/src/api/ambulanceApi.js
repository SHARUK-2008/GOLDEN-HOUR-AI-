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

export function loginAmbulance({ ambulanceName, vanId, latitude, longitude, unitType }) {
  return request('/ambulance/login', {
    method: 'POST',
    body: JSON.stringify({
      ambulance_name: ambulanceName,
      van_id: vanId,
      latitude,
      longitude,
      unit_type: unitType,
    }),
  });
}

export function fetchAssignment(vanId) {
  return request(`/ambulance/${encodeURIComponent(vanId)}/assignment`);
}

export function updateAmbulanceLocation(vanId, latitude, longitude) {
  return request(
    `/ambulance/${encodeURIComponent(vanId)}/location?latitude=${encodeURIComponent(latitude)}&longitude=${encodeURIComponent(longitude)}`,
    { method: 'PATCH' }
  );
}

export function updateEmergencyStatus(emergencyId, status) {
  return request(`/emergency/${emergencyId}/status`, {
    method: 'PATCH',
    body: JSON.stringify({ status }),
  });
}
