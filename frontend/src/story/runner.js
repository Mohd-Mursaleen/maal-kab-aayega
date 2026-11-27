import { api, formatNumber, messageKey, sampleUrl } from '../api.js'
import { pauseAudio, playUrl, resumeAudio, stopAudio, unlockAudio } from '../audio.js'
import { AUTO_GAP_MS, chapters, introChats } from './script.js'

const clone = (value) => JSON.parse(JSON.stringify(value))
const cancelled = () => new DOMException('Chapter cancelled', 'AbortError')
const empty = () => ({ chapterIndex: 0, status: 'loading', phones: {}, board: { show: false, highlight: [] }, data: null, flashes: {}, caption: { text: chapters[0].caption, sub: chapters[0].sub }, callouts: [], chips: [], inbox: clone(introChats), title: false, closing: false, auto: true, toast: '', health: null, latency: null, navigating: false })

// Mutations are memoized independently from chapter playback. Cancelling animation never
// cancels an already accepted server turn; snapping awaits that SAME promise.
export class StoryRunner {
  state = empty()
  listeners = new Set()
  snapshots = new Map()
  turns = new Map()
  samples = []
  context = null
  cursor = 0
  pendingWrites = new Set()
  liveOverrides = new Map()
  runId = 0
  disposed = false
  subscribe = (fn) => { this.listeners.add(fn); return () => this.listeners.delete(fn) }
  getSnapshot = () => this.state
  patch(patch) { if (!this.disposed) { this.state = { ...this.state, ...patch }; this.listeners.forEach((fn) => fn()) } }
  phone(id, patch) { this.patch({ phones: { ...this.state.phones, [id]: { messages: [], ...this.state.phones[id], ...patch } } }) }
  add(id, message) {
    const current = this.state.phones[id] || { messages: [] }
    const messages = current.messages.filter((old) => old.id !== message.id)
    this.phone(id, { messages: [...messages, { chat_id: id, ...message, time: '10:42' }] })
  }
  check(ctx) { if (ctx.controller.signal.aborted || this.disposed) throw cancelled() }
  active(promise, ctx) {
    this.check(ctx)
    return new Promise((resolve, reject) => {
      const signal = ctx.controller.signal
      const abort = () => { signal.removeEventListener('abort', abort); reject(cancelled()) }
      signal.addEventListener('abort', abort, { once: true })
      Promise.resolve(promise).then((result) => { signal.removeEventListener('abort', abort); if (signal.aborted) reject(cancelled()); else resolve(result) }, (error) => { signal.removeEventListener('abort', abort); reject(error) })
    })
  }
  async wait(ms, ctx) {
    this.check(ctx)
    if (ctx.fast) return
    let remaining = ms
    while (remaining > 0 || this.state.status === 'paused') {
      const start = performance.now()
      await this.active(new Promise((resolve) => setTimeout(resolve, 40)), ctx)
      if (this.state.status !== 'paused') remaining -= performance.now() - start
    }
  }
  async gate(ctx) { while (this.state.status === 'paused') await this.wait(0, ctx); this.check(ctx) }
  async error(error, ctx) {
    this.check(ctx)
    this.patch({ toast: `API error: ${error.message}` })
    await this.wait(2000, ctx)
    this.patch({ toast: '' })
  }
  async refresh(ctx) {
    try {
      const data = await this.active(api.state(), ctx)
      await this.gate(ctx)
      const previous = new Map((this.state.data?.pos || []).flatMap((po) => po.lines).map((line) => [line.id, JSON.stringify(line)]))
      const changed = data.pos.flatMap((po) => po.lines).filter((line) => previous.has(line.id) && previous.get(line.id) !== JSON.stringify(line))
      this.patch({ data, flashes: { ...this.state.flashes, ...Object.fromEntries(changed.map((line) => [line.id, Date.now()])) } })
    } catch (error) { if (error.name === 'AbortError') throw error; await this.error(error, ctx) }
  }
  async init() {
    try {
      const [data, samples, health] = await Promise.all([api.demo('reset'), api.samples(), api.health()])
      if (!this.disposed) { this.samples = samples; this.patch({ data, health, status: 'ready' }) }
    } catch (error) { this.patch({ status: 'ready', toast: `API error: ${error.message}` }) }
  }
  start = () => { if (this.state.status !== 'ready') return; unlockAudio(); this.launch(0) }
  cancel() { this.context?.controller.abort(); stopAudio() }
  dispose() { this.disposed = true; this.cancel(); this.listeners.clear() }
  launch(index, options = {}) { this.run(index, options).catch((error) => { if (error.name !== 'AbortError') this.patch({ toast: `API error: ${error.message}`, status: 'waiting' }) }) }
  async run(index, { fast = false, from = 0 } = {}) {
    const ctx = { controller: new AbortController(), fast, index, runId: this.runId }
    this.context = ctx
    const chapter = chapters[index]
    if (!fast) this.patch({ chapterIndex: index, status: 'playing', title: false, callouts: [], chips: [], closing: false, caption: { text: chapter.caption, sub: chapter.sub } })
    for (let i = from; i < chapter.steps.length; i++) {
      this.cursor = i
      this.check(ctx)
      await this.gate(ctx)
      try { await this.step(chapter.steps[i], ctx) }
      catch (error) { if (error.name === 'AbortError') throw error; await this.error(error, ctx) }
    }
    this.cursor = chapter.steps.length
    this.check(ctx)
    this.patch({ status: index === chapters.length - 1 ? 'ended' : 'waiting', ...(index === chapters.length - 1 ? { auto: false } : {}) })
    this.snapshots.set(index, clone(this.state))
    if (!fast) await this.advanceWhenReady(ctx)
  }
  async advanceWhenReady(ctx) {
    if (ctx.index === chapters.length - 1) return
    await this.wait(AUTO_GAP_MS, ctx)
    if (this.state.auto && this.state.status !== 'paused') this.next()
  }
  next = async () => {
    if (this.state.navigating || ['loading', 'ready', 'ended'].includes(this.state.status)) return
    const index = this.state.chapterIndex
    const cursor = this.cursor
    this.cancel()
    this.patch({ navigating: true, status: 'playing' })
    try {
      if (!this.snapshots.has(index)) await this.run(index, { fast: true, from: cursor })
      else {
        this.context = { controller: new AbortController(), fast: true, index, runId: this.runId }
        this.patch({ ...clone(this.snapshots.get(index)), auto: this.state.auto, navigating: true })
      }
      const ctx = this.context
      if (!ctx || ctx.controller.signal.aborted || this.disposed) return
      await this.refresh(ctx)
      // Keep the completed visual state available for Back, including fresh PO data.
      this.snapshots.set(index, clone(this.state))
      const nextIndex = Math.min(index + 1, chapters.length - 1)
      this.patch({ navigating: false })
      if (this.snapshots.has(nextIndex)) this.restore(nextIndex)
      else this.launch(nextIndex)
    } catch (error) {
      if (error.name !== 'AbortError') this.patch({ toast: `API error: ${error.message}` })
    } finally { this.patch({ navigating: false }) }
  }
  restore(index) {
    const auto = this.state.auto
    this.cancel()
    this.cursor = chapters[index].steps.length
    this.context = { controller: new AbortController(), fast: false, index, runId: this.runId }
    this.patch({ ...clone(this.snapshots.get(index)), chapterIndex: index, status: index === 8 ? 'ended' : 'waiting', navigating: false, auto, toast: '' })
    this.advanceWhenReady(this.context).catch(() => {})
  }
  back = () => {
    if (this.state.navigating || this.state.chapterIndex === 0) return
    const index = this.state.chapterIndex - 1
    if (this.snapshots.has(index)) this.restore(index)
  }
  pause = () => {
    if (!['playing', 'waiting'].includes(this.state.status) || this.state.navigating) return
    this.beforePause = this.state.status
    this.patch({ status: 'paused' }); pauseAudio()
  }
  resume = () => { if (this.state.status === 'paused') { this.patch({ status: this.beforePause || 'playing' }); resumeAudio() } }
  setAuto = (auto) => {
    this.patch({ auto })
    if (auto && this.state.status === 'waiting' && !this.state.navigating) this.next()
  }
  restart = async () => {
    if (this.state.navigating || this.state.status === 'loading') return
    this.cancel()
    this.runId++
    this.patch({ navigating: true, status: 'loading' })
    // Let accepted writes settle before reset, so a late response cannot dirty a new run.
    await Promise.allSettled([...this.pendingWrites])
    this.turns.clear(); this.snapshots.clear(); this.liveOverrides.clear()
    this.patch({ ...empty(), status: 'loading', navigating: true })
    await this.init()
    this.patch({ navigating: false })
    this.start()
  }
  async play(message, ctx) {
    if (ctx.fast) return
    await this.gate(ctx)
    const key = message.audioKey || messageKey(message)
    await this.active(playUrl(message.audio_url, { key, text: message.transcript || message.text || '', speech_text: message.speech_text }), ctx)
    await this.gate(ctx)
  }
  startTurn(s, ctx) {
    if (this.turns.has(s.sample)) return this.turns.get(s.sample)
    const sample = this.samples.find((item) => item.id === s.sample)
    if (!sample) throw new Error(`Sample unavailable: ${s.sample}`)
    const override = this.liveOverrides.get(s.sample)
    const user = { id: `sample-${s.sample}`, audioKey: `sample-${s.sample}`, sender: 'user', kind: 'voice', chat_id: s.chat, transcript: override ? 'Listening to your voice note…' : sample.transcript, audio_url: override?.url || sampleUrl(sample), showTranscript: false, pending: true, target: `voice-${s.chat}`, bubbleTarget: `user-${s.chat}` }
    this.add(s.chat, user)
    const promise = api.voice(s.chat, override ? { blob: override.blob } : { sample }).then((response) => ({ response }), (error) => ({ error }))
    this.pendingWrites.add(promise)
    promise.finally(() => this.pendingWrites.delete(promise))
    const turn = { sample, user, promise, chat: s.chat, runId: ctx.runId }
    this.turns.set(s.sample, turn)
    return turn
  }
  async finishUser(turn, ctx) {
    await this.play(turn.user, ctx)
    const result = await this.active(turn.promise, ctx)
    await this.gate(ctx)
    if (result.error) { await this.error(result.error, ctx); this.add(turn.chat, { ...turn.user, pending: false, showTranscript: true }); return }
    turn.response = result.response
    // Stable local id keeps the waveform mounted while the transcript reveals.
    this.add(turn.chat, { ...turn.user, ...result.response.user_message, id: turn.user.id, audioKey: turn.user.audioKey, played: true, pending: false, showTranscript: true, target: `voice-${turn.chat}` })
    this.patch({ latency: result.response.latency_ms })
    await this.refresh(ctx)
  }
  async showReplies(turn, ctx) {
    if (!turn) throw new Error('This voice note has not been sent yet')
    const result = await this.active(turn.promise, ctx)
    await this.gate(ctx)
    if (result.error) return
    turn.response = result.response
    this.phone(turn.chat, { typing: false })
    for (const message of result.response.bot_messages.filter((m) => m.chat_id === turn.chat && m.kind !== 'pinned')) {
      await this.wait(350, ctx)
      this.add(turn.chat, message)
      if (turn.sample.id.startsWith('04d_store_received')) this.receiptCaption()
      await this.play(message, ctx)
    }
    await this.refresh(ctx)
  }
  receiptCaption(onBoard = false) {
    const line = this.state.data?.pos.find((po) => po.po_number === 448)?.lines.find((line) => line.status === 'received')
    if (!line) return
    const short = line.short_qty > 0
    this.patch({ caption: {
      text: `${formatNumber(line.received_qty)} received. ${short ? `The ${onBoard ? 'board' : 'bot'} catches ${formatNumber(line.short_qty)} short.` : 'The receipt is recorded.'}`,
      sub: short ? `Gate par ginti hui. ${formatNumber(line.short_qty)} nut kam hain.` : 'Gate par ginti hui. Receipt save ho gayi.',
    } })
  }
  // A live recording replaces the next expected sample, then enters the same turn pipeline.
  live = async (blob) => {
    const chapter = chapters[this.state.chapterIndex]
    if (!chapter.sample || this.state.health?.demo_mode || this.state.navigating) return
    this.cancel()
    // A new spoken update needs a human review; never auto-send the scripted haan.
    this.patch({ auto: false })
    this.snapshots.delete(this.state.chapterIndex)
    const url = URL.createObjectURL(blob)
    this.liveOverrides.set(chapter.sample, { blob, url })
    // If a sample has already played, record an additional real turn rather than reuse it.
    const liveId = `${chapter.sample}-live-${Date.now()}`
    this.liveOverrides.set(liveId, { blob, url })
    this.samples.push({ ...this.samples.find((s) => s.id === chapter.sample), id: liveId })
    this.patch({ status: 'playing', navigating: true })
    const ctx = { controller: new AbortController(), fast: false, index: this.state.chapterIndex, runId: this.runId }
    this.context = ctx
    try {
      await this.active(Promise.allSettled([...this.pendingWrites]), ctx)
      this.phone(chapter.chat, { recording: false, typing: false, headerStatus: 'online' })
      const turn = this.startTurn({ sample: liveId, chat: chapter.chat }, ctx)
      await this.finishUser(turn, ctx)
      const deferred = chapter.steps.some((s) => s.type === 'send' && s.sample === chapter.sample && s.defer)
      if (!deferred) await this.showReplies(turn, ctx)
      this.turns.set(chapter.sample, turn)
      // Continue after this chapter's normal sample, including its board/callout steps.
      const sendIndex = chapter.steps.findIndex((s) => s.type === 'send' && s.sample === chapter.sample)
      const from = chapter.steps[sendIndex + 1]?.type === 'playSample' ? sendIndex + 2 : sendIndex + 1
      this.patch({ navigating: false })
      this.launch(ctx.index, { from })
    } catch (error) { if (error.name !== 'AbortError') this.patch({ toast: `API error: ${error.message}`, status: 'waiting' }) }
    finally { URL.revokeObjectURL(url); this.patch({ navigating: false }) }
  }
  async step(s, ctx) {
    switch (s.type) {
      case 'wait': return this.wait(s.ms, ctx)
      case 'show': {
        const visible = Object.entries(this.state.phones).filter(([id, p]) => p.visible && id !== s.phone)
        if (s.side === 'solo') visible.forEach(([id]) => this.phone(id, { visible: false }))
        else if (visible.length) this.phone(visible[0][0], { side: s.side === 'right' ? 'left' : 'right' })
        this.phone(s.phone, { visible: true, side: s.side || 'solo', screen: s.screen || 'chat' }); return
      }
      case 'hide': this.phone(s.panel, { visible: false }); return
      case 'board': this.patch({ board: { ...this.state.board, ...s } }); return this.refresh(ctx)
      case 'bubble': this.add(s.phone, s.message); return
      case 'caption': this.patch({ caption: { text: s.text, sub: s.sub } }); return
      case 'receiptCaption': this.receiptCaption(s.board); return
      case 'title': this.patch({ title: true, callouts: [] }); return
      case 'close': this.patch({ closing: true }); return
      case 'typing': this.phone(s.phone, { typing: s.on, headerStatus: s.on ? s.status || 'typing…' : 'online' }); return
      case 'chips': this.patch({ chips: s.items.map((text, i) => ({ text, id: `${ctx.index}-${i}`, from: s.from })) }); return
      case 'callout': {
        const short = this.state.data?.pos.find((po) => po.po_number === 448)?.lines.find((line) => line.short_qty > 0)?.short_qty
        this.patch({ callouts: [...(s.keep ? this.state.callouts.slice(-1) : []), { ...s, text: s.text.replace('{latency}', this.state.latency ?? '…').replace('{short}', short == null ? '…' : formatNumber(short)), id: `${ctx.index}-${s.target}` }] }); return
      }
      case 'inbox': {
        const inbox = this.state.inbox.map((chat) => ['purchase', 'sharma'].includes(chat.id) ? { ...chat, unread: s.count } : chat)
        const row = inbox.find((c) => c.id === s.move)
        this.patch({ inbox: [inbox[0], row, ...inbox.slice(1).filter((c) => c.id !== s.move)] }); return
      }
      case 'send': {
        if (!this.turns.has(s.sample)) {
          this.phone(s.chat, { recording: true, headerStatus: 'recording audio…' })
          await this.wait(1200, ctx)
          this.phone(s.chat, { recording: false, headerStatus: 'online' })
        }
        const turn = this.startTurn(s, ctx)
        if (!s.defer) {
          await this.finishUser(turn, ctx)
          this.phone(s.chat, { typing: true, headerStatus: 'typing…' })
          await this.wait(500, ctx)
          await this.showReplies(turn, ctx)
          this.phone(s.chat, { typing: false, headerStatus: 'online' })
        }
        return
      }
      case 'playSample': { const turn = this.turns.get(s.sample); if (turn) await this.finishUser(turn, ctx); return }
      case 'replies': return this.showReplies(this.turns.get(s.sample), ctx)
      case 'arrivals': {
        const data = this.state.data
        if (!data) return
        const limit = new Date(`${data.demo_today}T12:00:00Z`); limit.setUTCDate(limit.getUTCDate() + 2)
        const rows = data.pos.flatMap((po) => po.lines.filter((line) => line.status !== 'received' && (line.dispatch_date || line.due_date) <= limit.toISOString().slice(0, 10)).map((line) => ({ po, line })))
        this.add(s.phone, { id: 'arrivals', sender: 'bot', kind: 'arrivals', rows, today: data.demo_today, bubbleTarget: 'arrivals' }); return
      }
      case 'managerAlert': {
        const messages = await this.active(api.messages('manager'), ctx)
        await this.gate(ctx)
        const message = messages.filter((m) => m.kind === 'alert' && /line\s*2/i.test(m.text)).at(-1)
        if (!message) throw new Error('Purchase manager alert has not arrived')
        this.add('manager', { ...message, bubbleTarget: 'manager-alert' })
        this.patch({ caption: { text: 'The manager hears the delay. Line 2 is at risk.', sub: 'Monday ko line ruk sakti hai. Manager ko alert mil gaya.' } })
        await this.play(message, ctx)
        return
      }
      case 'summary': this.phone('manager', { expanded: s.expanded }); return this.refresh(ctx)
      case 'reset': { const data = await this.active(api.demo('reset'), ctx); this.patch({ data }); return }
      case 'tomorrow': { const data = await this.active(api.demo('simulate-tomorrow'), ctx); this.patch({ data }); return }
      default: throw new Error(`Unknown story step: ${s.type}`)
    }
  }
}
