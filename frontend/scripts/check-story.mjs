import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { execFileSync } from 'node:child_process'
import { StoryRunner } from '../src/story/runner.js'
import { AUTO_GAP_MS, chapters } from '../src/story/script.js'
import { api } from '../src/api.js'
import { getAudio, pauseAudio, playUrl, resumeAudio, stopAudio } from '../src/audio.js'
import { handleStoryKey } from '../src/story/keyboard.js'
import { subtitleWindow } from '../src/story/subtitles.js'
import { checkPanelTransitions, storyPanels } from './check-story-panels.mjs'

// No browser required: exercise ownership, chapter cancellation, and mutation ordering.
globalThis.window = {}
class FakeAudio {
  duration = .08
  currentTime = 0
  play() {
    clearInterval(this.timer)
    this.onplaying?.()
    this.timer = setInterval(() => {
      this.currentTime += .02
      this.ontimeupdate?.()
      if (this.currentTime >= this.duration) { clearInterval(this.timer); this.onended?.() }
    }, 20)
    return Promise.resolve()
  }
  pause() { clearInterval(this.timer) }
  removeAttribute() {}
  load() {}
}
globalThis.Audio = FakeAudio
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
async function until(check, message) {
  for (let i = 0; i < 700; i++) { if (check()) return; await sleep(5) }
  throw new Error(`Timed out: ${message}`)
}
const samples = JSON.parse(await readFile(new URL('../../backend/media/samples/manifest.json', import.meta.url), 'utf8'))
let data, calls, resets, releaseTurn, turnGate
const panelRuns = []
const fixture = () => ({ factory: 'Shree Auto Components, Pune', demo_today: '2026-11-27', pos: [{ po_number: 448, supplier: 'Sharma Fasteners', lines: [{ id: 1, item: 'nut 6x6', qty: 5000, unit: 'pcs', due_date: '2026-11-28', status: 'pending' }, { id: 2, item: 'washer M6', qty: 2000, unit: 'pcs', due_date: '2026-11-28', status: 'pending' }] }], pinned: { text: 'Aaj\nDue aaj: PO 451\nDelayed: PO 448 washer\nBill pending: 448' } })
api.demo = async () => { resets++; data = fixture(); return structuredClone(data) }
api.state = async () => structuredClone(data)
api.samples = async () => samples
api.health = async () => ({ demo_mode: true })
api.messages = async () => [{ id: 300, chat_id: 'manager', kind: 'alert', sender: 'bot', text: 'PO 451 late. Line 2 at risk on Monday.', audio_url: '/alert.mp3' }]
api.voice = async (chat, payload) => {
  const id = payload.sample?.id || 'live'
  calls.push(id)
  if (turnGate) await turnGate
  const sample = samples.find((s) => s.id === id)
  if (id === '02_sharma_yes') { data.pos[0].lines[0].status = 'dispatched'; data.pos[0].lines[1].status = 'delayed' }
  if (id === '03_sharma_vehicle') data.pos[0].lines.forEach((l) => { l.vehicle_number = 'MH12 AB 4521' })
  if (id === '04d_store_received') { data.pos[0].lines[0].status = 'received'; data.pos[0].lines[0].short_qty = 200; data.pos[0].lines[0].received_qty = 4800 }
  const n = calls.length * 2
  return { user_message: { id: n, chat_id: chat, sender: 'user', kind: 'voice', transcript: sample?.transcript || 'Live recording', audio_url: '/sample.mp3' }, bot_messages: [{ id: n + 1, chat_id: chat, sender: 'bot', kind: 'voice', text: `Reply to ${id}`, audio_url: '/reply.mp3' }], latency_ms: 47 }
}
function createRunner() {
  calls = []; resets = 0; turnGate = null
  const runner = new StoryRunner()
  const panels = [storyPanels(runner.state)]
  panelRuns.push(panels)
  runner.subscribe(() => panels.push(storyPanels(runner.state)))
  const wait = runner.wait.bind(runner)
  runner.wait = (ms, ctx) => wait(Math.min(ms, 10), ctx)
  return runner
}
const expected = ['01_sharma_update', '02_sharma_yes', '03_sharma_vehicle', '04_store_today', '05_gupta_delay', '05b_gupta_yes', '04d_store_received']

// Normal auto playback reaches the final board and stops itself.
{
  const runner = createRunner()
  const play = runner.play.bind(runner)
  runner.play = async (message, ctx) => {
    if (message.sender === 'bot' && /04d_store_received/.test(message.text)) assert.match(runner.state.caption.text, /4,800 received.*200 short/)
    return play(message, ctx)
  }
  await runner.init(); runner.start()
  await until(() => runner.state.status === 'ended', 'auto story ends')
  assert.deepEqual(calls, expected)
  assert.equal(runner.state.auto, false)
  assert.equal(runner.state.board.full, true)
  assert.equal(runner.state.data.pos[0].lines[0].short_qty, 200)
  assert.equal(Object.values(runner.state.phones).filter((p) => p.visible).length, 0)
  assert.equal(runner.snapshots.size, chapters.length)
  assert.match(runner.snapshots.get(7).caption.text, /4,800 received.*200 short/)
  assert.equal(runner.state.phones.manager.messages[0].time, '10:42')
  assert.equal(resets, 1)
  runner.dispose()
}
// Next during an accepted network request awaits that exact write; Back never resends.
{
  const runner = createRunner()
  await runner.init(); runner.setAuto(false); runner.start()
  await runner.next()
  assert.equal(runner.state.chapterIndex, 1)
  turnGate = new Promise((resolve) => { releaseTurn = resolve })
  await until(() => calls.length === 1, 'first voice request starts')
  const skipping = runner.next()
  await sleep(30)
  assert.equal(runner.state.navigating, true)
  assert.equal(calls.length, 1)
  releaseTurn(); turnGate = null
  await skipping
  assert.equal(runner.state.chapterIndex, 2)
  await until(() => runner.snapshots.has(2), 'readback finishes')
  const before = [...calls]
  runner.back()
  assert.equal(runner.state.chapterIndex, 1)
  await runner.next()
  assert.equal(runner.state.chapterIndex, 2)
  assert.deepEqual(calls, before)
  for (let index = 3; index < chapters.length; index++) { await runner.next(); assert.equal(runner.state.chapterIndex, index) }
  await until(() => runner.state.status === 'ended', 'manual story ends')
  assert.deepEqual(calls, expected)
  runner.dispose()
}
// The genuine manager message is visible and its entire playback is awaited.
{
  const runner = createRunner()
  await runner.init()
  for (let index = 0; index < 6; index++) {
    runner.patch({ chapterIndex: index, status: 'playing', auto: false })
    await runner.run(index, { fast: true })
  }
  let releaseAlert, alertStarted = false
  const alertGate = new Promise((resolve) => { releaseAlert = resolve })
  const play = runner.play.bind(runner)
  runner.play = async (message, ctx) => {
    if (message.kind === 'alert') { alertStarted = true; await alertGate }
    return play(message, ctx)
  }
  runner.patch({ auto: true }); runner.launch(6)
  await until(() => alertStarted, 'manager alert begins')
  assert.equal(runner.state.phones.manager.messages.at(-1).id, 300)
  assert.match(runner.state.caption.text, /manager hears/i)
  await sleep(120)
  assert.equal(runner.state.chapterIndex, 6)
  assert.equal(runner.snapshots.has(6), false)
  releaseAlert()
  await until(() => runner.state.chapterIndex === 7, 'alert finishes before advancing')
  runner.dispose()
}
// Timers and media stay paused, including a network response resolving while paused.
{
  const runner = createRunner()
  await runner.init(); runner.setAuto(false); runner.start()
  runner.pause()
  const count = runner.state.phones.intro?.messages.length || 0
  await sleep(70)
  assert.equal(runner.state.status, 'paused')
  assert.equal(runner.state.phones.intro?.messages.length || 0, count)
  runner.resume(); await runner.next()
  turnGate = new Promise((resolve) => { releaseTurn = resolve })
  await until(() => calls.length, 'request starts before pause')
  runner.pause(); releaseTurn(); turnGate = null
  await sleep(120)
  assert.equal(runner.state.status, 'paused')
  assert.equal(runner.state.phones.sharma.messages[0].showTranscript, false)
  runner.resume()
  await until(() => runner.snapshots.has(1), 'resume finishes transcript')
  runner.dispose()
}
// Restart drains a pending write before resetting, then starts a fresh story.
{
  const runner = createRunner()
  await runner.init(); runner.setAuto(false); runner.start(); await runner.next()
  turnGate = new Promise((resolve) => { releaseTurn = resolve })
  await until(() => calls.length, 'request starts before restart')
  const restarting = runner.restart()
  await sleep(20); assert.equal(resets, 1)
  releaseTurn(); turnGate = null
  await restarting
  assert.equal(resets, 2)
  assert.equal(runner.state.chapterIndex, 0)
  runner.dispose()
}
// Audio progress is sourced from the element, and its Promise survives pause/resume.
{
  let ended = false
  const promise = playUrl('/test.mp3', { key: 'test', text: 'voice note' }).then(() => { ended = true })
  await sleep(30); pauseAudio()
  const progress = getAudio().progress
  await sleep(100)
  assert.equal(ended, false); assert.equal(getAudio().progress, progress)
  resumeAudio(); await promise
  assert.equal(getAudio().progress, 1)
  stopAudio()
}
// A live recording replaces the scripted sample and keeps deferred readback in chapter 2.
{
  const runner = createRunner()
  await runner.init(); runner.setAuto(false); runner.start(); await runner.next()
  runner.patch({ health: { demo_mode: false } })
  await runner.live(new Blob(['recording'], { type: 'audio/webm' }))
  await until(() => runner.snapshots.has(1), 'live override completes first chapter')
  assert.deepEqual(calls, ['live'])
  assert.equal(runner.state.phones.sharma.recording, false)
  assert.equal(runner.state.phones.sharma.messages.filter((m) => m.sender === 'bot').length, 0)
  await runner.next()
  await until(() => runner.snapshots.has(2), 'real readback plays in chapter 2')
  assert.equal(runner.state.phones.sharma.messages.filter((m) => m.sender === 'bot').length, 1)
  assert.deepEqual(calls, ['live'])
  runner.dispose()
}
// Opening the live override pauses before the first automatic sample can be sent.
{
  const runner = createRunner()
  await runner.init(); runner.start(); await runner.next(); runner.pause()
  await sleep(100)
  assert.deepEqual(calls, [])
  runner.patch({ health: { demo_mode: false } })
  await runner.live(new Blob(['recording'], { type: 'audio/webm' }))
  await until(() => runner.snapshots.has(1), 'live with auto initially on')
  await sleep(150)
  assert.equal(runner.state.auto, false)
  assert.deepEqual(calls, ['live'], 'a live update must never auto-send scripted haan')
  runner.dispose()
}
// Re-sending after the scripted first update replaces its completed snapshot.
{
  const runner = createRunner()
  await runner.init(); runner.setAuto(false); runner.start(); await runner.next()
  await until(() => runner.snapshots.has(1), 'scripted first update completes')
  runner.patch({ health: { demo_mode: false }, auto: true })
  await runner.live(new Blob(['new update'], { type: 'audio/webm' }))
  await until(() => runner.snapshots.has(1), 'new live update replaces old completed chapter')
  await sleep(120)
  assert.deepEqual(calls, ['01_sharma_update', 'live'])
  assert.equal(runner.state.auto, false)
  await runner.next()
  await until(() => runner.snapshots.has(2), 'replacement readback completes')
  assert.match(runner.state.phones.sharma.messages.find((m) => m.sender === 'bot').text, /Reply to live/)
  assert.deepEqual(calls, ['01_sharma_update', 'live'], 'no automatic haan after re-sending an update')
  runner.dispose()
}
// Global shortcuts still work with focus on any clicked button, but not text entry.
{
  const invoked = []
  const story = { auto: true, status: 'playing', pause: () => invoked.push('pause'), resume: () => invoked.push('resume'), next: () => invoked.push('next'), back: () => invoked.push('back'), restart: () => invoked.push('restart'), setAuto: (value) => invoked.push(value) }
  const event = (key, target = { tagName: 'BUTTON', closest: () => null }) => ({ key, code: key === ' ' ? 'Space' : key, target, preventDefault() { this.defaultPrevented = true } })
  for (const key of [' ', 'ArrowRight', 'ArrowLeft', 'a', 'r']) {
    const e = event(key); handleStoryKey(e, story); assert.equal(e.defaultPrevented, true)
  }
  assert.deepEqual(invoked, ['pause', 'next', 'back', false, 'restart'])
  handleStoryKey(event(' ', { tagName: 'INPUT', closest: () => ({}) }), story)
  handleStoryKey(event(' ', { isContentEditable: true }), story)
  handleStoryKey(event(' '), story, { mic: true })
  assert.equal(invoked.length, 5)
}
// Long replies keep live captions in a bounded, readable rolling window.
{
  const text = Array.from({ length: 50 }, (_, i) => `word${i}`).join(' ')
  const window = subtitleWindow(text, .5)
  assert.equal(window.words.length, 12)
  assert.equal(window.words[window.current], 'word25')
  assert.equal(subtitleWindow(text, 1).words.at(-1), 'word49')
}
// Real clips have priority; failed clips use hi-IN speech with pause/resume/abort.
{
  const Audio = globalThis.Audio
  const spoken = [], actions = []
  let voices = [{ lang: 'hi-IN', name: 'Hindi' }]
  window.SpeechSynthesisUtterance = class { constructor(text) { this.text = text } }
  window.speechSynthesis = { getVoices: () => voices, speak: (u) => spoken.push(u), pause: () => actions.push('pause'), resume: () => actions.push('resume'), cancel: () => actions.push('cancel') }
  await playUrl('/real-priority.mp3', { text: 'Asli clip' })
  assert.equal(spoken.length, 0)
  globalThis.Audio = class extends FakeAudio { play() { return Promise.reject(new Error('404')) } }
  let ended = false
  const playback = playUrl('/hindi-fallback.mp3', { text: 'PO 448 ka hisaab.', speech_text: 'पी ओ चार सौ अड़तालीस का हिसाब।' }).then(() => { ended = true })
  await until(() => spoken.length === 1, 'Hindi browser speech starts')
  assert.equal(spoken[0].lang, 'hi-IN')
  assert.equal(spoken[0].text, 'पी ओ चार सौ अड़तालीस का हिसाब।')
  const beforePause = actions.length
  pauseAudio(); const progress = getAudio().progress
  await sleep(120)
  assert.equal(ended, false); assert.equal(getAudio().progress, progress)
  resumeAudio(); spoken[0].onend(); await playback
  assert.deepEqual(actions.slice(beforePause, beforePause + 2), ['pause', 'resume'])
  // Voices can arrive after the failed URL. Pausing during this lookup remains safe.
  voices = []
  const late = playUrl(null, { text: 'Der se Hindi awaaz' })
  pauseAudio(); voices = [{ lang: 'hi-IN' }]
  await sleep(100); assert.equal(spoken.length, 1)
  resumeAudio(); await until(() => spoken.length === 2, 'late voice loads')
  stopAudio(); await late
  assert.equal(spoken[1].onend, null)
  assert.equal(getAudio().key, null)
  assert(actions.includes('cancel'))
  delete window.speechSynthesis; delete window.SpeechSynthesisUtterance
  globalThis.Audio = Audio
}
// Rejected turns show an error then continue; missing media resolves by transcript timing.
{
  const runner = createRunner()
  const voice = api.voice
  api.voice = async () => { throw new Error('deliberate offline check') }
  await runner.init(); runner.setAuto(false); runner.start()
  await runner.next(); await runner.next()
  assert.equal(runner.state.chapterIndex, 2)
  assert.equal(runner.state.toast, '')
  api.voice = voice
  runner.dispose()
  const Audio = globalThis.Audio
  globalThis.Audio = class extends FakeAudio { play() { return Promise.reject(new Error('missing clip')) } }
  await playUrl('/missing.mp3', { key: 'missing', text: 'x' })
  assert.equal(getAudio().progress, 1)
  assert(getAudio().missing.includes('/missing.mp3'))
  stopAudio(); globalThis.Audio = Audio
}
checkPanelTransitions(panelRuns)
console.log('Story checks passed: all sample turns, auto finish, next/back, pause/resume, restart ordering, live pause/override, focused-button shortcuts, rolling subtitles, Hindi speech fallback, API errors, audio progress.')

// Deterministic timing: measured local clips + every scripted and implicit wait.
// Regenerate with the isolated API check's --write-timing after speech changes.
const manifest = JSON.parse(await readFile(new URL('./story-audio-manifest.json', import.meta.url), 'utf8'))
assert.equal(manifest.audio.length, 15)
for (const clip of manifest.audio) {
  const file = new URL(`../../backend${clip.url}`, import.meta.url)
  assert.equal(createHash('sha256').update(await readFile(file)).digest('hex'), clip.sha256, 'Speech changed: rerun check-story-api.mjs --write-timing')
  const seconds = Number(execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1', file.pathname], { encoding: 'utf8' }).trim())
  assert(Math.abs(seconds - clip.seconds) < .002, clip.url)
}
const audit = chapters.map((chapter, index) => {
  const clips = manifest.audio.filter((clip) => clip.chapterIndex === index)
  const sends = chapter.steps.filter((s) => s.type === 'send')
  const replies = clips.length - sends.length - chapter.steps.filter((s) => s.type === 'managerAlert').length
  const explicitMs = chapter.steps.filter((s) => s.type === 'wait').reduce((n, s) => n + s.ms, 0)
  const implicitMs = sends.length * 1200 + sends.filter((s) => !s.defer).length * 500 + Math.max(0, replies) * 350
  return { chapter: chapter.id, audio: clips.reduce((n, clip) => n + clip.seconds, 0), waits: (explicitMs + implicitMs + (index < chapters.length - 1 ? AUTO_GAP_MS : 0)) / 1000 }
})
const audioSeconds = audit.reduce((n, c) => n + c.audio, 0)
const waitSeconds = audit.reduce((n, c) => n + c.waits, 0)
const apiSeconds = manifest.requests.reduce((n, r) => n + r.ms, 0) / 1000
// Include Next's extra state refreshes (8), 40ms timer quantization and scheduling.
const schedulingAllowance = 5
const estimate = audioSeconds + waitSeconds + apiSeconds + schedulingAllowance
assert.equal(chapters.at(-1).steps.at(-1).ms, 5000, 'Final hold counts toward the budget')
assert(estimate <= 165, `Story estimate ${estimate.toFixed(2)}s exceeds 165s`)
console.table(audit.map((c) => ({ chapter: c.chapter, audio: c.audio.toFixed(2), waits: c.waits.toFixed(2) })))
console.log(`Timing audit: ${audioSeconds.toFixed(2)}s real audio + ${waitSeconds.toFixed(2)}s waits (including final 5s) + ${apiSeconds.toFixed(2)}s isolated API time + ${schedulingAllowance}s scheduling allowance = ${estimate.toFixed(2)}s. API/sample overlap is conservatively not deducted. Browser wall-clock confirmation still required.`)
