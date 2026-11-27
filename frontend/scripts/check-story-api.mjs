import assert from 'node:assert/strict'
import { readFile, writeFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { execFileSync } from 'node:child_process'
import { StoryRunner } from '../src/story/runner.js'
import { chapters } from '../src/story/script.js'

// Run only against an isolated backend/database, never the presenter's port 3000.
// Usage: node scripts/check-story-api.mjs [--write-timing]
// --write-timing records the actual reply URLs, ffprobe durations and local API time.
// The isolated app must use bundled audio (TTS enabled, keys absent, edge disabled).
const base = process.env.MKA_TEST_BASE || 'http://127.0.0.1:3012'
assert.notEqual(new URL(base).port, '3000', 'Use an isolated backend on port 3012')
const originalFetch = globalThis.fetch
const turns = []
const requests = []
let chapterIndex = -1
globalThis.fetch = async (path, options) => {
  if (String(path).endsWith('/voice')) turns.push(options.body.get('sample_id'))
  const start = performance.now()
  const response = await originalFetch(new URL(path, base), options)
  if (String(path).startsWith('/api/')) requests.push({ chapterIndex, path, ms: performance.now() - start })
  return response
}
const runner = new StoryRunner()
const audio = []
const errors = []
const reportError = runner.error.bind(runner)
runner.error = async (error, ctx) => { errors.push(error.message); return reportError(error, ctx) }
runner.play = async (message, ctx) => {
  audio.push({ chapterIndex: ctx.index, url: message.audio_url, text: message.transcript || message.text || '' })
}
await runner.init()
assert.equal(runner.state.status, 'ready')
assert.equal(runner.state.toast, '')
for (let index = 0; index < chapters.length; index++) {
  chapterIndex = index
  runner.patch({ chapterIndex: index, status: 'playing', auto: false, title: false, callouts: [], chips: [] })
  await runner.run(index, { fast: true })
  assert.equal(runner.state.toast, '', `API error in ${chapters[index].id}`)
}
assert.deepEqual(turns, ['01_sharma_update', '02_sharma_yes', '03_sharma_vehicle', '04_store_today', '05_gupta_delay', '05b_gupta_yes', '04d_store_received'])
assert.deepEqual(errors, [])
assert.match(runner.snapshots.get(7).caption.text, /4,800 received.*200 short/)
assert.equal(audio.length, 15, '7 samples + 7 real bot replies + the manager alert must play')
for (const clip of audio) assert(clip.url, `Missing real audio in ${chapters[clip.chapterIndex].id}: ${clip.text}`)
assert.equal(runner.state.data.pos.length, 5)
const sharma = runner.state.data.pos.find((po) => po.po_number === 448)
assert.equal(sharma.lines[0].received_qty, 4800)
assert.equal(sharma.lines[0].short_qty, 200)
assert(sharma.lines.every((line) => line.vehicle_number === 'MH12 AB 4521'))
assert.equal(sharma.lines[1].status, 'delayed')
assert.equal(runner.state.data.pos.find((po) => po.po_number === 451).lines[0].status, 'delayed')
assert(runner.state.phones.manager.messages.some((m) => m.kind === 'alert' && /line 2/i.test(m.text)))
const arrivals = runner.state.phones.store.messages.find((m) => m.kind === 'arrivals')
assert.equal(arrivals.rows.length, 4, '3 purchase orders include 4 separate item lines')
assert.deepEqual(arrivals.rows.map(({ po }) => po.po_number).sort(), [448, 448, 451, 455])
for (const route of ['/', '/play']) {
  const response = await fetch(route)
  assert.equal(response.status, 200)
  assert((await response.text()).includes('<h1>Maal Kab Aayega</h1>'))
}
const audioUrls = [...new Set(Object.values(runner.state.phones).flatMap((p) => p.messages).map((m) => m.audio_url).filter(Boolean))]
for (const url of audioUrls) {
  const response = await fetch(url, { method: 'HEAD' })
  assert.equal(response.status, 200, url)
  assert(response.headers.get('content-type').startsWith('audio/'), url)
}
runner.dispose()
if (process.argv.includes('--write-timing')) {
  for (const clip of audio) {
    assert(clip.url.startsWith('/media/'), 'Audit only local media')
    const file = new URL(`../../backend${clip.url}`, import.meta.url)
    clip.sha256 = createHash('sha256').update(await readFile(file)).digest('hex')
    clip.seconds = Number(execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', file.pathname], { encoding: 'utf8' }).trim())
  }
  await writeFile(new URL('./story-audio-manifest.json', import.meta.url), JSON.stringify({ source: 'Isolated no-key API replay; local media measured with ffprobe; refresh after speech cache changes.', audio, requests }, null, 2) + '\n')
}
console.log(`API checks passed: 9 chapters, 7 real voice turns, 5 POs, manager alert, 200 short, ${audioUrls.length} audio files, / and /play SPA shell.`)
