import { useEffect, useRef, useState } from 'react'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'
const CLINIC_PHONE = '*5555'

const STATUS_LABELS = {
  ok: { text: 'נענה', color: '#15803d' },
  unsure: { text: 'הועבר לנציג', color: '#b45309' },
  timeout: { text: 'זמן תגובה חרג', color: '#b91c1c' },
  error: { text: 'שגיאה', color: '#b91c1c' },
}

// "Ask the assistant" chat (story #106). Every question is answered by the AI from the
// approved clinic information only, and every request is saved to the AI log (story #157).
function AiAssistant() {
  const [question, setQuestion] = useState('')
  const [userName, setUserName] = useState('')
  const [messages, setMessages] = useState([
    { from: 'bot', text: 'שלום! אני העוזר של מרפאות CareFlow. אפשר לשאול אותי על שעות פתיחה, סניפים, שירותים, קביעת תורים והכנה לבדיקות.' },
  ])
  const [sending, setSending] = useState(false)
  const [fallback, setFallback] = useState(null) // clear message when the AI is unavailable
  const [log, setLog] = useState([])
  const [showLog, setShowLog] = useState(false)
  const endRef = useRef(null)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }, [messages, sending])

  async function loadLog() {
    try {
      const res = await fetch(`${API_URL}/ai-requests?limit=10`)
      const data = await res.json()
      if (res.ok) setLog(data)
    } catch {
      // the log is only extra information; the chat keeps working without it
    }
  }

  function toggleLog() {
    if (!showLog) loadLog()
    setShowLog(!showLog)
  }

  function addMessage(message) {
    setMessages((prev) => [...prev, message])
  }

  async function handleSubmit(e) {
    e.preventDefault()
    const text = question.trim()
    if (!text || sending) return
    addMessage({ from: 'user', text })
    setSending(true)
    setFallback(null)
    // Safety net in the browser too: the server gives up after 10 s, we give up after 15 s.
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), 15000)
    try {
      const res = await fetch(`${API_URL}/ai-requests`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: text, user_name: userName.trim() || null }),
        signal: controller.signal,
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || `שגיאה ${res.status}`)
      addMessage({ from: 'bot', text: data.answer, status: data.status, ms: data.response_ms })
      if (data.status === 'timeout' || data.status === 'error') {
        // story #162: keep the question in the box so nothing is lost, and show a clear message
        setFallback(data.answer)
      } else {
        setQuestion('')
      }
    } catch (err) {
      const reason = err.name === 'AbortError' ? 'השרת לא ענה בזמן' : err.message
      const text = `לא הצלחנו לקבל תשובה (${reason}). השאלה שלך נשארה בתיבה, אפשר לנסות שוב או להתקשר למוקד ${CLINIC_PHONE}.`
      addMessage({ from: 'bot', status: 'error', text })
      setFallback(text)
    } finally {
      clearTimeout(timer)
      setSending(false)
      if (showLog) loadLog()
    }
  }

  function transferToHuman() {
    addMessage({
      from: 'bot',
      status: 'human',
      text: `נציג אנושי ישמח לעזור: התקשרו למוקד ${CLINIC_PHONE} (א׳-ה׳ 08:00-20:00, ו׳ 08:00-13:00).`,
    })
  }

  const bubble = (m) => ({
    alignSelf: m.from === 'user' ? 'flex-start' : 'flex-end',
    maxWidth: '80%',
    padding: '0.6rem 0.9rem',
    borderRadius: '12px',
    whiteSpace: 'pre-wrap',
    backgroundColor:
      m.from === 'user' ? '#2563eb' : m.status === 'error' || m.status === 'timeout' ? '#fee2e2' : '#ffffff',
    color: m.from === 'user' ? '#ffffff' : '#111827',
    border: m.from === 'user' ? 'none' : '1px solid #e5e7eb',
  })

  return (
    <div>
      <h2 style={{ marginTop: 0 }}>שאל את העוזר</h2>
      <p style={{ color: '#555', marginTop: 0 }}>
        העוזר עונה רק לפי המידע המאושר של המרפאה. אין לשתף פרטים מזהים; ת״ז וטלפון מוסתרים אוטומטית.
      </p>

      <div
        style={{
          display: 'flex',
          flexDirection: 'column',
          gap: '0.5rem',
          height: '340px',
          overflowY: 'auto',
          padding: '1rem',
          backgroundColor: '#f3f4f6',
          borderRadius: '10px',
          marginBottom: '0.75rem',
        }}
      >
        {messages.map((m, i) => (
          <div key={i} style={bubble(m)}>
            {m.text}
            {m.status === 'unsure' && (
              <div style={{ marginTop: '0.5rem' }}>
                <button
                  type="button"
                  onClick={transferToHuman}
                  style={{
                    padding: '0.35rem 0.8rem',
                    borderRadius: '8px',
                    border: '1px solid #b45309',
                    backgroundColor: '#fffbeb',
                    color: '#92400e',
                    cursor: 'pointer',
                  }}
                >
                  העבר לנציג
                </button>
              </div>
            )}
            {typeof m.ms === 'number' && (
              <div style={{ fontSize: '0.75rem', color: '#6b7280', marginTop: '0.25rem' }}>
                {(m.ms / 1000).toFixed(1)} שניות
              </div>
            )}
          </div>
        ))}
        {sending && (
          <div style={{ ...bubble({ from: 'bot' }), color: '#6b7280' }}>העוזר חושב...</div>
        )}
        <div ref={endRef} />
      </div>

      {fallback && (
        <div
          role="alert"
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: '0.75rem',
            padding: '0.75rem 1rem',
            marginBottom: '0.75rem',
            borderRadius: '8px',
            backgroundColor: '#fef3c7',
            border: '1px solid #f59e0b',
            color: '#92400e',
          }}
        >
          <span>⚠️ {fallback}</span>
          <button
            type="button"
            onClick={() => setFallback(null)}
            style={{ background: 'none', border: 'none', color: '#92400e', cursor: 'pointer', fontSize: '1.1rem' }}
            aria-label="סגור"
          >
            ✕
          </button>
        </div>
      )}

      <form onSubmit={handleSubmit} style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
        <input
          type="text"
          value={userName}
          onChange={(e) => setUserName(e.target.value)}
          placeholder="שם (לא חובה)"
          maxLength={100}
          style={{ width: '140px', padding: '0.6rem', borderRadius: '8px', border: '1px solid #d1d5db' }}
        />
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="לדוגמה: מה שעות הפתיחה של המרפאה?"
          maxLength={1000}
          readOnly={sending}
          style={{ flex: 1, minWidth: '200px', padding: '0.6rem', borderRadius: '8px', border: '1px solid #d1d5db' }}
        />
        <button
          type="submit"
          disabled={sending || !question.trim()}
          style={{
            padding: '0.6rem 1.2rem',
            borderRadius: '8px',
            border: 'none',
            backgroundColor: '#2563eb',
            color: '#fff',
            cursor: sending ? 'wait' : 'pointer',
            opacity: sending || !question.trim() ? 0.6 : 1,
          }}
        >
          {sending ? 'שולח...' : fallback ? 'נסה שוב' : 'שלח'}
        </button>
      </form>

      <button
        type="button"
        onClick={toggleLog}
        style={{ marginTop: '1.25rem', background: 'none', border: 'none', color: '#2563eb', cursor: 'pointer', padding: 0 }}
      >
        {showLog ? 'הסתר יומן בקשות AI' : 'הצג יומן בקשות AI (10 אחרונות)'}
      </button>

      {showLog && (
        <table style={{ width: '100%', marginTop: '0.75rem', borderCollapse: 'collapse', fontSize: '0.85rem' }}>
          <thead>
            <tr style={{ textAlign: 'right', borderBottom: '1px solid #d1d5db' }}>
              <th style={{ padding: '0.4rem' }}>זמן</th>
              <th style={{ padding: '0.4rem' }}>משתמש</th>
              <th style={{ padding: '0.4rem' }}>שאלה</th>
              <th style={{ padding: '0.4rem' }}>סטטוס</th>
              <th style={{ padding: '0.4rem' }}>זמן תגובה</th>
            </tr>
          </thead>
          <tbody>
            {log.length === 0 ? (
              <tr>
                <td colSpan={5} style={{ padding: '0.4rem', color: '#6b7280' }}>אין עדיין רשומות ביומן.</td>
              </tr>
            ) : (
              log.map((row) => (
                <tr key={row.id} style={{ borderBottom: '1px solid #e5e7eb' }}>
                  <td style={{ padding: '0.4rem' }}>
                    {row.created_at ? new Date(row.created_at).toLocaleString('he-IL') : '-'}
                  </td>
                  <td style={{ padding: '0.4rem' }}>{row.user_name || '-'}</td>
                  <td style={{ padding: '0.4rem' }}>{row.question}</td>
                  <td style={{ padding: '0.4rem', color: STATUS_LABELS[row.status]?.color }}>
                    {STATUS_LABELS[row.status]?.text || row.status || '-'}
                  </td>
                  <td style={{ padding: '0.4rem' }}>{row.response_ms != null ? `${row.response_ms} ms` : '-'}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      )}
    </div>
  )
}

export default AiAssistant
