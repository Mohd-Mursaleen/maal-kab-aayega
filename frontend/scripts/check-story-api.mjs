import assert from 'node:assert/strict'
import { bindManifest } from '../src/story/timeline.js'
import { api } from '../src/story/api.js'

// This diagnostic resets its target. Port 3000 requires an explicit MKA_TEST_BASE.
const base = new URL(process.env.MKA_TEST_BASE || 'http://127.0.0.1:3012')
assert(['127.0.0.1', 'localhost'].includes(base.hostname) && ['3000', '3011', '3012'].includes(base.port))
const httpFetch = globalThis.fetch
globalThis.fetch = (path, init) => httpFetch(new URL(path, base), init)
try {
  const steps = bindManifest(await api.manifest())
  await api.reset()
  for (const step of steps) {
    const result = await api.step(step)
    assert(result.message)
    if (step.payload.sample_id === 'owner_ask_status') assert.deepEqual(result.routed.map(m => m.chat_id).sort(), ['gupta', 'sharma'])
    if (step.payload.kind === 'invoice') assert(result.owner_messages?.length, 'Missing inline bill check')
  }
  const owner = await api.messages('owner')
  assert.equal(owner.filter(m => m.kind === 'pinned').length, 1)
  assert(owner.some(m => m.kind === 'alert' && m.text.includes('Ek din late.')))
  const pos = await api.pos()
  const nut = pos.find(p => p.po_number === 448).lines.find(l => l.item === 'nut 6x6')
  assert.equal(nut.due_date, '2026-11-28')
  assert.equal(nut.arrival_date, '2026-11-29')
  assert.equal(nut.arrival_reported, 1)
  const coil = pos.find(p => p.po_number === 451).lines[0]
  assert.equal(coil.received_qty, 2000)
  assert.equal(coil.short_qty, 0)
  assert(owner.some(m => m.text.includes('G-118') && (coil.invoice_status === 'under_review' ? m.kind === 'alert' : m.kind === 'text')))
  for (const path of ['/', '/play']) {
    const page = await fetch(path)
    assert(page.ok && (await page.text()).includes('Maal Kab Aayega'))
  }
  console.log('API replay passed for eight v5 steps. Gupta bill status is ' + coil.invoice_status + '.')
} finally { globalThis.fetch = httpFetch }
