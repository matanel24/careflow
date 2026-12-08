import { after, before, describe, it } from 'node:test'
import assert from 'node:assert/strict'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'
import {
  formatDate,
  hasRecordedHistory,
  partitionAllergies,
} from '../src/utils/medicalHistory.js'

let viteServer
let MedicalHistoryRecord

before(async () => {
  viteServer = await createServer({
    root: new URL('..', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'),
    server: { middlewareMode: true, hmr: false },
    appType: 'custom',
    optimizeDeps: { noDiscovery: true },
  })
  const mod = await viteServer.ssrLoadModule('/src/components/MedicalHistory.jsx')
  MedicalHistoryRecord = mod.MedicalHistoryRecord
})

after(async () => {
  if (viteServer) {
    await viteServer.close()
  }
})

describe('medicalHistory helpers', () => {
  it('partitions critical and mild allergies', () => {
    const { criticalAllergies, mildAllergies } = partitionAllergies([
      { id: 1, allergen: 'אבקנים', severity: 'mild' },
      { id: 2, allergen: 'פניצילין', severity: 'critical' },
    ])
    assert.deepEqual(criticalAllergies.map((a) => a.allergen), ['פניצילין'])
    assert.deepEqual(mildAllergies.map((a) => a.allergen), ['אבקנים'])
  })

  it('detects whether a patient has any recorded medical history', () => {
    assert.equal(
      hasRecordedHistory({ allergies: [], conditions: [], diagnoses: [] }),
      false,
    )
    assert.equal(
      hasRecordedHistory({ allergies: [{ id: 1 }], conditions: [], diagnoses: [] }),
      true,
    )
  })

  it('formats ISO dates as DD/MM/YYYY', () => {
    assert.equal(formatDate('2025-11-05'), '05/11/2025')
    assert.equal(formatDate(null), '-')
  })
})

describe('MedicalHistoryRecord view', () => {
  const samplePatient = {
    id: 1,
    full_name: 'יעקב לוי',
    id_number: '012345678',
    phone: '050-1234567',
    birth_date: '1980-05-15',
  }

  it('highlights critical allergies at the top of the patient header and renders all three sections', () => {
    const html = renderToStaticMarkup(
      createElement(MedicalHistoryRecord, {
        history: {
          patient: samplePatient,
          allergies: [
            { id: 2, allergen: 'פניצילין', severity: 'critical' },
            { id: 1, allergen: 'אבקנים', severity: 'mild' },
          ],
          conditions: [
            { id: 1, condition_name: 'יתר לחץ דם', since: '2021-04-12' },
          ],
          diagnoses: [
            {
              id: 1,
              diagnosis: 'דלקת גרון חיידקית',
              diagnosed_at: '2025-11-05',
              doctor_name: 'ד"ר רפאל',
            },
          ],
        },
      }),
    )

    assert.match(html, /data-testid="critical-allergy-banner"/)
    assert.match(html, /פניצילין/)
    // Banner appears before the patient name in the header
    assert.ok(
      html.indexOf('data-testid="critical-allergy-banner"') <
        html.indexOf('יעקב לוי'),
    )
    assert.match(html, /aria-label="אלרגיות"/)
    assert.match(html, /aria-label="מחלות רקע כרוניות"/)
    assert.match(html, /aria-label="אבחנות עבר"/)
    assert.match(html, /יתר לחץ דם/)
    assert.match(html, /דלקת גרון חיידקית/)
    assert.doesNotMatch(html, /data-testid="empty-medical-history"/)
  })

  it('does not render critical banner when patient has only mild allergies', () => {
    const html = renderToStaticMarkup(
      createElement(MedicalHistoryRecord, {
        history: {
          patient: samplePatient,
          allergies: [{ id: 1, allergen: 'לקטוז', severity: 'mild' }],
          conditions: [],
          diagnoses: [],
        },
      }),
    )

    assert.doesNotMatch(html, /data-testid="critical-allergy-banner"/)
    assert.match(html, /data-testid="mild-allergy-summary"/)
    assert.match(html, /לקטוז/)
  })

  it('renders clear empty state when patient has no prior medical records', () => {
    const html = renderToStaticMarkup(
      createElement(MedicalHistoryRecord, {
        history: {
          patient: {
            id: 3,
            full_name: 'מיכל ישראלי',
            id_number: '112233445',
            phone: '052-1112233',
            birth_date: '2000-01-01',
          },
          allergies: [],
          conditions: [],
          diagnoses: [],
        },
      }),
    )

    assert.match(html, /data-testid="empty-medical-history"/)
    assert.match(html, /אין היסטוריה רפואית מתועדת למטופל זה/)
    assert.doesNotMatch(html, /data-testid="critical-allergy-banner"/)
  })
})
