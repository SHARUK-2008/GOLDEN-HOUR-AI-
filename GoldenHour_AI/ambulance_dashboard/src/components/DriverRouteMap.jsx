import { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

export default function DriverRouteMap({ ambulance, emergency, hospital }) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const layerRef = useRef(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center: [ambulance?.latitude || 12.9718, ambulance?.longitude || 80.0431],
      zoom: 13,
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
    if (!map || !layer || !ambulance) return;

    layer.clearLayers();
    const points = [[ambulance.latitude, ambulance.longitude]];

    L.circleMarker([ambulance.latitude, ambulance.longitude], {
      radius: 10,
      color: '#ffffff',
      fillColor: '#6d28d9',
      fillOpacity: 1,
      weight: 3,
    })
      .bindPopup(`<strong>Your Unit: ${ambulance.ambulance_id}</strong><br/>${ambulance.ambulance_name || ambulance.driver_name}`)
      .addTo(layer);

    if (emergency) {
      points.push([emergency.latitude, emergency.longitude]);
      L.circleMarker([emergency.latitude, emergency.longitude], {
        radius: 10,
        color: '#ffffff',
        fillColor: '#e11d48',
        fillOpacity: 1,
        weight: 3,
      })
        .bindPopup(`<strong>Patient Pickup (#${emergency.emergency_id})</strong><br/>${emergency.patient_condition}`)
        .addTo(layer);

      L.polyline(
        [
          [ambulance.latitude, ambulance.longitude],
          [emergency.latitude, emergency.longitude],
        ],
        { color: '#6d28d9', weight: 3.5, dashArray: '6 6' }
      ).addTo(layer);
    }

    if (hospital && emergency) {
      points.push([hospital.latitude, hospital.longitude]);
      L.circleMarker([hospital.latitude, hospital.longitude], {
        radius: 10,
        color: '#ffffff',
        fillColor: '#0d9488',
        fillOpacity: 1,
        weight: 3,
      })
        .bindPopup(`<strong>Hospital: ${hospital.name}</strong><br/>${hospital.area}`)
        .addTo(layer);

      L.polyline(
        [
          [emergency.latitude, emergency.longitude],
          [hospital.latitude, hospital.longitude],
        ],
        { color: '#0d9488', weight: 3.5 }
      ).addTo(layer);
    }

    if (points.length > 1) {
      map.fitBounds(points, { padding: [36, 36], maxZoom: 14 });
    } else {
      map.setView([ambulance.latitude, ambulance.longitude], 13);
    }
  }, [ambulance, emergency, hospital]);

  return (
    <div style={{ position: 'relative', width: '100%', height: '350px' }}>
      <div ref={containerRef} style={{ width: '100%', height: '100%' }} />
      <div
        style={{
          position: 'absolute',
          bottom: 12,
          left: 12,
          zIndex: 1000,
          background: 'rgba(255,255,255,0.92)',
          padding: '6px 10px',
          borderRadius: 10,
          border: '1px solid #e2e8f0',
          fontSize: 11,
          display: 'flex',
          gap: 10,
          fontWeight: 700,
        }}
      >
        <span style={{ color: '#6d28d9' }}>● Your Ambulance</span>
        <span style={{ color: '#e11d48' }}>● Patient Pickup</span>
        <span style={{ color: '#0d9488' }}>● Target Hospital</span>
      </div>
    </div>
  );
}
