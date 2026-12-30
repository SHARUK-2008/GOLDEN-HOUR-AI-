import { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

// Clean Leaflet live map for the unified v2 Hyderabad PS 22 Dispatcher view.
// Plots active incident, registered test ambulances (AMB-HYD-*), and fictional SIM-A/B/C only.
export default function HyderabadLiveMap({ incident, units = [], hospitals = [] }) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const layerRef = useRef(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = L.map(containerRef.current, { zoomControl: true }).setView([17.415, 78.455], 12);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '© OpenStreetMap contributors',
      maxZoom: 18,
    }).addTo(map);
    layerRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
      layerRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const group = layerRef.current;
    if (!map || !group) return;
    group.clearLayers();

    const bounds = [];

    if (incident?.latitude != null && incident?.longitude != null) {
      const incPos = [incident.latitude, incident.longitude];
      bounds.push(incPos);
      L.circleMarker(incPos, {
        radius: 11,
        color: '#991b1b',
        fillColor: '#ef4444',
        fillOpacity: 0.9,
        weight: 3,
      })
        .bindPopup(`<strong>${incident.incident_id}</strong><br/>${incident.area || 'Incident'}<br/>Priority: ${incident.verified_priority}`)
        .addTo(group);
    }

    units.forEach((u) => {
      if (u.latitude == null || u.longitude == null) return;
      const pos = [u.latitude, u.longitude];
      bounds.push(pos);
      const color = u.status === 'available' ? '#0b6e65' : u.status === 'reserved' ? '#d97706' : '#dc2626';
      L.circleMarker(pos, {
        radius: 8,
        color: '#ffffff',
        fillColor: color,
        fillOpacity: 0.95,
        weight: 2,
      })
        .bindPopup(`<strong>${u.unit_id}</strong> (${u.status})<br/>${u.unit_type}<br/>${u.zone}`)
        .addTo(group);

      if (incident?.latitude != null && incident?.longitude != null && u.status !== 'available') {
        L.polyline([pos, [incident.latitude, incident.longitude]], {
          color: '#d97706',
          weight: 2.5,
          dashArray: '6, 6',
        }).addTo(group);
      }
    });

    const confirmedFacId = incident?.patients?.[0]?.confirmed_facility_id || null;
    hospitals.forEach((h) => {
      if (h.latitude == null || h.longitude == null) return;
      const pos = [h.latitude, h.longitude];
      bounds.push(pos);
      const isConfirmed = h.facility_id === confirmedFacId;
      const fill = isConfirmed ? '#0b6e65' : h.any_expired ? '#94a3b8' : '#0e2433';
      L.circleMarker(pos, {
        radius: isConfirmed ? 11 : 8,
        color: isConfirmed ? '#fde68a' : '#ffffff',
        fillColor: fill,
        fillOpacity: 0.95,
        weight: isConfirmed ? 3 : 2,
      })
        .bindPopup(`<strong>${h.facility_id}</strong> (Fictional Test)<br/>${h.name}<br/>${h.any_expired ? 'STALE / EXPIRED' : 'Fresh capacity'}`)
        .addTo(group);

      if (isConfirmed && incident?.latitude != null && incident?.longitude != null) {
        L.polyline([[incident.latitude, incident.longitude], pos], {
          color: '#0b6e65',
          weight: 3.5,
        }).addTo(group);
      }
    });

    if (bounds.length > 1) {
      map.fitBounds(bounds, { padding: [26, 26], maxZoom: 13 });
    } else if (bounds.length === 1) {
      map.setView(bounds[0], 13);
    }
  }, [incident, units, hospitals]);

  return (
    <div style={{ borderRadius: 14, overflow: 'hidden', border: '1px solid #cbd5e1', background: '#fff' }}>
      <div style={{ padding: '6px 12px', background: '#0e2433', color: '#fde68a', fontSize: 11, fontWeight: 700, display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 6 }}>
        <span>Hyderabad Test Corridor Map (Fictional SIM-A/B/C &amp; Test Fleet)</span>
        <span style={{ color: '#e2e8f0', fontWeight: 600 }}>● Red: Incident · ● Teal/Gold: Units · ● Dark/Teal: SIM Hospitals</span>
      </div>
      <div ref={containerRef} style={{ height: 220, width: '100%' }} />
    </div>
  );
}
