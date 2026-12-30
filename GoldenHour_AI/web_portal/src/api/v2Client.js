import { getApiBaseUrl } from './client';

const TOKENS = new Map();

export function setRoleToken(slot, token, user) {
  if (!token) {
    TOKENS.delete(slot);
    return;
  }
  TOKENS.set(slot, { token, user });
}

export function getRoleSession(slot) {
  return TOKENS.get(slot) || null;
}

export async function v2Request(path, { token = null, method = 'GET', body = undefined } = {}) {
  const headers = { 'Content-Type': 'application/json' };
  if (token) headers.Authorization = `Bearer ${token}`;

  const res = await fetch(`${getApiBaseUrl()}${path}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  let data = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }
  if (!res.ok) {
    const err = new Error(data?.detail || `Request failed (${res.status})`);
    err.status = res.status;
    err.payload = data;
    throw err;
  }
  return data;
}

export async function loginTestRole(slot, username, pin) {
  const data = await v2Request('/auth/login', {
    method: 'POST',
    body: { username, pin },
  });
  setRoleToken(slot, data.access_token, data.user);
  return data;
}

export const fetchDemoAccounts = () => v2Request('/auth/demo-accounts');
export const fetchDirectory = () => v2Request('/hospitals/directory');

export const createPublicSos = (payload) =>
  v2Request('/reports', { method: 'POST', body: payload });

export const extractEditableAi = (text, language = 'te') =>
  v2Request('/reports/extract-ai', { method: 'POST', body: { text, language } });

export const sendWarmBackup = (token, patientId, body = {}) =>
  v2Request(`/patients/${patientId}/warm-backup`, { token, method: 'POST', body });

export const createManualPhoneReport = (token, payload) =>
  v2Request('/reports/phone-manual', { token, method: 'POST', body: payload });

export const fetchIncidents = (token) => v2Request('/incidents', { token });
export const fetchIncidentById = (token, id) => v2Request(`/incidents/${id}`, { token });
export const claimIncident = (token, id) => v2Request(`/incidents/${id}/claim`, { token, method: 'POST' });
export const linkReports = (token, id, body) => v2Request(`/incidents/${id}/link`, { token, method: 'POST', body });
export const addPatientSlot = (token, id, body) => v2Request(`/incidents/${id}/patients`, { token, method: 'POST', body });

export const fetchUnits = (token, lat, lng) => {
  const q = lat != null && lng != null ? `?lat=${lat}&lng=${lng}` : '';
  return v2Request(`/units${q}`, { token });
};
export const createAssignment = (token, body) => v2Request('/assignments', { token, method: 'POST', body });
export const replyAssignment = (token, id, body) => v2Request(`/assignments/${id}/reply`, { token, method: 'POST', body });
export const updateTripProgress = (token, id, body) => v2Request(`/assignments/${id}/progress`, { token, method: 'PATCH', body });

export const recordObservation = (token, patientId, body) =>
  v2Request(`/patients/${patientId}/observations`, { token, method: 'POST', body });

export const updateFacilityResource = (token, facilityId, body) =>
  v2Request(`/hospitals/${facilityId}/resources`, { token, method: 'PATCH', body });

export const sendReadinessRequests = (token, body) =>
  v2Request('/readiness', { token, method: 'POST', body });
export const replyReadiness = (token, reqId, body) =>
  v2Request(`/readiness/${reqId}/reply`, { token, method: 'POST', body });
export const updatePreparation = (token, reqId, body) =>
  v2Request(`/readiness/${reqId}/preparation`, { token, method: 'POST', body });

export const confirmDestination = (token, patientId, body) =>
  v2Request(`/patients/${patientId}/destination`, { token, method: 'POST', body });

export const sendHandover = (token, patientId, arrivalNow = true) =>
  v2Request(`/handover/${patientId}/send`, { token, method: 'POST', body: { arrival_now: arrivalNow } });
export const receiveHandover = (token, handoverId) =>
  v2Request(`/handover/${handoverId}/receive`, { token, method: 'POST' });
export const ackHandover = (token, handoverId, body) =>
  v2Request(`/handover/${handoverId}/ack`, { token, method: 'POST', body });
export const closePatient = (token, patientId) =>
  v2Request(`/patients/${patientId}/close`, { token, method: 'POST' });

export const fetchTasks = (token) => v2Request('/tasks', { token });
export const ackTask = (token, id, notes = '') => v2Request(`/tasks/${id}/ack`, { token, method: 'POST', body: { notes } });
export const resolveTask = (token, id, notes = '') => v2Request(`/tasks/${id}/resolve`, { token, method: 'POST', body: { notes } });

export const createFamilyLink = (token, body) => v2Request('/family-links', { token, method: 'POST', body });
export const updateFamilyDelivery = (token, linkId, body) =>
  v2Request(`/family-links/${linkId}/delivery-status`, { token, method: 'POST', body });
export const revokeFamilyLink = (token, linkId) =>
  v2Request(`/family-links/${linkId}/revoke`, { token, method: 'POST' });

export const fetchEvents = (token, after = 0) => v2Request(`/events?after=${after}`, { token });
export const fetchAnalytics = (token) => v2Request('/admin/analytics', { token });
export const exportAudit = (token) => v2Request('/admin/audit-export', { token });

export const advanceSimClock = (token, seconds) =>
  v2Request('/simulation/advance-clock', { token, method: 'POST', body: { seconds } });
export const resetSimulation = (token, seedSample = true) =>
  v2Request('/simulation/reset', { token, method: 'POST', body: { seed_sample: seedSample } });

export const parseEmtVitals = (token, patientId, text) =>
  v2Request(`/patients/${patientId}/parse-vitals`, { token, method: 'POST', body: { text } });

export const simulateHospitalCall = (token, requestId, outcome = 'no_answer') =>
  v2Request(`/readiness/${requestId}/simulate-call`, { token, method: 'POST', body: { outcome } });

export function connectLiveEvents(token, onEvent, onStatus) {
  if (!token) return () => {};
  const httpBase = getApiBaseUrl();
  const wsBase = httpBase.replace(/^http:/, 'ws:').replace(/^https:/, 'wss:');
  let ws;
  let closed = false;
  let retryTimer;

  const connect = () => {
    if (closed) return;
    try {
      ws = new WebSocket(`${wsBase}/ws/events?token=${encodeURIComponent(token)}`);
      ws.onopen = () => {
        if (!closed) onStatus?.('ws_connected');
      };
      ws.onmessage = (evt) => {
        if (closed) return;
        try {
          onEvent?.(JSON.parse(evt.data));
        } catch {
          // ignore malformed ping
        }
      };
      ws.onerror = () => {
        if (!closed) onStatus?.('polling_fallback');
      };
      ws.onclose = () => {
        if (closed) return;
        onStatus?.('polling_fallback');
        retryTimer = setTimeout(connect, 5000);
      };
    } catch {
      onStatus?.('polling_fallback');
    }
  };

  connect();
  return () => {
    closed = true;
    clearTimeout(retryTimer);
    try {
      ws?.close();
    } catch {
      // ignore
    }
  };
}
