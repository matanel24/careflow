import { useState } from 'react'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

// Patient symptom checker.
// Story #133: emergency (red-flag) symptoms show a red 101 warning above everything else.
// Story #9: other symptoms get a recommended specialty from the AI, with a "book" button
// and a disclaimer that this is not a medical diagnosis.
function SymptomChecker({ onBook }) {
  const [symptoms, setSymptoms] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [checking, setChecking] = useState(false)

  async function handleSubmit(e) {
    e.preventDefault()
    if (!symptoms.trim() || checking) return
    setChecking(true)
    setError(null)
    setResult(null)
    try {
      const res = await fetch(`${API_URL}/ai/symptom-check`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ symptoms }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'יש לתאר את התסמינים')
      setResult(data)
    } catch (err) {
      setError(err.message || 'השרת אינו זמין כרגע')
    } finally {
      setChecking(false) // the text stays in the box, so the patient can try again
    }
  }

  return (
    <div style={{ maxWidth: '640px' }}>
      <h2 style={{ marginTop: 0 }}>בדיקת סימפטומים</h2>
      <p style={{ color: '#555', marginTop: 0 }}>
        תארו במילים שלכם מה אתם מרגישים, ונציע לאיזה רופא כדאי לפנות.
      </p>

      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
        <textarea
          value={symptoms}
          onChange={(e) => setSymptoms(e.target.value)}
          rows={4}
          maxLength={1000}
          placeholder="לדוגמה: כאב בברך כשאני עולה במדרגות כבר שבועיים"
          style={{ padding: '0.65rem', borderRadius: '8px', border: '1px solid #d1d5db', fontSize: '1rem', fontFamily: 'inherit' }}
        />
        <button
          type="submit"
          disabled={checking || !symptoms.trim()}
          style={{ padding: '0.65rem', borderRadius: '8px', border: 'none', backgroundColor: '#2563eb', color: 'white', fontSize: '1rem', cursor: 'pointer' }}
        >
          {checking ? 'בודק...' : 'בדוק'}
        </button>
      </form>

      {error && (
        <div style={{ marginTop: '1rem', padding: '0.75rem', borderRadius: '8px', backgroundColor: '#fef2f2', color: '#b91c1c' }}>
          {error}
        </div>
      )}

      {result?.red_flag && (
        <div
          role="alert"
          style={{ marginTop: '1rem', padding: '1rem', borderRadius: '10px', backgroundColor: '#b91c1c', color: 'white' }}
        >
          <div style={{ fontSize: '1.4rem', fontWeight: 'bold' }}>⚠️ ייתכן מצב חירום</div>
          <div style={{ marginTop: '0.5rem', fontSize: '1.05rem' }}>{result.warning}</div>
          <div style={{ marginTop: '0.5rem' }}>זוהה: {result.matched.join(', ')}</div>
          <a
            href={`tel:${result.emergency_number}`}
            style={{ display: 'inline-block', marginTop: '0.75rem', padding: '0.5rem 1rem', borderRadius: '8px', backgroundColor: 'white', color: '#b91c1c', fontWeight: 'bold', textDecoration: 'none' }}
          >
            חייגו {result.emergency_number}
          </a>
        </div>
      )}

      {result && !result.red_flag && (
        <div style={{ marginTop: '1rem', padding: '1rem', borderRadius: '10px', border: '1px solid #d1d5db', backgroundColor: 'white' }}>
          {result.specialty && (
            <div style={{ fontSize: '1.2rem', fontWeight: 'bold' }}>מומלץ לפנות ל: {result.specialty}</div>
          )}
          {result.reason && <div style={{ marginTop: '0.35rem' }}>{result.reason}</div>}
          {(result.status === 'timeout' || result.status === 'error') && (
            <div style={{ marginTop: '0.35rem', fontSize: '0.85rem', color: '#b45309' }}>
              הבדיקה החכמה לא זמינה כרגע. אפשר לנסות שוב בעוד רגע.
            </div>
          )}
          {onBook && (
            <button
              type="button"
              onClick={() => onBook(result.specialty)}
              style={{ marginTop: '0.75rem', padding: '0.5rem 1rem', borderRadius: '8px', border: 'none', backgroundColor: '#15803d', color: 'white', cursor: 'pointer' }}
            >
              קבע תור ב{result.specialty}
            </button>
          )}
        </div>
      )}

      {result && (
        <p style={{ marginTop: '0.75rem', fontSize: '0.85rem', color: '#6b7280' }}>{result.disclaimer}</p>
      )}
    </div>
  )
}

export default SymptomChecker
