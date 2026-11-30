import { api } from './api.js'
import { bindManifest, clipUrl, makeTimeline, readMedia, rounded } from './timeline.js'

export function comparison(pos, invoice) {
  const po = pos.find(p => Number(p.po_number) === Number(invoice?.po_number))
  const line = po?.lines.find(l => l.item.toLowerCase() === invoice.item.toLowerCase() && l.unit === invoice.unit)
  if (!line) throw new Error('The invoice has no corresponding purchase order line.')
  const rate = Number(line.rate ?? line.basic_rate ?? line.unit_rate)
  const bill = Number(invoice.rate)
  const qty = Number(line.status === 'received' || line.received_qty > 0 ? line.received_qty : invoice.qty)
  if (![rate, bill, qty].every(Number.isFinite)) throw new Error('Missing rate or quantity in the document response.')
  const delta = bill - rate
  return { po, line, rate, bill, qty, delta, excess: delta * qty }
}

const chatIds = ['owner', 'gupta', 'sharma', 'patel', 'store']
async function readSnapshot(previous, chats, savedVoice) {
  const [pos, threads] = await Promise.all([api.pos(), Promise.all([...new Set(chats)].map(async chat => {
    const messages = await api.messages(chat)
    return [chat, messages.map(m => savedVoice.has(m.id) ? { ...m, ...savedVoice.get(m.id) } : m)]
  }))])
  return { pos, messages: { ...previous.messages, ...Object.fromEntries(threads) } }
}

export async function replayStory() {
  await api.reset()
  const steps = bindManifest(await api.manifest())
  const voices = new Map()
  const [media, initial] = await Promise.all([readMedia(), readSnapshot({}, chatIds, voices)])
  const turns = []
  let previous = initial
  for (const step of steps) {
    const result = await api.step(step)
    if (!result.message || result.source === 'no_key') throw new Error('No saved message for ' + step.id)
    if (step.call !== 'document') {
      const sample = media.samples.find(s => s.id === step.payload.sample_id)
      voices.set(result.message.id, {
        ...result.message, transcript: result.message.transcript || result.transcript,
        audio_url: result.message.audio_url || clipUrl(sample?.file, true),
      })
    }
    const snapshot = await readSnapshot(previous, ['owner', step.chat, ...(result.routed || []).map(m => m.chat_id)], voices)
    turns.push({ step, result, snapshot })
    previous = snapshot
  }

  const billTurn = turns.find(turn => turn.step.payload.kind === 'invoice')
  const invoice = billTurn.result.record || billTurn.result.invoice
  const cmp = comparison(billTurn.snapshot.pos, invoice)
  const billMessages = billTurn.result.owner_messages || []
  const rateMessage = billMessages.find(m => m.kind === 'alert') || billMessages.find(m => m.kind !== 'pinned')
  if (!rateMessage) throw new Error('The invoice response is missing its owner rate check.')
  // This specific recorded take quotes all three operands. A changed bill must use the actual check.
  const recordedRate = cmp.rate === 62 && cmp.bill === 68 && cmp.qty === 2000
  const flagged = rateMessage.kind === 'alert' && cmp.excess > 0
  const sharma = turns.find(turn => turn.step.call === 'vendor_voice' && turn.step.chat === 'sharma')
  const delay = sharma.result.owner_messages?.find(m => m.kind === 'alert') ||
    sharma.result.alerts?.find(m => m.kind === 'alert')
  const { timeline, clips } = makeTimeline(media, { rateText: rateMessage.text, recordedRate: flagged && recordedRate, flagged,
    onTimeTranscript: delay ? null : sharma.result.transcript })
  const scenes = []
  const at = (row, fraction) => {
    const { start, end } = timeline.rows[row - 1]
    return rounded(start + fraction * (end - start))
  }
  const clipEnd = row => clips.find(c => c.row === row).end
  const cue = (t, patch, kind, chat, text = '') => {
    scenes.push({ t, patch })
    timeline.events.push({ t, kind, chat, text })
  }
  const sound = (t, sound) => timeline.sfx.push({ t, sound })
  const positions = [clipEnd(2), at(4, 0), clipEnd(4), at(5, 0), clipEnd(6), at(7, 0), at(8, 0), clipEnd(9)]
  for (const [i, turn] of turns.entries()) {
    const t = turn.t = positions[i]
    const { step, result, snapshot } = turn
    const previous = i ? turns[i - 1].snapshot.messages : initial.messages
    timeline.events.push({ t, kind: step.call, chat: step.chat, text: result.transcript || result.message.text })
    for (const [chat, thread] of Object.entries(snapshot.messages)) {
      for (const m of thread) {
        if (m.id === result.message.id || previous[chat]?.some(old => old.id === m.id && old.text === m.text)) continue
        timeline.events.push({ t, kind: m.sender === 'agent' && chat !== 'owner' ? 'routed' : m.kind, chat, text: m.text })
      }
    }
  }
  for (const row of timeline.rows) {
    const opener = ({ 4: 'gupta', 5: 'sharma', 7: 'store', 8: 'gupta' })[row.id] || 'owner'
    cue(row.start, { chat: opener, doc: null, reveal: '', alert: null, cards: [], focus: null, slip: null,
      micStart: null, sampleNote: '', title: row.id === 10 }, 'chat', opener)
  }
  for (const turn of turns.filter(turn => turn.step.call === 'owner_voice')) {
    const { row } = turn.step
    cue(at(row, 0), { micStart: at(row, 0) }, 'mic_hold', 'owner')
    sound(at(row, 0), 'hold-thump')
    cue(turn.t, { micStart: null, cards: row === 2 ? [] : turn.result.routed || [] }, 'mic_release', 'owner')
    sound(turn.t, 'send-swoosh')
  }
  const firstSample = turns.find(turn => turn.result.source === 'sample' && !turn.result.key_set)
  if (firstSample) cue(firstSample.t, { sampleNote: 'Key not set, using sample.' }, 'sample', firstSample.step.chat)
  const routes = turns[0].result.routed || []
  cue(at(3, 0), { cards: routes.slice(0, 1) }, 'cards', 'owner')
  cue(at(3, .35), { cards: routes }, 'cards', 'owner')
  sound(at(3, .35), 'pop')
  cue(rounded((clipEnd(4) + at(4, 1)) / 2), { chat: 'owner', focus: 'summary' }, 'summary', 'owner')
  cue(clipEnd(5), { chat: 'owner', focus: 'summary', alert: delay || null }, delay ? 'show_alert' : 'summary', 'owner', delay?.text)
  const receipt = turns[5].snapshot.pos.flatMap(po => {
    const before = turns[4].snapshot.pos.find(p => p.po_number === po.po_number)
    return po.lines.filter(line => line.status === 'received' && before?.lines.find(l => l.item === line.item)?.status !== 'received')
  })[0]
  if (receipt?.status === 'received') cue(at(7, .35), { slip: receipt }, 'weigh_slip', 'store')
  cue(at(7, .77), { chat: 'owner', slip: null }, 'chat', 'owner')
  for (const row of [4, 5, 7, 8]) sound(at(row, 0), 'notification-ping')
  sound(clipEnd(4), 'paper-rustle')
  sound(at(7, .35), 'scale-beep')
  const billAt = offset => rounded(timeline.rows[7].start + offset)
  cue(billAt(.6), { doc: 'invoice' }, 'document_view', 'gupta')
  cue(billAt(3.4), { doc: null, chat: 'owner', alert: flagged ? rateMessage : null, focus: 'rate' }, 'rate_check', 'owner', rateMessage.text)
  for (const [offset, reveal] of [[7, 'po'], [7.94, 'bill'], [9.58, 'delta']]) {
    cue(billAt(offset), { doc: 'compare', reveal }, 'compare', 'owner', reveal)
  }
  sound(billAt(7.94), 'counter-tick')
  if (flagged) sound(billAt(9.58), 'stop-thud')
  cue(at(10, 0), { focus: 'final', alert: flagged ? rateMessage : null }, 'summary', 'owner')
  sound(at(10, 0), 'cup-clink')
  for (const clip of clips.filter(c => c.url)) timeline.events.push({ t: clip.start, kind: 'audio', chat: '', text: clip.url })
  scenes.sort((a, b) => a.t - b.t)
  timeline.events.sort((a, b) => a.t - b.t)
  timeline.sfx.sort((a, b) => a.t - b.t)
  return { initial, turns, invoice, rateMessage, timeline, clips, scenes }
}

// No IO during a seek. Each frame starts with its immutable server snapshot and row cues.
export function frameAt(story, seconds) {
  if (!Number.isFinite(seconds)) throw new TypeError('Seek time must be finite seconds.')
  const { timeline } = story
  const t = Math.min(timeline.total_s, Math.max(0, seconds))
  const row = timeline.rows.findLast(r => r.start <= t)
  const turn = story.turns.findLast(turn => turn.t <= t)
  const snapshot = turn?.snapshot || story.initial
  const view = Object.assign({}, ...story.scenes.filter(c => c.t >= row.start && c.t <= t).map(c => c.patch))
  const messages = { ...snapshot.messages }
  if (view.chat === 'owner' && view.focus) {
    const summary = messages.owner.filter(m => m.kind === 'pinned')
    if (view.focus === 'final') messages.owner = [...summary, ...messages.owner.filter(m => m.kind === 'alert' || m.id === story.rateMessage.id)]
    else {
      const target = view.alert || (view.focus === 'rate' && story.rateMessage)
      const last = target ? [target] : summary
      messages.owner = [...messages.owner.filter(m => !last.some(l => l.id === m.id)), ...last]
    }
  }
  const caption = timeline.captions.find(c => c.t_start <= t && t < c.t_end) || null
  return { ...view, t, row: row.id, elapsed: t - row.start, duration: row.end - row.start, screen: 'chat',
    messages, pos: snapshot.pos, invoice: story.turns.some(turn => turn.step.payload.kind === 'invoice' && turn.t <= t) ? story.invoice : null,
    micHeld: view.micStart != null, micSeconds: view.micStart == null ? 0 : t - view.micStart, caption }
}
