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
    } catch {}
  };

  return (
    <div style={{ position: 'fixed', inset: 0, zIndex: 2000, background: 'rgba(15,23,42,0.45)', backdropFilter: 'blur(6px)', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 20 }}>
      <div className="neon-glass" style={{ width: '100%', maxWidth: 700, maxHeight: '90vh', overflowY: 'auto', padding: 26, background: '#fff' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
          <div>
            <span style={{ fontSize: 11, fontWeight: 800, color: '#0d9488', background: '#ccfbf1', padding: '4px 10px', borderRadius: 999 }}>
              DISPATCH SUMMARY REPORT
            </span>
            <h2 style={{ margin: '8px 0 2px', fontSize: 21 }}>
              Emergency #{emergency.emergency_id} — {emergency.emergency_type.replaceAll('_', ' ')}
            </h2>
          </div>
          <button onClick={onClose} style={{ border: '1px solid #e2e8f0', background: '#f8fafc', borderRadius: 10, padding: 8, cursor: 'pointer' }}>
            <X size={18} />
          </button>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 14 }}>
          <div style={{ padding: 12, borderRadius: 12, border: '1px solid #e2e8f0', background: '#f8fafc', fontSize: 13 }}>
            <div><strong>Condition:</strong> {emergency.patient_condition}</div>
            <div><strong>Severity:</strong> {emergency.severity.toUpperCase()}</div>
            <div><strong>GPS:</strong> {emergency.latitude.toFixed(4)}, {emergency.longitude.toFixed(4)}</div>
          </div>
          <div style={{ padding: 12, borderRadius: 12, border: '1px solid #e2e8f0', background: '#f8fafc', fontSize: 13 }}>
            <div><strong>Specialty:</strong> {report.clinical_requirements.required_specialty}</div>
            <div><strong>ICU Needed:</strong> {report.clinical_requirements.requires_icu ? 'Yes' : 'No'}</div>
            <div><strong>Equipment:</strong> {report.clinical_requirements.required_equipment.join(', ')}</div>
          </div>
        </div>

        {hospital && (
          <div style={{ padding: 14, borderRadius: 12, border: '1px solid #99f6e4', background: '#f0fdfa', marginBottom: 12, fontSize: 13 }}>
            <div style={{ fontWeight: 800, fontSize: 15 }}>{hospital.name}</div>
            <div>{hospital.area} • {report.distance_km} km • ETA ~{report.estimated_arrival_minutes} min</div>
          </div>
        )}

        {ambulance && (
          <div style={{ padding: 14, borderRadius: 12, border: '1px solid #ddd6fe', background: '#f5f3ff', marginBottom: 14, fontSize: 13 }}>
            <div style={{ fontWeight: 800 }}>{ambulance.ambulance_id} — {ambulance.driver_name}</div>
            <div>{ambulance.unit_type}</div>
          </div>
        )}

        <div style={{ padding: 12, borderRadius: 10, background: '#0f172a', color: '#f8fafc', fontSize: 13, marginBottom: 16 }}>
          {report.summary_text}
        </div>

        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10 }}>
          <button onClick={handleCopy} style={{ display: 'inline-flex', alignItems: 'center', gap: 6, padding: '9px 14px', borderRadius: 10, border: '1px solid #cbd5e1', background: '#fff', fontWeight: 700, cursor: 'pointer' }}>
            {copied ? <CheckCircle2 size={15} color="#0d9488" /> : <Copy size={15} />}
            {copied ? 'Copied!' : 'Copy'}
          </button>
          <button onClick={() => window.print()} style={{ display: 'inline-flex', alignItems: 'center', gap: 6, padding: '9px 14px', borderRadius: 10, border: 'none', background: '#0d9488', color: '#fff', fontWeight: 700, cursor: 'pointer' }}>
            <Printer size={15} /> Print
          </button>
        </div>
      </div>
    </div>
  );
}
