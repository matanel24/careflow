import { useEffect, useState } from 'react'
import {
  formatDate,
  hasRecordedHistory,
  partitionAllergies,
} from '../utils/medicalHistory.js'

const apiUrl = import.meta.env.VITE_API_URL || 'http://localhost:8000'

async function fetchPatientHistoryJson(patientId) {
  const res = await fetch(`${apiUrl}/patients/${patientId}/history`)
  const body = await res.json().catch(() => ({}))
  if (!res.ok) {
    throw new Error(body.detail || `שגיאת שרת ${res.status}`)
  }
  return body
}

export function MedicalHistoryRecord({ history }) {
  const { patient, allergies = [], conditions = [], diagnoses = [], visit_summaries: visitSummaries = [] } = history
  const { criticalAllergies, mildAllergies } = partitionAllergies(allergies)
  const hasHistory = hasRecordedHistory(history)

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <header
        style={{
          padding: '1.25rem',
          borderRadius: '10px',
          backgroundColor: '#ffffff',
          border: '1px solid #e5e7eb',
        }}
      >
        {criticalAllergies.length > 0 && (
          <div
            role="alert"
            data-testid="critical-allergy-banner"
            style={{
              padding: '0.85rem 1rem',
              marginBottom: '1rem',
              borderRadius: '8px',
              backgroundColor: '#fef2f2',
              border: '2px solid #dc2626',
              color: '#991b1b',
            }}
          >
            <div style={{ fontWeight: '700', fontSize: '1rem' }}>
              ⚠️ התראת אלרגיה קריטית
            </div>
            <div style={{ marginTop: '0.35rem', fontWeight: '600' }}>
              {criticalAllergies.map((a) => a.allergen).join(' • ')}
            </div>
          </div>
        )}

        {criticalAllergies.length === 0 && mildAllergies.length > 0 && (
          <div
            data-testid="mild-allergy-summary"
            style={{
              padding: '0.65rem 0.9rem',
              marginBottom: '1rem',
              borderRadius: '8px',
              backgroundColor: '#fffbeb',
              border: '1px solid #fcd34d',
              color: '#92400e',
              fontSize: '0.95rem',
            }}
          >
            <strong>אלרגיות קלות:</strong>{' '}
            {mildAllergies.map((a) => a.allergen).join(' • ')}
          </div>
        )}

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '1.25rem', alignItems: 'baseline' }}>
          <h3 style={{ margin: 0, fontSize: '1.25rem', color: '#111827' }}>
            {patient.full_name}
          </h3>
          <span style={metaText}>ת״ז: {patient.id_number}</span>
          <span style={metaText}>טלפון: {patient.phone || '-'}</span>
          <span style={metaText}>תאריך לידה: {formatDate(patient.birth_date)}</span>
        </div>
      </header>

      {!hasHistory ? (
        <div
          data-testid="empty-medical-history"
          aria-label="No recorded medical history"
          style={{
            padding: '1.5rem',
            borderRadius: '10px',
            backgroundColor: '#ffffff',
            border: '1px dashed #cbd5e1',
            textAlign: 'center',
            color: '#475569',
            fontWeight: '500',
          }}
        >
          אין היסטוריה רפואית מתועדת למטופל זה
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <section aria-label="אלרגיות" style={sectionCard}>
            <h3 style={sectionTitle}>אלרגיות</h3>
            {allergies.length === 0 ? (
              <p style={mutedText}>אין אלרגיות מתועדות.</p>
            ) : (
              <ul style={{ listStyle: 'none', padding: 0, margin: 0, display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                {allergies.map((allergy) => {
                  const isCritical = allergy.severity === 'critical'
                  return (
                    <li
                      key={allergy.id}
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        padding: '0.55rem 0.8rem',
                        borderRadius: '8px',
                        backgroundColor: isCritical ? '#fef2f2' : '#f8fafc',
                        border: `1px solid ${isCritical ? '#fecaca' : '#e2e8f0'}`,
                      }}
                    >
                      <span style={{ fontWeight: isCritical ? '700' : '500', color: '#111827' }}>
                        {allergy.allergen}
                      </span>
                      <span
                        style={{
                          padding: '0.2rem 0.6rem',
                          borderRadius: '999px',
                          fontSize: '0.85rem',
                          fontWeight: '600',
                          backgroundColor: isCritical ? '#fee2e2' : '#fef3c7',
                          color: isCritical ? '#991b1b' : '#92400e',
                        }}
                      >
                        {isCritical ? 'קריטית' : 'קלה'}
                      </span>
                    </li>
                  )
                })}
              </ul>
            )}
          </section>

          <section aria-label="מחלות רקע כרוניות" style={sectionCard}>
            <h3 style={sectionTitle}>מחלות רקע כרוניות</h3>
            {conditions.length === 0 ? (
              <p style={mutedText}>אין מחלות רקע מתועדות.</p>
            ) : (
              <table style={tableStyle}>
                <thead>
                  <tr>
                    <th style={thStyle}>מחלה / מצב רפואי</th>
                    <th style={thStyle}>מאז</th>
                  </tr>
                </thead>
                <tbody>
                  {conditions.map((cond) => (
                    <tr key={cond.id}>
                      <td style={tdStyle}>{cond.condition_name}</td>
                      <td style={tdStyle}>{formatDate(cond.since)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>

          <section aria-label="אבחנות עבר" style={sectionCard}>
            <h3 style={sectionTitle}>אבחנות עבר</h3>
            {diagnoses.length === 0 ? (
              <p style={mutedText}>אין אבחנות עבר מתועדות.</p>
            ) : (
              <table style={tableStyle}>
                <thead>
                  <tr>
                    <th style={thStyle}>אבחנה</th>
                    <th style={thStyle}>תאריך אבחנה</th>
                    <th style={thStyle}>רופא מאבחן</th>
                  </tr>
                </thead>
                <tbody>
                  {diagnoses.map((diag) => (
                    <tr key={diag.id}>
                      <td style={tdStyle}>{diag.diagnosis}</td>
                      <td style={tdStyle}>{formatDate(diag.diagnosed_at)}</td>
                      <td style={tdStyle}>{diag.doctor_name}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>

          <section aria-label="סיכומי ביקור קליניים" style={sectionCard}>
            <h3 style={sectionTitle}>סיכומי ביקור קליניים</h3>
            {visitSummaries.length === 0 ? (
              <p style={mutedText}>אין סיכומי ביקור מתועדים.</p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
                {visitSummaries.map((summary) => (
                  <article
                    key={summary.id}
                    data-testid="visit-summary-item"
                    style={{
                      padding: '0.9rem 1rem',
                      borderRadius: '8px',
                      backgroundColor: '#f8fafc',
                      border: '1px solid #e2e8f0',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '0.35rem',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem' }}>
                      <strong style={{ color: '#0f172a' }}>{summary.diagnosis}</strong>
                      <span style={{ color: '#475569', fontSize: '0.9rem' }}>
                        {formatDate(summary.visit_date)} • {summary.doctor_name}
                      </span>
                    </div>
                    <div style={{ fontSize: '0.95rem', color: '#1e293b' }}>
                      <strong>תלונה עיקרית:</strong> {summary.chief_complaint}
                    </div>
                    <div style={{ fontSize: '0.95rem', color: '#1e293b' }}>
                      <strong>ממצאים קליניים:</strong> {summary.clinical_findings}
                    </div>
                    {summary.follow_up_instructions && (
                      <div style={{ fontSize: '0.95rem', color: '#334155' }}>
                        <strong>הנחיות מעקב:</strong> {summary.follow_up_instructions}
                      </div>
                    )}
                  </article>
                ))}
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  )
}

function MedicalHistory() {
  const [patients, setPatients] = useState([])
  const [selectedPatientId, setSelectedPatientId] = useState('')
  const [loadingPatients, setLoadingPatients] = useState(true)
  const [loadingHistory, setLoadingHistory] = useState(false)
  const [history, setHistory] = useState(null)
  const [error, setError] = useState('')

  async function loadPatientHistory(patientId) {
    if (!patientId) return
    setLoadingHistory(true)
    setError('')
    try {
      const body = await fetchPatientHistoryJson(patientId)
      setHistory(body)
    } catch (err) {
      setHistory(null)
      setError(err.message || 'שגיאה בטעינת ההיסטוריה הרפואית')
    } finally {
      setLoadingHistory(false)
    }
  }

  useEffect(() => {
    let cancelled = false

    async function init() {
      try {
        const res = await fetch(`${apiUrl}/patients`)
        const data = await res.json().catch(() => [])
        if (!res.ok) {
          throw new Error(data.detail || `שגיאת שרת ${res.status}`)
        }
        if (cancelled) return
        setPatients(data)
        if (data.length > 0) {
          const firstId = String(data[0].id)
          setSelectedPatientId(firstId)
          setLoadingHistory(true)
          const histBody = await fetchPatientHistoryJson(firstId)
          if (!cancelled) {
            setHistory(histBody)
          }
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || 'שגיאה בטעינת נתוני המטופלים')
        }
      } finally {
        if (!cancelled) {
          setLoadingPatients(false)
          setLoadingHistory(false)
        }
      }
    }

    init()
    return () => {
      cancelled = true
    }
  }, [])

  function handlePatientChange(e) {
    const nextId = e.target.value
    setSelectedPatientId(nextId)
    loadPatientHistory(nextId)
  }

  return (
    <div dir="rtl" style={{ color: '#1f2937' }}>
      <h2 style={{ marginTop: 0, color: '#111827' }}>היסטוריה רפואית של מטופל</h2>

      {loadingPatients ? (
        <p>טוען רשימת מטופלים...</p>
      ) : patients.length === 0 && !error ? (
        <p style={mutedText}>אין מטופלים במערכת.</p>
      ) : (
        <>
          <div style={{ marginBottom: '1.25rem', maxWidth: '420px' }}>
            <label
              htmlFor="medical-history-patient-select"
              style={{ display: 'block', marginBottom: '0.35rem', fontWeight: '600' }}
            >
              בחר מטופל
            </label>
            <select
              id="medical-history-patient-select"
              value={selectedPatientId}
              onChange={handlePatientChange}
              style={{
                width: '100%',
                padding: '0.6rem',
                borderRadius: '8px',
                border: '1px solid #d1d5db',
                fontSize: '1rem',
              }}
            >
              {patients.map((p) => (
                <option key={p.id} value={String(p.id)}>
                  {p.full_name} (ת&quot;ז: {p.id_number})
                </option>
              ))}
            </select>
          </div>

          {error && (
            <div
              role="alert"
              style={{
                padding: '0.85rem 1rem',
                marginBottom: '1rem',
                borderRadius: '8px',
                backgroundColor: '#fee2e2',
                color: '#991b1b',
                border: '1px solid #fca5a5',
              }}
            >
              {error}
            </div>
          )}

          {loadingHistory && <p>טוען היסטוריה רפואית...</p>}

          {!loadingHistory && !error && history && (
            <MedicalHistoryRecord history={history} />
          )}
        </>
      )}
    </div>
  )
}

const sectionCard = {
  padding: '1.1rem 1.25rem',
  borderRadius: '10px',
  backgroundColor: '#ffffff',
  border: '1px solid #e5e7eb',
}

const sectionTitle = {
  marginTop: 0,
  marginBottom: '0.75rem',
  fontSize: '1.05rem',
  color: '#111827',
}

const metaText = {
  color: '#4b5563',
  fontSize: '0.95rem',
}

const mutedText = {
  margin: 0,
  color: '#6b7280',
}

const tableStyle = {
  width: '100%',
  borderCollapse: 'collapse',
}

const thStyle = {
  textAlign: 'right',
  padding: '0.5rem 0.6rem',
  borderBottom: '1px solid #d1d5db',
  color: '#374151',
}

const tdStyle = {
  padding: '0.5rem 0.6rem',
  borderBottom: '1px solid #f1f5f9',
}

export default MedicalHistory
