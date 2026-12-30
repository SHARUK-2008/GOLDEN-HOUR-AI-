// Persistent browser localStorage offline queue for EMT observations.
// Stores client_obs_id + original measured_at timestamp so reconnect delivers exact-once.

const STORAGE_KEY = 'goldenhour_offline_crew_obs_v1';

export function loadQueuedObservations() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    const list = raw ? JSON.parse(raw) : [];
    return Array.isArray(list) ? list : [];
  } catch {
    return [];
  }
}

export function saveQueuedObservations(items) {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(items));
  } catch {
    // ignore storage quota errors
  }
}

export function enqueueObservation(patientId, payload) {
  const existing = loadQueuedObservations();
  const clientObsId = payload.client_obs_id || `OBS-OFF-${Date.now()}-${Math.floor(Math.random() * 1000)}`;
  const entry = {
    client_obs_id: clientObsId,
    patient_id: patientId,
    payload: { ...payload, client_obs_id: clientObsId, measured_at: payload.measured_at || new Date().toISOString() },
    queued_at: new Date().toISOString(),
  };
  const updated = [...existing.filter((x) => x.client_obs_id !== clientObsId), entry];
  saveQueuedObservations(updated);
  return updated;
}

export function removeQueuedObservation(clientObsId) {
  const updated = loadQueuedObservations().filter((x) => x.client_obs_id !== clientObsId);
  saveQueuedObservations(updated);
  return updated;
}
