import { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

// Default center: Chennai Institute of Technology, Kundrathur
const CIT_COORDS = [12.9718, 80.0431];

export default function EmergencyMap({
  emergency,
  hospitals = [],
  ambulances = [],
  selectedHospitalId,
  selectedAmbulanceId,
  onSelectHospital,
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const layerRef = useRef(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: CIT_COORDS,
      zoom: 12,
      zoomControl: true,
    });

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; OpenStreetMap contributors',
      maxZoom: 19,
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
    const layer = layerRef.current;
    if (!map || !layer) return;

    layer.clearLayers();
    const boundsPoints = [];

    const emLat = emergency?.latitude ?? CIT_COORDS[0];
    const emLng = emergency?.longitude ?? CIT_COORDS[1];
    boundsPoints.push([emLat, emLng]);

    // Emergency location marker + outer pulse ring
    L.circleMarker([emLat, emLng], {
      radius: 20,
      color: '#e11d48',
      fillColor: '#e11d48',
      fillOpacity: 0.16,
      weight: 1.5,
    }).addTo(layer);

    const emergencyMarker = L.circleMarker([emLat, emLng], {
      radius: 9,
      color: '#ffffff',
      fillColor: '#e11d48',
      fillOpacity: 1,
      weight: 3,
    }).addTo(layer);

    emergencyMarker.bindPopup(
      emergency
        ? `<strong>Emergency #${emergency.emergency_id}</strong><br/>${emergency.emergency_type}<br/>Severity: ${emergency.severity.toUpperCase()}<br/>GPS: ${emLat.toFixed(4)}, ${emLng.toFixed(4)}`
        : `<strong>Chennai Institute of Technology (Reference)</strong><br/>12.9718, 80.0431`
    );

    let selectedHospital = null;
    hospitals.forEach((h) => {
      const isSelected = h.hospital_id === selectedHospitalId;
      const isRecommended = h.recommended;
      if (isSelected) selectedHospital = h;

      boundsPoints.push([h.latitude, h.longitude]);

      const color = isSelected ? '#0d9488' : isRecommended ? '#d97706' : '#0284c7';
      const marker = L.circleMarker([h.latitude, h.longitude], {
        radius: isSelected ? 11 : isRecommended ? 9 : 7,
        color: '#ffffff',
        fillColor: color,
        fillOpacity: 0.95,
        weight: 2.5,
      }).addTo(layer);

      marker.bindPopup(
        `<strong>${h.name}</strong> ${isRecommended ? '(BEST MATCH)' : ''}<br/>` +
          `${h.area}<br/>` +
          `Distance: ${h.distance_km ?? '—'} km • ETA: ${h.eta_minutes ?? '—'} min<br/>` +
          `ICU Beds: ${h.icu_beds_available} | General: ${h.general_beds_available}<br/>` +
          `Specialties: ${(h.specialties || []).join(', ')}`
      );

      marker.on('click', () => {
        if (onSelectHospital) onSelectHospital(h.hospital_id);
      });
    });

    let selectedAmbulance = null;
    ambulances.forEach((a) => {
      const isSelected = a.ambulance_id === selectedAmbulanceId;
      if (isSelected) selectedAmbulance = a;

      const marker = L.circleMarker([a.latitude, a.longitude], {
        radius: isSelected ? 9 : 6,
        color: '#ffffff',
        fillColor: isSelected ? '#7c3aed' : '#6366f1',
        fillOpacity: 0.9,
        weight: 2,
      }).addTo(layer);

      marker.bindPopup(
        `<strong>${a.ambulance_id}</strong> (${a.unit_type})<br/>` +
          `Driver: ${a.driver_name}<br/>Station: ${a.station_area}`
      );
    });

    // Draw route lines from Ambulance -> Emergency -> Hospital
    if (selectedAmbulance) {
      L.polyline(
        [
          [selectedAmbulance.latitude, selectedAmbulance.longitude],
          [emLat, emLng],
        ],
        { color: '#7c3aed', weight: 3, dashArray: '6 6', opacity: 0.85 }
      ).addTo(layer);
    }

    if (selectedHospital) {
      L.polyline(
        [
          [emLat, emLng],
          [selectedHospital.latitude, selectedHospital.longitude],
        ],
        { color: '#0d9488', weight: 3.5, opacity: 0.9 }
      ).addTo(layer);
    }

    if (boundsPoints.length > 1) {
      map.fitBounds(boundsPoints, { padding: [36, 36], maxZoom: 13 });
    } else {
      map.setView([emLat, emLng], 13);
    }
  }, [emergency, hospitals, ambulances, selectedHospitalId, selectedAmbulanceId, onSelectHospital]);

  return (
    <div style={{ position: 'relative', width: '100%', height: '360px' }}>
      <div ref={containerRef} style={{ width: '100%', height: '100%' }} />
      <div
        style={{
          position: 'absolute',
          bottom: 12,
          left: 12,
          zIndex: 1000,
          background: 'rgba(255,255,255,0.92)',
          backdropFilter: 'blur(8px)',
          padding: '6px 10px',
          borderRadius: 10,
          border: '1px solid #e2e8f0',
          fontSize: 11,
          display: 'flex',
          gap: 10,
          fontWeight: 600,
        }}
      >
        <span style={{ color: '#e11d48' }}>● Emergency</span>
        <span style={{ color: '#0d9488' }}>● Selected Hospital</span>
        <span style={{ color: '#d97706' }}>● Best Match</span>
        <span style={{ color: '#6366f1' }}>● Ambulance</span>
      </div>
    </div>
  );
}
