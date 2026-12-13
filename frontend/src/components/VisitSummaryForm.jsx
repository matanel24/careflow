import { useEffect, useMemo, useState } from 'react'

const DOCTORS = ['ד"ר רפאל', 'ד"ר יעל לוי', 'ד"ר רון מזרחי', 'ד"ר מיכל כהן', 'ד"ר אמיר שפירא']

function extractLocalDate(appointmentTime) {
  if (!appointmentTime) return ''
  return String(appointmentTime).slice(0, 10)
}

function VisitSummaryForm() {
  const apiUrl = import.meta.env.VITE_API_URL || 'http://localhost:8000'

  const [patients, setPatients] = useState([])
  const [appointments, setAppointments] = useState([])
  const [loadingLists, setLoadingLists] = useState(true)

  const [patientId, setPatientId] = useState('')
  const [appointmentId, setAppointmentId] = useState('')
  const [doctorName, setDoctorName] = useState(DOCTORS[0])
  const [chiefComplaint, setChiefComplaint] = useState('')
  const [clinicalFindings, setClinicalFindings] = useState('')
  const [diagnosis, setDiagnosis] = useState('')
  const [followUpInstructions, setFollowUpInstructions] = useState('')

  const [submitting, setSubmitting] = useState(false)
  const [feedback, setFeedback] = useState(null)

  useEffect(() => {
    let cancelled = false

    async function fetchLists() {
      try {
        const [patientsRes, aptsRes] = await Promise.all([
          fetch(`${apiUrl}/patients`),
          fetch(`${apiUrl}/appointments`),
        ])
        if (!patientsRes.ok) {
          throw new Error('שגיאה בטעינת רשימת המטופלים')
        }
        const patientsData = await patientsRes.json()
        const aptsData = aptsRes.ok ? await aptsRes.json() : []

        if (cancelled) return
        setPatients(patientsData)
        setAppointments(Array.isArray(aptsData) ? aptsData : [])
        if (patientsData.length > 0) {
          setPatientId(String(patientsData[0].id))
        }
      } catch (err) {
        if (!cancelled) {
          setFeedback({ type: 'error', text: err.message })
        }
      } finally {
        if (!cancelled) {
          setLoadingLists(false)
        }
      }
    }

    fetchLists()
    return () => {
      cancelled = true
    }
  }, [apiUrl])

  const selectedPatient = useMemo(
    () => patients.find((p) => String(p.id) === String(patientId)) || null,
    [patients, patientId],
  )

  const patientAppointments = useMemo(() => {
    if (!selectedPatient) return []
    return appointments.filter(
      (apt) => apt.patient_name === selectedPatient.full_name && apt.status !== 'cancelled',
    )
  }, [appointments, selectedPatient])

  const selectedAppointment = useMemo(
    () => patientAppointments.find((apt) => String(apt.id) === String(appointmentId)) || null,
    [patientAppointments, appointmentId],
  )

  const handlePatientChange = (newId) => {
    setPatientId(newId)
    setAppointmentId('')
  }

  const handleAppointmentChange = (newAptId) => {
    setAppointmentId(newAptId)
    const found = patientAppointments.find((apt) => String(apt.id) === String(newAptId))
    if (found?.doctor_name) {
      setDoctorName(found.doctor_name)
    }
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setSubmitting(true)
    setFeedback(null)

    try {
      const payload = {
        patient_id: Number(patientId),
        appointment_id: appointmentId ? Number(appointmentId) : null,
        doctor_name: selectedAppointment ? selectedAppointment.doctor_name : doctorName,
        chief_complaint: chiefComplaint,
        clinical_findings: clinicalFindings,
        diagnosis: diagnosis,
        follow_up_instructions: followUpInstructions,
      }

      const res = await fetch(`${apiUrl}/visit-summaries`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })

      const data = await res.json().catch(() => ({}))
      if (!res.ok) {
        if (Array.isArray(data.detail)) {
          const messages = data.detail
            .map((item) => item.msg?.replace('Value error, ', '') || 'שגיאת קלט')
            .join(' | ')
          throw new Error(messages)
        }
        throw new Error(data.detail || 'שגיאה בשמירת סיכום הביקור')
      }

      const saved = data.visit_summary || {}
      setFeedback({
        type: 'success',
        text: `סיכום הביקור נשמר בהצלחה (${saved.visit_date || 'היום'} • ${saved.doctor_name || doctorName}) ונוסף לתיק המטופל.`,
      })
      setChiefComplaint('')
      setClinicalFindings('')
      setDiagnosis('')
      setFollowUpInstructions('')
      setAppointmentId('')
    } catch (err) {
      setFeedback({ type: 'error', text: err.message })
    } finally {
      setSubmitting(false)
    }
  }

  const inputStyle = {
    width: '100%',
    padding: '0.65rem',
    borderRadius: '8px',
    border: '1px solid #d1d5db',
    fontSize: '1rem',
    boxSizing: 'border-box',
    fontFamily: 'inherit',
  }

  return (
    <section
      style={{
        backgroundColor: '#f8fafc',
        padding: '1.5rem',
        borderRadius: '12px',
        border: '1px solid #e2e8f0',
      }}
    >
      <h2 style={{ marginTop: 0, color: '#0f172a' }}>תיעוד סיכום ביקור קליני</h2>
      <p style={{ marginTop: 0, color: '#475569', fontSize: '0.95rem' }}>
        תיעוד תלונה עיקרית, ממצאים קליניים, אבחנה והנחיות להמשך טיפול בתיק המטופל.
      </p>

      {loadingLists ? (
        <p style={{ color: '#475569' }}>טוען רשימת מטופלים ותורים...</p>
      ) : (
        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
            <div>
              <label style={{ display: 'block', marginBottom: '0.35rem', fontWeight: '600' }}>
                מטופל
              </label>
              <select
                value={patientId}
                onChange={(e) => handlePatientChange(e.target.value)}
                required
                style={inputStyle}
              >
                {patients.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.full_name} (ת״ז {p.id_number})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label style={{ display: 'block', marginBottom: '0.35rem', fontWeight: '600' }}>
                שיוך לתור קיים (אופציונלי)
              </label>
              <select
                value={appointmentId}
                onChange={(e) => handleAppointmentChange(e.target.value)}
                style={inputStyle}
              >
                <option value="">ביקור נוכחי (ללא שיוך לתור)</option>
                {patientAppointments.map((apt) => (
                  <option key={apt.id} value={apt.id}>
                    {extractLocalDate(apt.appointment_time)} — {apt.doctor_name} ({apt.specialty})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label style={{ display: 'block', marginBottom: '0.35rem', fontWeight: '600' }}>
              רופא מטפל
            </label>
            {selectedAppointment ? (
              <div
                style={{
                  padding: '0.65rem 0.85rem',
                  borderRadius: '8px',
                  backgroundColor: '#eff6ff',
                  border: '1px solid #bfdbfe',
                  color: '#1e3a8a',
                  fontSize: '0.95rem',
                }}
              >
                משויך אוטומטית לתור: <strong>{selectedAppointment.doctor_name}</strong> בתאריך{' '}
                <strong>{extractLocalDate(selectedAppointment.appointment_time)}</strong>
              </div>
            ) : (
              <select
                value={doctorName}
                onChange={(e) => setDoctorName(e.target.value)}
                required
                style={inputStyle}
              >
                {DOCTORS.map((doc) => (
                  <option key={doc} value={doc}>
                    {doc}
                  </option>
                ))}
              </select>
            )}
          </div>

          <div>
            <label style={{ display: 'block', marginBottom: '0.35rem', fontWeight: '600' }}>
              תלונה עיקרית (Chief Complaint)
            </label>
            <textarea
              rows={2}
              value={chiefComplaint}
              onChange={(e) => setChiefComplaint(e.target.value)}
              placeholder="לדוגמה: כאבי גרון וחום מזה יומיים"
              required
              style={inputStyle}
            />
          </div>

          <div>
            <label style={{ display: 'block', marginBottom: '0.35rem', fontWeight: '600' }}>
              ממצאים קליניים (Clinical Findings)
            </label>
            <textarea
              rows={3}
              value={clinicalFindings}
              onChange={(e) => setClinicalFindings(e.target.value)}
              placeholder="לדוגמה: אודם בלוע, חום 38.2, ריאות נקיות בהאזנה"
              required
              style={inputStyle}
            />
          </div>

          <div>
            <label style={{ display: 'block', marginBottom: '0.35rem', fontWeight: '600' }}>
              אבחנה (Diagnosis)
            </label>
            <input
              type="text"
              value={diagnosis}
              onChange={(e) => setDiagnosis(e.target.value)}
              placeholder="לדוגמה: דלקת גרון חריפה"
              required
              style={inputStyle}
            />
          </div>

          <div>
            <label style={{ display: 'block', marginBottom: '0.35rem', fontWeight: '600' }}>
              הנחיות להמשך טיפול / מעקב (Follow-up Instructions)
            </label>
            <textarea
              rows={2}
              value={followUpInstructions}
              onChange={(e) => setFollowUpInstructions(e.target.value)}
              placeholder="לדוגמה: מנוחה, שתייה מרובה, ביקורת בעוד 5 ימים אם החום נמשך"
              style={inputStyle}
            />
          </div>

          <button
            type="submit"
            disabled={submitting || !patientId}
            style={{
              padding: '0.75rem 1.25rem',
              backgroundColor: submitting ? '#93c5fd' : '#2563eb',
              color: 'white',
              border: 'none',
              borderRadius: '8px',
              fontSize: '1rem',
              fontWeight: '600',
              cursor: submitting ? 'not-allowed' : 'pointer',
              alignSelf: 'flex-start',
            }}
          >
            {submitting ? 'שומר סיכום...' : 'שמור וסיים סיכום ביקור'}
          </button>
        </form>
      )}

      {feedback && (
        <div
          style={{
            marginTop: '1rem',
            padding: '0.85rem 1rem',
            borderRadius: '8px',
            backgroundColor: feedback.type === 'success' ? '#dcfce7' : '#fee2e2',
            color: feedback.type === 'success' ? '#166534' : '#991b1b',
            border: `1px solid ${feedback.type === 'success' ? '#bbf7d0' : '#fecaca'}`,
          }}
        >
          {feedback.text}
        </div>
      )}
    </section>
  )
}

export default VisitSummaryForm
