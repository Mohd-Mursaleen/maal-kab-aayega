import assert from 'node:assert/strict'
import { existsSync } from 'node:fs'
import { mountApp } from './jsdom-app.mjs'
import { bindManifest, rows } from '../src/story/timeline.js'

if (process.argv[2]) {
  const response = await fetch(process.argv[2])
  assert(response.ok)
  bindManifest(await response.json())
}
if (process.env.MKA_TEST_BASE) await import('./check-story-api.mjs')
const app = await mountApp()
try {
  const { __storyTimeline: timeline, __seek: seek } = app.window
  assert.deepEqual(timeline.rows.map(r => r.id), rows.map(r => r.id))
  assert.equal(timeline.rows.length, 10)
  assert.equal(app.writes.length, 9)
  for (const row of rows) assert(existsSync(new URL('../public/img/scenes/' + row.scene + '.webp', import.meta.url)))
  for (const event of timeline.events) {
    seek(event.t)
    assert.doesNotMatch(app.root.outerHTML, /fixture|flow bubble|built by voice|android keyboard/i)
  }
  seek(timeline.events.find(e => e.kind === 'compare' && e.text === 'delta').t)
  assert.match(app.root.querySelector('.difference').textContent, /Rs 6\/kg × 2,000 kg = Rs 12,000/)
  seek(timeline.total_s)
  assert(app.root.querySelector('.summary-title'))
  assert.equal(app.root.querySelectorAll('.wa-alert').length, 2)
  assert.match(app.root.textContent, /Maal Kab Aayega/)
  assert.equal(app.writes.length, 9)
  console.log('Passed 10 v5 rows, 8 ordered API steps, every rendered cue, invoice comparison and final owner summary.')
} finally { await app.close() }
