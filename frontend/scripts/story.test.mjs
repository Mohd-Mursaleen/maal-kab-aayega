import assert from 'node:assert/strict'
import test from 'node:test'
import { setTimeout as delay } from 'node:timers/promises'
import { mountApp, until } from './jsdom-app.mjs'
import { manifest } from './mock-server.mjs'
import { bindManifest, makeTimeline, rows } from '../src/story/timeline.js'
import { comparison } from '../src/story/runner.js'
import { checkFreePlay } from './check-interactions.mjs'

const fallback = { narration: [], samples: [] }
const capture = '/story?capture=1'
async function withApp(path, options, check) {
  const app = await mountApp(path, options)
  try { return await check(app) } finally { await app.close() }
}
const cueTime = (timeline, kind, chat) => timeline.events.find(e => e.kind === kind && (!chat || e.chat === chat)).t

test('seek commits synchronously and is identical after repeat, rewind and fresh mount', async () => {
  const html = await withApp(capture, fallback, async ({ window: w, root, writes, requests }) => {
    const count = requests.length
    w.__seek(12.3)
    const first = w.document.documentElement.outerHTML
    w.__seek(12.3)
    assert.equal(w.document.documentElement.outerHTML, first)
    w.__seek(30)
    assert.equal(root.querySelector('.stage').dataset.time, '30')
    assert.notEqual(w.document.documentElement.outerHTML, first)
    w.__seek(12.3)
    assert.equal(w.document.documentElement.outerHTML, first)
    await delay(40)
    assert.equal(w.document.documentElement.outerHTML, first)
    assert.equal(writes.length, 9)
    assert.throws(() => w.__seek(NaN), /finite/)
    w.__seek(-3)
    assert.equal(root.querySelector('.stage').dataset.row, '1')
    w.__seek(1e6)
    assert.equal(root.querySelector('.stage').dataset.row, '10')
    assert.equal(requests.length, count)
    return first
  })
  await withApp(capture, fallback, ({ window: w, root }) => { w.__seek(12.3); assert.equal(w.document.documentElement.outerHTML, html) })
})

test('timeline publishes contiguous rows, bounded ordered events, captions and SFX', async () => {
  await withApp(capture, fallback, ({ window: { __storyTimeline: t } }) => {
    assert.deepEqual(Object.keys(t), ['fps_hint', 'total_s', 'rows', 'events', 'sfx', 'captions'])
    assert.equal(t.fps_hint, 30)
    assert.equal(t.total_s, 110)
    assert.deepEqual(t.rows.map(r => r.end - r.start), [4, 11, 7, 14, 14, 9, 12, 23, 10, 6])
    for (const [i, r] of t.rows.entries()) {
      assert.deepEqual(Object.keys(r), ['id', 'start', 'end', 'clip', 'caption'])
      assert.equal(r.start, t.rows[i - 1]?.end || 0)
      assert.equal(r.id, i + 1)
    }
    for (const [array, keys] of [[t.events, ['t', 'kind', 'chat', 'text']], [t.sfx, ['t', 'sound']]]) {
      assert(array.length > 0)
      for (const [i, e] of array.entries()) {
        assert.deepEqual(Object.keys(e), keys)
        assert(e.t >= (array[i - 1]?.t || 0) && e.t <= t.total_s)
      }
    }
    for (const c of t.captions) {
      assert.deepEqual(Object.keys(c), ['t_start', 't_end', 'text', 'speaker'])
      assert(c.t_end > c.t_start && c.t_end <= t.total_s && c.text && c.speaker)
    }
  })
})

test('measured narration and sample lengths drive the same clock with 350 ms gaps', () => {
  const media = { narration: [{ row: 4, file: 'n.mp3', duration_s: 1.2, text: 'Gaadi nikli.' }],
    samples: [{ id: 'gupta_dispatched', file: 'g.mp3', duration_s: 3.5 }] }
  const { timeline, clips } = makeTimeline(media, { rateText: '', recordedRate: true, flagged: true })
  assert.deepEqual(clips.filter(c => c.row === 4).map(c => [c.start, c.end, c.url]),
    [[22, 25.5, '/media/samples/g.mp3'], [25.85, 27.05, '/audio/story/n.mp3']])
  assert.equal(timeline.rows[3].end, 36)
  assert.equal(timeline.rows[1].end - timeline.rows[1].start, rows[1].target)
  media.samples[0].duration_s = 14
  const extended = makeTimeline(media, { recordedRate: true, flagged: true }).timeline
  assert.equal(extended.rows[3].end, 37.55)
  assert.equal(extended.rows[4].start, 37.55)
  const billMedia = { narration: [{ row: 8, file: '08_gupta_bill.mp3', duration_s: 1.279683 },
    { row: '8b', file: '08b_bill_rate.mp3', duration_s: 3.864762 }], samples: [] }
  const billClips = makeTimeline(billMedia, { recordedRate: true, flagged: true }).clips.filter(c => c.row === 8)
  assert.equal(billClips[1].start, 78)
  assert.equal(billClips[1].end, 81.864762)
})

test('replay consumes each server step once with multipart voice or structured JSON', async () => {
  await withApp(capture, fallback, ({ writes, window: w }) => {
    assert.equal(writes[0].path, '/api/demo/reset')
    assert.deepEqual(writes.slice(1), manifest.map(s => ({ path: '/api/chats/' + s.chat + '/' + (s.call === 'document' ? 'document' : 'voice'), input: s.payload })))
    const turns = w.__storyTimeline.events.filter(e => ['owner_voice', 'vendor_voice', 'store_voice', 'document'].includes(e.kind))
    assert.deepEqual(turns.map(e => [e.kind, e.chat]), manifest.map(s => [s.call, s.chat]))
    const evidence = w.__storyEvidence
    assert.deepEqual(Object.keys(evidence).sort(), ['clips', 'initial', 'invoice', 'rateMessage', 'scenes', 'turns'])
    const response = evidence.turns[6].result
    assert.equal(evidence.invoice, response.record)
    assert(response.owner_messages.includes(evidence.rateMessage))
    const invoice = turns[6]
    assert(w.__storyTimeline.events.some(e => e.kind === 'alert' && e.text.includes('G-118') && e.t === invoice.t))
  })
  assert.throws(() => bindManifest(manifest.toReversed()), /Unexpected/)
  assert.throws(() => bindManifest(manifest.slice(1)), /eight/)
})

test('every rendered cue is free of legacy labels and phone-only omits world and captions', async () => {
  await withApp(capture + '&w=1080', fallback, ({ root, window: w }) => {
    assert.equal(root.querySelector('.stage').dataset.layout, 'phone')
    for (const { t } of w.__storyTimeline.events) {
      w.__seek(t)
      assert.doesNotMatch(root.outerHTML, /fixture|flow bubble|built by voice|android keyboard/i)
      assert(!root.querySelector('.world,.caption-zone,.transport,video,audio'))
    }
  })
})

test('invoice photo, automatic owner finding and comparison stages each hold until their next cue', async () => {
  await withApp(capture + '&w=1080', {}, ({ root, window: w }) => {
    const timeline = w.__storyTimeline
    assert.deepEqual(timeline.rows.map(r => r.start), [0, 4, 15, 22, 36, 50, 59, 71, 94, 104])
    assert.equal(timeline.total_s, 110)
    for (const [t, screen, chat, reveal] of [
      [71, 'chat', 'gupta'], [71.599, 'chat', 'gupta'], [71.6, 'invoice', 'gupta'], [74.399, 'invoice', 'gupta'],
      [74.4, 'chat', 'owner'], [77.999, 'chat', 'owner'], [78, 'compare', 'owner', 'po'],
      [78.94, 'compare', 'owner', 'bill'], [80.58, 'compare', 'owner', 'delta'], [93.999, 'compare', 'owner', 'delta'],
    ]) {
      w.__seek(t)
      assert.equal(root.querySelector('[data-chat]').dataset.chat, chat)
      const panel = root.querySelector('[data-screen]')
      assert.equal(panel.dataset.screen, screen)
      assert.equal(panel.dataset.reveal, reveal)
      if (t === 74.4) assert.equal(root.querySelector('.wa-messages article:last-child .wa-text').textContent, w.__storyEvidence.rateMessage.text)
    }
  })
})

test('owner recordings release to outgoing notes and vendor and gate notes have incoming transcript chips', async () => {
  await withApp(capture, fallback, ({ root, window: w }) => {
    const t = w.__storyTimeline
    for (const event of t.events.filter(e => e.kind === 'mic_hold')) {
      w.__seek(event.t + .2)
      assert(root.querySelector('[data-mic="holding"] .recording-strip time'))
    }
    for (const event of t.events.filter(e => e.kind.endsWith('_voice'))) {
      w.__seek(event.t)
      const direction = event.chat === 'owner' ? 'outgoing' : 'incoming'
      const chip = [...root.querySelectorAll('.wa-' + direction + ' .transcript-chip')].at(-1)
      assert.equal(chip?.textContent, event.text)
      assert(root.querySelector('.voice-note time'))
    }
    w.__seek(cueTime(t, 'weigh_slip'))
    assert.match(root.querySelector('.weigh-slip').textContent, /2,000 kg/)
    w.__seek(t.total_s)
    assert(root.querySelector('.summary-title'))
    assert.equal(root.querySelectorAll('.wa-alert').length, 2)
  })
})

test('rate flip uses the server comparison, caption and decision; on-time delivery has no delay alert', async () => {
  await withApp(capture, { ...fallback, rate: 62, onTime: true }, ({ root, window: w }) => {
    const t = w.__storyTimeline
    assert(!t.sfx.some(e => e.sound === 'stop-thud'))
    assert(!t.events.some(e => ['alert', 'show_alert'].includes(e.kind)))
    assert(!JSON.stringify(t).includes('baarah hazaar'))
    assert(!t.rows[4].caption.includes('Chahiye kal'))
    w.__seek(t.events.find(e => e.kind === 'compare' && e.text === 'delta').t)
    assert.match(root.querySelector('.difference').textContent, /Rate matches PO/)
    w.__seek(t.total_s)
    assert.doesNotMatch(root.textContent, /ALERT|12,000/)
    assert.match(root.textContent, /rate PO ke barabar/)
  })
})

test('comparison preserves recorded zero weight and uses billed quantity before receipt', () => {
  const invoice = { po_number: 451, item: 'Coil', unit: 'kg', rate: 68, qty: 2000 }
  for (const [status, expected] of [['received', 0], ['dispatched', 2000]]) {
    const line = { item: 'Coil', unit: 'kg', rate: 62, received_qty: 0, status }
    assert.equal(comparison([{ po_number: 451, lines: [line] }], invoice).qty, expected)
  }
})

test('typed free play preserves failed drafts and reloads accepted messages without resending', checkFreePlay)

test('mic release uploads audio, no-key opens three samples and the chosen note appears once', async () => {
  await withApp('/play', fallback, async ({ window: w, root, writes }) => {
    await until(() => root.querySelector('.summary-title'))
    let stopped = 0
    w.navigator.mediaDevices = { getUserMedia: async () => ({ getTracks: () => [{ stop: () => stopped++ }] }) }
    class Recorder {
      mimeType = 'audio/webm'
      start() { this.state = 'recording' }
      stop() { this.state = 'inactive'; this.ondataavailable({ data: new Blob(['mic'], { type: this.mimeType }) }); this.onstop() }
    }
    w.MediaRecorder = globalThis.MediaRecorder = Recorder
    const mic = () => root.querySelector('[aria-label="Hold to talk"]')
    const pointer = type => mic().dispatchEvent(new w.MouseEvent(type, { bubbles: true, button: 0 }))
    try {
      pointer('pointerdown')
      await until(() => root.querySelector('.recording-strip'))
      pointer('pointerup')
      await until(() => root.querySelector('[role=dialog]'))
      assert.equal(stopped, 1)
      assert.equal(writes[0].input.audio.size, 3)
      assert.equal(root.querySelector('.sample-note').textContent, 'Mic needs GROQ_API_KEY. Using a sample clip.')
      const samples = root.querySelectorAll('.sample-sheet>button')
      assert.equal(samples.length, 3)
      samples[0].click()
      await until(() => root.querySelector('.wa-outgoing .transcript-chip'))
      assert.deepEqual(writes[1].input, { sample_id: 'owner_ask_status' })
      assert.match(root.textContent, /Gupta aur Sharma se pooch raha hoon/)
      await until(() => !mic().disabled)
      pointer('pointerdown')
      await until(() => root.querySelector('.sample-sheet'))
      assert(!root.querySelector('.sample-note'))
      assert.equal(writes.length, 2)
      assert.doesNotMatch(root.outerHTML, /fixture/i)
    } finally { delete globalThis.MediaRecorder }
  })
})

test('mounted capture loads both media manifests and uses target time for a missing file', async () => {
  const audio = '/audio/story/open.mp3'
  const sample = '/media/samples/ask.mp3'
  const options = { narration: [{ row: 1, file: audio, duration_s: 2.1, text: 'Ab main ek jagah bolta hoon.' },
    { row: 3, file: 'missing.mp3', duration_s: 99, text: 'Dono ko sawaal gaya.' }],
    samples: [{ id: 'owner_ask_status', file: 'ask.mp3', duration_s: 2.5 }], files: [audio, sample] }
  await withApp(capture, options, ({ window: w, root }) => {
    const t = w.__storyTimeline
    assert.deepEqual(t.rows.slice(0, 3).map(r => [r.start, r.end, r.clip]), [[0, 4, audio], [4, 15, sample], [15, 22, null]])
    assert.deepEqual(t.events.filter(e => e.kind === 'audio').map(e => [e.t, e.text]), [[0, audio], [4, sample]])
    w.__seek(6.499)
    assert(root.querySelector('[data-mic=holding]'))
    w.__seek(6.5)
    assert(root.querySelector('.transcript-chip'))
  })
})

test('keyboard starts normal playback, pause freezes time, row navigation uses saved replies', async () => {
  await withApp('/story', fallback, async ({ window: w, root, writes }) => {
    let callback = null, unlocks = 0
    globalThis.requestAnimationFrame = fn => { callback = fn; return 1 }
    globalThis.cancelAnimationFrame = () => { callback = null }
    w.AudioContext = class {
      constructor() { unlocks++ }
      resume() { return Promise.resolve() }
      suspend() { return Promise.resolve() }
      createBuffer() { return {} }
      createBufferSource() { return { connect() {}, start() {} } }
    }
    const key = (key, code = key) => w.dispatchEvent(new w.KeyboardEvent('keydown', { key, code, bubbles: true }))
    try {
      assert.equal(w.__storyReady, undefined)
      assert.equal(writes.length, 0)
      key('ArrowRight')
      assert.equal(unlocks, 1)
      await until(() => w.__story?.status === 'playing')
      assert.equal(w.__story.row, 2)
      assert(callback)
      key(' ', 'Space')
      await until(() => w.__story.status === 'paused')
      assert.equal(callback, null)
      key('ArrowRight')
      await until(() => w.__story.row === 3)
      assert(root.querySelector('.vendor-cards'))
      key('ArrowLeft')
      await until(() => w.__story.row === 2)
      assert.equal(writes.length, 9)
    } finally { delete globalThis.requestAnimationFrame; delete globalThis.cancelAnimationFrame }
  })
})

test('early release and pointer cancellation discard audio and release the microphone', async () => {
  await withApp('/play', fallback, async ({ window: w, root, writes }) => {
    await until(() => root.querySelector('.summary-title'))
    let permit, released = 0
    const stream = { getTracks: () => [{ stop: () => released++ }] }
    w.navigator.mediaDevices = { getUserMedia: () => new Promise(resolve => { permit = resolve }) }
    class Recorder {
      start() { this.state = 'recording' }
      stop() { this.state = 'inactive'; this.onstop() }
    }
    w.MediaRecorder = globalThis.MediaRecorder = Recorder
    const pointer = type => root.querySelector('[aria-label="Hold to talk"]').dispatchEvent(new w.MouseEvent(type, { bubbles: true }))
    try {
      pointer('pointerdown')
      pointer('pointerup')
      permit(stream)
      await until(() => released === 1)
      pointer('pointerdown')
      permit(stream)
      await until(() => root.querySelector('.recording-strip'))
      pointer('pointercancel')
      await until(() => released === 2 && !root.querySelector('.recording-strip'))
      assert.equal(writes.length, 0)
    } finally { delete globalThis.MediaRecorder }
  })
})
