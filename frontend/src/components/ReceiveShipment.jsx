import { useState } from 'react'

const apiUrl = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const EMPTY_FORM = { medicationId: '', quantity: '', batchNumber: '', expiryDate: '' }

// Story #23 "Receive a shipment": the pharmacist adds a received quantity to an existing medication,
// with a batch number and an expiry date. Errors are shown next to the field they belong to.
// After saving, onReceived() tells the stock screen to reload the list and the low-stock banner.
function ReceiveShipment({ medications, onReceived }) {
  const [form, setForm] = useState(EMPTY_FORM)
  const [errors, setErrors] = useState({})
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState('')

  function update(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }))
    setErrors((prev) => ({ ...prev, [field]: undefined }))
    setMessage('')
  }

  // Same rules as the server, so the pharmacist sees the problem before sending
  function validate() {
    const found = {}
    if (!form.medicationId) found.medicationId = 'יש לבחור תרופה'
    if (!/^\d+$/.test(form.quantity) || Number(form.quantity) <= 0) {
      found.quantity = 'הכמות חייבת להיות מספר שלם וחיובי'
    }
    if (!form.batchNumber.trim()) found.batchNumber = 'יש להזין מספר אצווה'
    if (!form.expiryDate) found.expiryDate = 'יש לבחור תאריך תפוגה'
    return found
  }

  async function handleSubmit(e) {
    e.preventDefault()
    const found = validate()
    setErrors(found)
    if (Object.keys(found).length > 0) return

    setSaving(true)
    try {
      const res = await fetch(`${apiUrl}/medications/${form.medicationId}/receive`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          quantity: Number(form.quantity),
          batch_number: form.batchNumber.trim(),
          expiry_date: form.expiryDate,
        }),
      })
      const body = await res.json().catch(() => ({}))
      if (!res.ok) {
        setErrors(serverErrors(body.detail, res.status))
        return
      }
      setMessage(`נקלט משלוח של ${body.name}. כמות חדשה במלאי: ${body.stock_quantity}`)
      setForm(EMPTY_FORM)
      onReceived()
    } catch {
      setErrors({ form: 'לא ניתן להתחבר לשרת' })
    } finally {
      setSaving(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} noValidate style={boxStyle}>
      <h3 style={{ marginTop: 0 }}>קבלת משלוח</h3>
      <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap', alignItems: 'flex-start' }}>
        <Field label="תרופה" error={errors.medicationId}>
          <select value={form.medicationId} onChange={(e) => update('medicationId', e.target.value)} style={inputStyle}>
            <option value="">בחר תרופה</option>
            {medications.map((m) => (
              <option key={m.id} value={m.id}>{m.name} {m.dosage}</option>
            ))}
          </select>
        </Field>
        <Field label="כמות שהתקבלה" error={errors.quantity}>
          <input type="number" min="1" step="1" value={form.quantity}
            onChange={(e) => update('quantity', e.target.value)} style={{ ...inputStyle, width: '7rem' }} />
        </Field>
        <Field label="מספר אצווה" error={errors.batchNumber}>
          <input type="text" value={form.batchNumber}
            onChange={(e) => update('batchNumber', e.target.value)} style={inputStyle} />
        </Field>
        <Field label="תאריך תפוגה" error={errors.expiryDate}>
          <input type="date" value={form.expiryDate}
            onChange={(e) => update('expiryDate', e.target.value)} style={inputStyle} />
        </Field>
        <button type="submit" disabled={saving} style={{ marginTop: '1.4rem' }}>
          {saving ? 'שומר...' : 'קלוט משלוח'}
        </button>
      </div>
      {errors.form && <p style={errorStyle}>{errors.form}</p>}
      {message && <p style={{ color: '#065f46', fontWeight: 600, marginBottom: 0 }}>{message}</p>}
    </form>
  )
}

function Field({ label, error, children }) {
  return (
    <label style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem' }}>
      {label}
      {children}
      {error && <span style={errorStyle}>{error}</span>}
    </label>
  )
}

// Server field names -> form field names
const SERVER_FIELDS = { quantity: 'quantity', batch_number: 'batchNumber', expiry_date: 'expiryDate' }

// 422: FastAPI sends a list [{loc: ['body', 'quantity'], msg: 'Value error, ...'}] -> one message per field.
// 404 / 500: one message (string) for the whole form, except 404 which belongs to the medication.
function serverErrors(detail, status) {
  if (Array.isArray(detail)) {
    const found = {}
    for (const item of detail) {
      const field = SERVER_FIELDS[item.loc?.[item.loc.length - 1]] || 'form'
      found[field] = String(item.msg).replace(/^Value error, /, '')
    }
    return found
  }
  const text = detail || `שגיאת שרת ${status}`
  return status === 404 ? { medicationId: text } : { form: text }
}

const boxStyle = {
  border: '1px solid #d1d5db',
  borderRadius: '8px',
  padding: '1rem',
  marginBottom: '1rem',
  backgroundColor: '#f9fafb',
}
const inputStyle = { padding: '0.5rem', borderRadius: '6px', border: '1px solid #d1d5db' }
const errorStyle = { color: '#b91c1c', fontSize: '0.85rem' }

export default ReceiveShipment
