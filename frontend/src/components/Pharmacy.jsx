import { useState } from 'react'
import LowStockAlert from './LowStockAlert'

const apiUrl = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const STATUS_OPTIONS = [
  { value: 'Active', label: 'פעילים' },
  { value: 'Dispensed', label: 'נופקו' },
  { value: 'All', label: 'הכול' },
]

const STATUS_LABELS = { Active: 'פעיל', Dispensed: 'נופק' }

// No login yet: the pharmacist who dispenses is chosen from this list (fictitious names)
const PHARMACISTS = ['אביתר', 'מיכל כהן', 'יוסי לוי']

function Pharmacy() {
  // Sprint 1: no login yet, so the role is chosen here. Real login comes in a later sprint.
  const [role, setRole] = useState('')
  const [idNumber, setIdNumber] = useState('')
  const [status, setStatus] = useState('Active')
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [pharmacist, setPharmacist] = useState('')
  const [dispensingId, setDispensingId] = useState(null)
  const [message, setMessage] = useState('')
  const [stockVersion, setStockVersion] = useState(0)
  // Story #25: why a dispense failed, shown next to that prescription's row ({prescriptionId: message})
  const [rowErrors, setRowErrors] = useState({})

  async function loadPrescriptions(statusFilter = status) {
    const id = idNumber.trim()
    if (!id) {
      setError('יש להזין מספר תעודת זהות')
      return
    }
    setLoading(true)
    setError('')
    setMessage('')
    setResult(null)
    setRowErrors({})
    try {
      const params = new URLSearchParams({ id_number: id, status: statusFilter })
      const res = await fetch(`${apiUrl}/pharmacy/prescriptions?${params}`)
      const body = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(body.detail || `שגיאת שרת ${res.status}`)
      setResult(body)
    } catch (err) {
      setError(err.message || 'לא ניתן להתחבר לשרת')
    } finally {
      setLoading(false)
    }
  }

  // Story #21: dispense one Active prescription, then show it as Dispensed with the new stock
  async function dispense(prescription) {
    if (!pharmacist) {
      setError('יש לבחור רוקח לפני ניפוק')
      return
    }
    setDispensingId(prescription.id)
    setError('')
    setMessage('')
    setRowErrors((prev) => ({ ...prev, [prescription.id]: undefined }))
    try {
      const res = await fetch(`${apiUrl}/pharmacy/prescriptions/${prescription.id}/dispense`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pharmacist_name: pharmacist }),
      })
      const body = await res.json().catch(() => ({}))
      if (!res.ok) {
        setRowErrors((prev) => ({ ...prev, [prescription.id]: body.detail || `שגיאת שרת ${res.status}` }))
        return
      }
      markDispensed(prescription, body.stock_quantity)
      setStockVersion((v) => v + 1) // reload the low-stock banner
      setMessage(`${prescription.medication_name} נופק. נשארו במלאי: ${body.stock_quantity}`)
    } catch (err) {
      setError(err.message || 'לא ניתן להתחבר לשרת')
    } finally {
      setDispensingId(null)
    }
  }

  // Update the table without reloading: this prescription becomes Dispensed, and every row
  // of the same medication shows the new stock
  function markDispensed(dispensed, newStock) {
    setResult((prev) => ({
      ...prev,
      prescriptions: prev.prescriptions.map((p) => {
        if (p.medication_id !== dispensed.medication_id) return p
        const updated = { ...p, stock_quantity: newStock, in_stock: newStock >= p.quantity }
        return p.id === dispensed.id
          ? { ...updated, status: 'Dispensed', dispensed_by: pharmacist }
          : updated
      }),
    }))
  }

  function handleSubmit(e) {
    e.preventDefault()
    loadPrescriptions()
  }

  function changeStatus(value) {
    setStatus(value)
    if (result) loadPrescriptions(value)
  }

  const emptyMessage = {
    Active: 'אין למטופל מרשמים פעילים בתוקף.',
    Dispensed: 'אין למטופל מרשמים שנופקו.',
    All: 'אין למטופל מרשמים.',
  }[status]

  return (
    <div dir="rtl" style={{ color: '#1f2937' }}>
      <h2 style={{ color: '#1f2937' }}>בית מרקחת: מרשמים של מטופל</h2>
      <LowStockAlert refreshKey={stockVersion} />

      <label style={{ display: 'block', marginBottom: '1rem' }}>
        תפקיד:{' '}
        <select value={role} onChange={(e) => setRole(e.target.value)} style={inputStyle}>
          <option value="">בחר תפקיד</option>
          <option value="Pharmacist">רוקח</option>
          <option value="Other">אחר</option>
        </select>
      </label>

      {role !== 'Pharmacist' ? (
        <p style={{ color: '#a00' }}>
          {role ? 'אין הרשאה: המסך הזה פתוח לרוקחים בלבד.' : 'בחר תפקיד כדי להמשיך.'}
        </p>
      ) : (
        <>
          <label style={{ display: 'block', marginBottom: '1rem' }}>
            רוקח מנפק:{' '}
            <select value={pharmacist} onChange={(e) => setPharmacist(e.target.value)} style={inputStyle}>
              <option value="">בחר רוקח</option>
              {PHARMACISTS.map((name) => (
                <option key={name} value={name}>{name}</option>
              ))}
            </select>
          </label>

          <form onSubmit={handleSubmit} style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '1rem' }}>
            <input
              type="text"
              inputMode="numeric"
              placeholder="תעודת זהות של המטופל"
              value={idNumber}
              onChange={(e) => setIdNumber(e.target.value)}
              style={inputStyle}
            />
            <select value={status} onChange={(e) => changeStatus(e.target.value)} style={inputStyle}>
              {STATUS_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </select>
            <button type="submit" disabled={loading}>
              {loading ? 'מחפש...' : 'חפש'}
            </button>
          </form>

          {error && <p style={{ color: 'red' }}>{error}</p>}
          {message && <p style={{ color: '#065f46', fontWeight: 600 }}>{message}</p>}

          {result && (
            <>
              <p>
                מטופל: <strong>{result.patient.full_name}</strong> ({result.patient.id_number})
              </p>
              {result.prescriptions.length === 0 ? (
                <p>{emptyMessage}</p>
              ) : (
                <table style={{ borderCollapse: 'collapse' }}>
                  <thead>
                    <tr>
                      <th style={cell}>תרופה</th>
                      <th style={cell}>מינון</th>
                      <th style={cell}>כמות</th>
                      <th style={cell}>רופא</th>
                      <th style={cell}>תאריך הנפקה</th>
                      <th style={cell}>בתוקף עד</th>
                      <th style={cell}>סטטוס</th>
                      <th style={cell}>במלאי</th>
                      <th style={cell}>פעולה</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.prescriptions.map((p) => (
                      <tr key={p.id}>
                        <td style={cell}>{p.medication_name}</td>
                        <td style={cell}>{p.dosage}</td>
                        <td style={cell}>{p.quantity}</td>
                        <td style={cell}>{p.doctor_name}</td>
                        <td style={cell}>{formatDate(p.issue_date)}</td>
                        <td style={cell}>{formatDate(p.expiration_date)}</td>
                        <td style={cell}>{STATUS_LABELS[p.status] || p.status}</td>
                        <td style={{ ...cell, color: p.in_stock ? '#065f46' : '#a00', fontWeight: 600 }}>
                          {p.in_stock ? 'כן' : `לא (יש ${p.stock_quantity})`}
                        </td>
                        <td style={cell}>
                          {p.status === 'Active' ? (
                            <button onClick={() => dispense(p)} disabled={dispensingId !== null}>
                              {dispensingId === p.id ? 'מנפק...' : 'נפק'}
                            </button>
                          ) : (
                            `נופק${p.dispensed_by ? ` ע"י ${p.dispensed_by}` : ''}`
                          )}
                          {rowErrors[p.id] && (
                            <div role="alert" style={{ color: '#b91c1c', fontWeight: 600, marginTop: '0.25rem' }}>
                              {rowErrors[p.id]}
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </>
          )}
        </>
      )}
    </div>
  )
}

function formatDate(value) {
  if (!value) return '-'
  const [y, m, d] = String(value).slice(0, 10).split('-')
  return `${d}/${m}/${y}`
}

const cell = { border: '1px solid #ccc', padding: '0.4rem 0.8rem' }
const inputStyle = { padding: '0.5rem', borderRadius: '6px', border: '1px solid #d1d5db' }

export default Pharmacy
