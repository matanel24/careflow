export function formatDate(value) {
  if (!value) return '-'
  const [y, m, d] = String(value).slice(0, 10).split('-')
  if (!y || !m || !d) return String(value)
  return `${d}/${m}/${y}`
}

export function partitionAllergies(allergies = []) {
  const criticalAllergies = []
  const mildAllergies = []
  for (const item of allergies) {
    if (item?.severity === 'critical') {
      criticalAllergies.push(item)
    } else {
      mildAllergies.push(item)
    }
  }
  return { criticalAllergies, mildAllergies }
}

export function hasRecordedHistory(history) {
  if (!history) return false
  return Boolean(
    history.allergies?.length ||
      history.conditions?.length ||
      history.diagnoses?.length ||
      history.visit_summaries?.length,
  )
}
