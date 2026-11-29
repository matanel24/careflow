import { useEffect, useState } from 'react'

function PrescriptionForm() {
  const apiUrl = import.meta.env.VITE_API_URL || 'http://localhost:8000'

  const [patients, setPatients] = useState([])
  const [medications, setMedications] = useState([])
  const [loadingLists, setLoadingLists] = useState(true)

  const [patientId, setPatientId] = useState('')
  const [medicationId, setMedicationId] = useState('')
  const [dosage, setDosage] = useState('')
  const [quantity, setQuantity] = useState('')
  const [expirationDate, setExpirationDate] = useState('')
  const [doctorName, setDoctorName] = useState('ד"ר יעל לוי')

  const [submitting, setSubmitting] = useState(false)
  const [feedback, setFeedback] = useState(null)

  const doctors = ['ד"ר יעל לוי', 'ד"ר רון מזרחי', 'ד"ר מיכל כהן', 'ד"ר אמיר שפירא']

  useEffect(() => {
    const fetchLists = async () => {
      try {
        const [patientsRes, medsRes] = await Promise.all([
          fetch(`${apiUrl}/patients`),
          fetch(`${apiUrl}/medications`),
        ])

        if (!patientsRes.ok || !medsRes.ok) {
          throw new Error('שגיאה בטעינת רשימת מטופלים או תרופות')
        }

        const patientsData = await patientsRes.json()
        const medsData = await medsRes.json()

        setPatients(patientsData)
        setMedications(medsData)

        if (patientsData.length > 0) setPatientId(String(patientsData[0].id))
        if (medsData.length > 0) setMedicationId(String(medsData[0].id))
      } catch (err) {
        setFeedback({ type: 'error', text: err.message })
      } finally {
        setLoadingLists(false)
      }
    }

    fetchLists()
  }, [apiUrl])

  const handleSubmit = async (e) => {
    e.preventDefault()
    setSubmitting(true)
    setFeedback(null)

    try {
      const res = await fetch(`${apiUrl}/prescriptions`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          patient_id: Number(patientId),
          medication_id: Number(medicationId),
          dosage: dosage,
          quantity: Number(quantity),
          doctor_name: doctorName,
          expiration_date: expirationDate,
        }),
      })

      const data = await res.json()

      if (!res.ok) {
        if (Array.isArray(data.detail)) {
          const messages = data.detail
            .map((item) => item.msg?.replace('Value error, ', '') || 'שגיאת קלט')
            .join(' | ')
          throw new Error(messages)
        }
        throw new Error(data.detail || 'שגיאה בהנפקת המרשם')
      }

      setFeedback({
        type: 'success',
        text: 'המרשם הדיגיטלי הונפק ונשמר בהצלחה בסטטוס Active!',
      })
      setDosage('')
      setQuantity('')
      setExpirationDate('')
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
  }

  if (loadingLists) {
    return <div>טוען נתוני מטופלים ותרופות...</div>
  }

  return (
    <div style={{ maxWidth: '500px' }}>
      <h2 style={{ marginTop: 0 }}>הנפקת מרשם דיגיטלי חדש</h2>

      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        <div>
          <label style={{ display: 'block', marginBottom: '0.35rem', fontWeight: '600' }}>
            רופא מנפיק
          </label>
          <select
            value={doctorName}
            onChange={(e) => setDoctorName(e.target.value)}
            style={inputStyle}
          >
            {doctors.map((doc) => (
              <option key={doc} value={doc}>
                {doc}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label style={{ display: 'block', marginBottom: '0.35rem', fontWeight: '600' }}>
            מטופל
          </label>
          <select
            required
            value={patientId}
            onChange={(e) => setPatientId(e.target.value)}
            style={inputStyle}
          >
            {patients.map((p) => (
              <option key={p.id} value={p.id}>
                {p.full_name} (ת"ז: {p.id_number})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label style={{ display: 'block', marginBottom: '0.35rem', fontWeight: '600' }}>
            תרופה
          </label>
          <select
            required
            value={medicationId}
            onChange={(e) => setMedicationId(e.target.value)}
            style={inputStyle}
          >
            {medications.map((m) => (
              <option key={m.id} value={m.id}>
                {m.name} ({m.dosage})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label style={{ display: 'block', marginBottom: '0.35rem', fontWeight: '600' }}>
            מינון והוראות נטילה
          </label>
          <input
            type="text"
            required
            placeholder='לדוגמה: 500 מ"ג, פעמיים ביום למשך 7 ימים'
            value={dosage}
            onChange={(e) => setDosage(e.target.value)}
            style={inputStyle}
          />
        </div>

        <div>
          <label style={{ display: 'block', marginBottom: '0.35rem', fontWeight: '600' }}>
            כמות לניפוק (יחידות)
          </label>
          <input
            type="number"
            required
            placeholder="14"
            value={quantity}
            onChange={(e) => setQuantity(e.target.value)}
            style={inputStyle}
          />
        </div>

        <div>
          <label style={{ display: 'block', marginBottom: '0.35rem', fontWeight: '600' }}>
            תאריך תוקף מרשם
          </label>
          <input
            type="date"
            required
            value={expirationDate}
            onChange={(e) => setExpirationDate(e.target.value)}
            style={inputStyle}
          />
        </div>

        <button
          type="submit"
          disabled={submitting}
          style={{
            padding: '0.75rem',
            borderRadius: '8px',
            border: 'none',
            backgroundColor: submitting ? '#93c5fd' : '#2563eb',
            color: '#ffffff',
            fontSize: '1rem',
            fontWeight: 'bold',
            cursor: submitting ? 'not-allowed' : 'pointer',
            marginTop: '0.5rem',
          }}
        >
          {submitting ? 'שומר מרשם...' : 'הנפק מרשם'}
        </button>
      </form>

      {feedback && (
        <div
          style={{
            marginTop: '1.25rem',
            padding: '0.85rem 1rem',
            borderRadius: '8px',
            backgroundColor: feedback.type === 'success' ? '#dcfce7' : '#fee2e2',
            color: feedback.type === 'success' ? '#166534' : '#991b1b',
            border: `1px solid ${feedback.type === 'success' ? '#86efac' : '#fca5a5'}`,
            fontWeight: '500',
          }}
        >
          {feedback.text}
        </div>
      )}
    </div>
  )
}

export default PrescriptionForm