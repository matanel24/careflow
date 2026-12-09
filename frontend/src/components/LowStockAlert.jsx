import { useEffect, useState } from 'react'

const apiUrl = import.meta.env.VITE_API_URL || 'http://localhost:8000'

// Story #24 "Low stock alert": a banner for every medication below its minimum stock.
// Shown on the pharmacy and stock screens. Change refreshKey to reload (for example after a dispense).
// "Send to manager" = this on-screen alert; no e-mail in Sprint 2.
function LowStockAlert({ refreshKey = 0 }) {
  const [lowStock, setLowStock] = useState([])

  useEffect(() => {
    fetch(`${apiUrl}/medications/low-stock`)
      .then((res) => (res.ok ? res.json() : []))
      .then(setLowStock)
      .catch(() => setLowStock([]))
  }, [refreshKey])

  if (lowStock.length === 0) return null

  return (
    <div
      role="alert"
      style={{
        backgroundColor: '#fef3c7',
        border: '1px solid #f59e0b',
        color: '#92400e',
        borderRadius: '8px',
        padding: '0.75rem 1rem',
        marginBottom: '1rem',
      }}
    >
      {lowStock.map((m) => (
        <div key={m.id}>
          ⚠️ מלאי נמוך: <strong>{m.name}</strong> (נשארו {m.stock_quantity}, מינימום {m.min_stock})
        </div>
      ))}
    </div>
  )
}

export default LowStockAlert
