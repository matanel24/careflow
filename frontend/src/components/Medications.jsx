import { useEffect, useState } from 'react'
import LowStockAlert from './LowStockAlert'
import ReceiveShipment from './ReceiveShipment'

const apiUrl = import.meta.env.VITE_API_URL || 'http://localhost:8000'

function Medications() {
  const [medications, setMedications] = useState([])
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [stockVersion, setStockVersion] = useState(0)

  async function loadMedications(text = search) {
    setLoading(true)
    setError('')
    try {
      const params = text.trim() ? `?search=${encodeURIComponent(text.trim())}` : ''
      const res = await fetch(`${apiUrl}/medications${params}`)
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(body.detail || `שגיאת שרת ${res.status}`)
      }
      setMedications(await res.json())
    } catch (err) {
      setError(err.message || 'לא ניתן להתחבר לשרת')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadMedications('')
  }, [])

  function handleSearch(e) {
    e.preventDefault()
    loadMedications(search)
  }

  // Story #23: after a shipment is saved, reload the list and the low-stock banner right away
  function handleReceived() {
    loadMedications(search)
    setStockVersion((v) => v + 1)
  }

  function clearSearch() {
    setSearch('')
    loadMedications('')
  }

  return (
    <div dir="rtl" style={{ color: '#1f2937' }}>
      <h2 style={{ color: '#1f2937' }}>מלאי תרופות</h2>
      <LowStockAlert refreshKey={stockVersion} />
      <ReceiveShipment medications={medications} onReceived={handleReceived} />

      <form onSubmit={handleSearch} style={{ display: 'flex', gap: '0.5rem', marginBottom: '1rem' }}>
        <input
          type="text"
          placeholder="חיפוש לפי שם תרופה"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          style={{ padding: '0.5rem', borderRadius: '6px', border: '1px solid #d1d5db', minWidth: '220px' }}
        />
        <button type="submit" disabled={loading}>
          {loading ? 'טוען...' : 'חפש'}
        </button>
        {search && (
          <button type="button" onClick={clearSearch} disabled={loading}>
            נקה
          </button>
        )}
      </form>

      {error && <p style={{ color: 'red' }}>שגיאה: {error}</p>}

      {!loading && !error && medications.length === 0 && (
        <p>{search.trim() ? `לא נמצאו תרופות בשם "${search.trim()}".` : 'אין תרופות במלאי.'}</p>
      )}

      {medications.length > 0 && (
        <table style={{ borderCollapse: 'collapse' }}>
          <thead>
            <tr>
              <th style={cell}>שם</th>
              <th style={cell}>מינון</th>
              <th style={cell}>כמות במלאי</th>
              <th style={cell}>מלאי מינימלי</th>
              <th style={cell}>מספר אצווה</th>
              <th style={cell}>תאריך תפוגה</th>
            </tr>
          </thead>
          <tbody>
            {medications.map((med) => {
              const isLow = med.stock_quantity < med.min_stock
              return (
                <tr key={med.id} style={rowStyle(med, isLow)} title={rowTitle(med, isLow)}>
                  <td style={cell}>{med.name}</td>
                  <td style={cell}>{med.dosage}</td>
                  <td style={cell}>{med.stock_quantity}</td>
                  <td style={cell}>{med.min_stock}</td>
                  <td style={cell}>{med.batch_number || '-'}</td>
                  <td style={cell}>
                    {formatDate(med.expiry_date)}
                    {med.is_expired && <strong style={expiredBadge}>פג תוקף</strong>}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      )}
    </div>
  )
}

// Story #25: an expired medication is the most urgent, so its red style wins over low stock
function rowStyle(med, isLow) {
  if (med.is_expired) return { backgroundColor: '#fee2e2', color: '#b91c1c', fontWeight: 600 }
  if (isLow) return { backgroundColor: '#fdd', color: '#a00' }
  return undefined
}

function rowTitle(med, isLow) {
  if (med.is_expired) return 'פג תוקף: אסור לנפק'
  if (isLow) return 'מתחת למלאי המינימלי'
  return undefined
}

function formatDate(value) {
  if (!value) return '-'
  const [y, m, d] = value.split('-')
  return `${d}/${m}/${y}`
}

const cell = { border: '1px solid #ccc', padding: '0.4rem 0.8rem' }
const expiredBadge = { display: 'inline-block', whiteSpace: 'nowrap', marginRight: '0.5rem', backgroundColor: '#b91c1c', color: 'white', borderRadius: '4px', padding: '0 0.4rem' }

export default Medications
