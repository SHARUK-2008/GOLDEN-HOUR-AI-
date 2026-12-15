import { CheckCircle2, Copy, Printer, X } from 'lucide-react';
import { useState } from 'react';

export default function SummaryReportModal({ report, onClose }) {
  const [copied, setCopied] = useState(false);
  if (!report) return null;

  const { emergency, assigned_hospital: hospital, assigned_ambulance: ambulance } = report;

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(report.summary_text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // ignore clipboard errors
    }
  };

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 2000,
        background: 'rgba(15, 23, 42, 0.45)',
        backdropFilter: 'blur(6px)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: 20,
      }}
    >
      <div
        className="glass-card"
        style={{
          width: '100%',
          maxWidth: 720,
          maxHeight: '90vh',
          overflowY: 'auto',
          padding: 28,
          background: '#ffffff',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
          <div>
            <span
              style={{
                fontSize: 11,
                fontWeight: 800,
                letterSpacing: 1,
                color: '#0d9488',
                background: '#ccfbf1',
                padding: '4px 10px',
                borderRadius: 999,
              }}
            >
              DISPATCH SUMMARY REPORT
            </span>
            <h2 style={{ margin: '8px 0 2px', fontSize: 22 }}>
              Emergency #{emergency.emergency_id} — {emergency.emergency_type.replaceAll('_', ' ')}
            </h2>
            <p style={{ margin: 0, fontSize: 12, color: '#64748b' }}>
              Generated: {new Date(report.report_generated_at).toLocaleString()}
            </p>
          </div>
          <button
            onClick={onClose}
            style={{
              border: '1px solid #e2e8f0',
              background: '#f8fafc',
              borderRadius: 10,
              padding: 8,
              cursor: 'pointer',
            }}
          >
            <X size={18} />
          </button>
        </div>

        <div
          style={{
            background: '#fffbeb',
            border: '1px solid #fde68a',
            color: '#92400e',
            padding: '8px 12px',
            borderRadius: 10,
            fontSize: 12,
            fontWeight: 600,
            marginBottom: 16,
          }}
        >
          {report.data_notice}
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14, marginBottom: 16 }}>
          <div style={{ padding: 14, borderRadius: 14, border: '1px solid #e2e8f0', background: '#f8fafc' }}>
            <div style={{ fontSize: 11, fontWeight: 800, color: '#64748b', marginBottom: 6 }}>
              PATIENT & LOCATION
            </div>
            <p style={{ margin: '4px 0', fontSize: 13 }}>
              <strong>Condition:</strong> {emergency.patient_condition}
            </p>
            <p style={{ margin: '4px 0', fontSize: 13 }}>
              <strong>Injuries:</strong> {emergency.injury_details || 'None reported'}
            </p>
            <p style={{ margin: '4px 0', fontSize: 13 }}>
              <strong>Severity:</strong> {emergency.severity.toUpperCase()}
            </p>
            <p style={{ margin: '4px 0', fontSize: 13 }}>
              <strong>GPS:</strong> {emergency.latitude.toFixed(4)}, {emergency.longitude.toFixed(4)}
            </p>
          </div>

          <div style={{ padding: 14, borderRadius: 14, border: '1px solid #e2e8f0', background: '#f8fafc' }}>
            <div style={{ fontSize: 11, fontWeight: 800, color: '#64748b', marginBottom: 6 }}>
              CLINICAL REQUIREMENTS
            </div>
            <p style={{ margin: '4px 0', fontSize: 13 }}>
              <strong>Specialty:</strong> {report.clinical_requirements.required_specialty}
            </p>
            <p style={{ margin: '4px 0', fontSize: 13 }}>
              <strong>ICU Required:</strong> {report.clinical_requirements.requires_icu ? 'Yes' : 'No'}
            </p>
            <p style={{ margin: '4px 0', fontSize: 13 }}>
              <strong>Equipment:</strong> {report.clinical_requirements.required_equipment.join(', ')}
            </p>
          </div>
        </div>

        {hospital && (
          <div
            style={{
              padding: 16,
              borderRadius: 14,
              border: '1px solid #99f6e4',
              background: '#f0fdfa',
              marginBottom: 14,
            }}
          >
            <div style={{ fontSize: 11, fontWeight: 800, color: '#0f766e', marginBottom: 6 }}>
              APPROVED RECEIVING HOSPITAL
            </div>
            <div style={{ fontSize: 16, fontWeight: 800 }}>{hospital.name}</div>
            <div style={{ fontSize: 13, color: '#475569', marginTop: 4 }}>
              {hospital.area} • Distance: <strong>{report.distance_km} km</strong> • ETA:{' '}
              <strong>~{report.estimated_arrival_minutes} min</strong>
            </div>
            <div style={{ fontSize: 12.5, color: '#0f172a', marginTop: 6 }}>
              ICU Beds: {hospital.icu_beds_available} | General Beds: {hospital.general_beds_available} | Doctors:{' '}
              {hospital.doctors_on_duty}
            </div>
            <div style={{ fontSize: 12, color: '#475569', marginTop: 4 }}>
              Equipment: {hospital.equipment.join(', ')}
            </div>
          </div>
        )}

        {ambulance && (
          <div
            style={{
              padding: 16,
              borderRadius: 14,
              border: '1px solid #ddd6fe',
              background: '#f5f3ff',
              marginBottom: 16,
            }}
          >
            <div style={{ fontSize: 11, fontWeight: 800, color: '#6d28d9', marginBottom: 6 }}>
              ASSIGNED AMBULANCE UNIT
            </div>
            <div style={{ fontSize: 15, fontWeight: 800 }}>
              {ambulance.ambulance_id} — {ambulance.unit_type}
            </div>
            <div style={{ fontSize: 13, color: '#475569', marginTop: 4 }}>
              Vehicle: {ambulance.vehicle_number} • Driver: {ambulance.driver_name} • Paramedics:{' '}
              {ambulance.paramedics}
            </div>
            <div style={{ fontSize: 12, color: '#475569', marginTop: 4 }}>
              On-board Equipment: {ambulance.equipment.join(', ')}
            </div>
          </div>
        )}

        <div
          style={{
            padding: 14,
            borderRadius: 12,
            background: '#0f172a',
            color: '#f8fafc',
            fontSize: 13,
            lineHeight: 1.5,
            marginBottom: 18,
          }}
        >
          {report.summary_text}
        </div>

        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10 }}>
          <button
            onClick={handleCopy}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 6,
              padding: '10px 16px',
              borderRadius: 12,
              border: '1px solid #cbd5e1',
              background: '#ffffff',
              fontWeight: 700,
              cursor: 'pointer',
            }}
          >
            {copied ? <CheckCircle2 size={16} color="#0d9488" /> : <Copy size={16} />}
            {copied ? 'Copied!' : 'Copy Summary'}
          </button>
          <button
            onClick={() => window.print()}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 6,
              padding: '10px 16px',
              borderRadius: 12,
              border: 'none',
              background: '#0d9488',
              color: '#ffffff',
              fontWeight: 700,
              cursor: 'pointer',
            }}
          >
            <Printer size={16} />
            Print Report
          </button>
        </div>
      </div>
    </div>
  );
}
