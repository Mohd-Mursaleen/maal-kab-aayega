import { useEffect, useRef, useState } from 'react'
import StoryPhone from './story/StoryPhone.jsx'
import { useStageScale } from './story/Story.jsx'
import { readThread, sendDemoBill, sendToThread } from './freePlayThread.js'
import { api } from './story/api.js'
import { clipUrl, readSamples } from './story/timeline.js'

const supported = ['owner', 'gupta', 'sharma', 'patel', 'store']
const note = 'Mic needs GROQ_API_KEY. Using a sample clip.'
const resetNotice = 'Start a new Bihar scenario? This replaces the local chat and purchase-order history.'
const stopTracks = stream => stream?.getTracks().forEach(track => track.stop())

export default function FreePlay({ v6 = false }) {
  const [s, set] = useState({ free: true, screen: 'chat', chat: 'owner', messages: {}, cards: [], draft: '' })
  const patch = values => set(prev => ({ ...prev, ...values }))
  const generation = useRef(0), recording = useRef(null), sending = useRef(false)
  const savedNotes = useRef(new Map())
  const scale = Math.min(1, useStageScale(418, 920))
  const v6Active = s.snapshot?.scenario === 'v6'
  const canCompose = !s.busy && (v6 ? v6Active && !s.loading && s.snapshot.chats.some(chat => chat.id === s.chat) : supported.includes(s.chat))

  function clearSavedNotes() {
    for (const note of savedNotes.current.values()) if (note.audio_url?.startsWith('blob:')) URL.revokeObjectURL(note.audio_url)
    savedNotes.current.clear()
  }
  function finishRecording(send = false) {
    const take = recording.current
    if (!take) return
    recording.current = null
    clearInterval(take.timer)
    take.send = send
    if (take.recorder?.state === 'recording') {
      if (send) { sending.current = true; patch({ busy: true }) }
      take.recorder.stop()
    }
    stopTracks(take.stream)
    patch({ micHeld: false, micSeconds: 0 })
  }
  function updateThread(tag, chat, { messages, ...values }) {
    if (tag !== generation.current) return
    set(prev => ({ ...prev, ...values, messages: messages ? { ...prev.messages, [chat]: messages.map(message => {
      const note = savedNotes.current.get(message.id)
      return note && note.created_at === message.created_at ? { ...message, ...note } : message
    }) } : prev.messages }))
  }
  async function reloadThread(chat, tag = ++generation.current) {
    patch({ error: '', reload: false })
    updateThread(tag, chat, await readThread(chat))
  }
  async function reloadScenario(screen, chat, tag = ++generation.current) {
    patch({ loading: true, error: '', reload: false })
    try {
      const snapshot = await api.state()
      if (tag !== generation.current) return
      patch({ snapshot })
      if (screen === 'chat' && snapshot.scenario === 'v6') await reloadThread(chat, tag)
    } catch (error) {
      if (tag === generation.current) patch({ error: error.message, reload: true })
    } finally {
      if (tag === generation.current) patch({ loading: false })
    }
  }
  function navigate(screen, chat = s.chat) {
    if (v6 && sending.current) return
    const tag = ++generation.current
    finishRecording()
    sending.current = false
    patch({ screen, chat, query: 'kal', draft: '', sampleNote: '', samplePicker: false, error: '', reload: false, busy: false })
    if (v6) reloadScenario(screen, chat, tag)
    else if (screen === 'chat' && supported.includes(chat)) reloadThread(chat, tag)
  }
  useEffect(() => {
    let active = true
    readSamples().then(entries => {
      if (active) patch({ sampleUrls: Object.fromEntries(entries.map(e => [e.id, clipUrl(e.file, true)])) })
    })
    navigate('chat', 'owner')
    return () => {
      active = false
      generation.current++
      finishRecording()
      clearSavedNotes()
    }
  }, [])
  async function startV6() {
    if (sending.current || s.loading || !window.confirm(resetNotice)) return
    const tag = ++generation.current
    finishRecording()
    sending.current = true
    patch({ busy: true, error: '', reload: false, samplePicker: false, sampleNote: '' })
    try {
      const snapshot = await api.reset('v6')
      if (tag !== generation.current) return
      clearSavedNotes()
      patch({ snapshot, screen: 'chat', chat: 'owner', draft: '', messages: {} })
      await reloadThread('owner', tag)
    } catch (error) {
      if (tag === generation.current) patch({ error: error.message })
    } finally {
      if (tag === generation.current) { sending.current = false; patch({ busy: false }) }
    }
  }
  async function sendTurn(send, values) {
    if (sending.current || !canCompose) return
    const tag = ++generation.current
    sending.current = true
    patch({ ...values, busy: true, error: '', reload: false })
    updateThread(tag, s.chat, await send(s.chat))
    if (tag === generation.current) { sending.current = false; patch({ busy: false }) }
  }
  function sendText() {
    if (s.draft.trim()) sendTurn(chat => sendToThread(chat, s.draft), { draft: '' })
  }
  async function sendVoice(payload, tag = ++generation.current) {
    sending.current = true
    patch({ busy: true, samplePicker: false, sampleNote: '', error: '', reload: false })
    try {
      const result = await api.voice('owner', payload)
      if (tag !== generation.current) return
      if (result.source === 'no_key') {
        if (v6) {
          patch({ samplePicker: true, sampleNote: 'Live transcription is unavailable. Your recording wasn’t saved. Choose a prerecorded sample or type a message.' })
        } else {
          const seen = sessionStorage.getItem('mka-mic-no-key')
          sessionStorage.setItem('mka-mic-no-key', '1')
          patch({ samplePicker: true, sampleNote: seen ? '' : note })
        }
        return
      }
      const message = { ...result.message, transcript: result.message.transcript || result.transcript }
      if (!message.audio_url && payload.audio) message.audio_url = URL.createObjectURL(payload.audio)
      if (payload.sample_id) message.meta = { ...message.meta, sample_id: payload.sample_id }
      savedNotes.current.set(message.id, message)
      set(prev => {
        const thread = new Map((prev.messages.owner || []).map(m => [m.id, m]))
        for (const m of [message, ...(result.owner_messages || [])]) thread.set(m.id, m)
        return { ...prev, messages: { ...prev.messages, owner: [...thread.values()] } }
      })
      const thread = await readThread('owner')
      if (thread.reload) thread.error = 'Voice note sent. ' + thread.error
      updateThread(tag, 'owner', thread)
    } catch (error) {
      if (tag === generation.current) {
        if (v6 && payload.audio) patch({ samplePicker: true, sampleNote: 'Couldn’t send the recording. Try again or choose a prerecorded sample.' })
        else patch({ error: error.message })
      }
    } finally {
      if (tag === generation.current) { sending.current = false; patch({ busy: false }) }
    }
  }
  async function startRecording() {
    if (recording.current || sending.current || s.samplePicker || !canCompose) return
    if (!v6 && sessionStorage.getItem('mka-mic-no-key')) { patch({ samplePicker: true }); return }
    const take = { tag: ++generation.current }
    recording.current = take
    try {
      if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) throw new Error('Microphone unavailable')
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      if (recording.current !== take) { stopTracks(stream); return }
      take.stream = stream
      const recorder = take.recorder = new MediaRecorder(stream)
      const chunks = []
      recorder.ondataavailable = e => { if (e.data.size) chunks.push(e.data) }
      recorder.onstop = () => {
        if (take.send && take.tag === generation.current)
          sendVoice({ audio: new Blob(chunks, { type: recorder.mimeType || chunks[0]?.type }) }, take.tag)
      }
      recorder.onerror = () => {
        if (recording.current === take) {
          finishRecording()
          const message = 'Recording interrupted. Choose a sample or try again.'
          patch(v6 ? { sampleNote: message, samplePicker: true } : { error: message, samplePicker: true })
        }
      }
      recorder.start()
      patch({ micHeld: true, micSeconds: 0, error: '' })
      const start = performance.now()
      take.timer = setInterval(() => patch({ micSeconds: (performance.now() - start) / 1000 }), 100)
    } catch (error) {
      if (recording.current === take) {
        finishRecording()
        patch(v6 ? { sampleNote: 'Microphone unavailable. Check browser permissions, choose a prerecorded sample, or type a message.', samplePicker: true }
          : { error: error.message, samplePicker: true })
      }
    }
  }
  const phone = <StoryPhone state={v6 ? { ...s, v6, chats: s.snapshot?.chats, demoToday: s.snapshot?.demo_today } : s}
    actions={{ openChat: chat => navigate('chat', chat), back: () => navigate('list'), search: () => navigate('search'),
      composer: { interactive: canCompose, onDraft: draft => patch({ draft }), onSend: sendText,
        onHold: startRecording, onLift: () => finishRecording(true), onCancel: () => finishRecording(),
        onSample: sample_id => { if (!sending.current && canCompose) sendVoice({ sample_id }) },
        onDismiss: () => patch({ samplePicker: false, sampleNote: '' }),
        onChooseSample: v6 && s.chat === 'owner' ? () => {
          finishRecording()
          patch({ samplePicker: true, sampleNote: '' })
        } : undefined,
        onSendBill: v6 && s.chat === 'gupta' ? () => sendTurn(sendDemoBill) : undefined } }}/>
  const problem = s.error && <p className={v6 && !v6Active ? undefined : 'free-error'} role="alert">{s.error} {s.reload && <button onClick={() => v6 ? reloadScenario(s.screen, s.chat) : reloadThread(s.chat)}>{v6 ? 'Retry loading' : 'Reload thread'}</button>}</p>
  if (v6) return <main className="munshi-play">
    <header className="munshi-play-bar">
      <a href="/" aria-label="Munshi home">Munshi</a>
      {v6Active && <button disabled={s.busy || s.loading} onClick={startV6}>Start a new v6 scenario</button>}
    </header>
    {v6Active ? <div className="munshi-device">{phone}{problem}</div> : <section className="munshi-start">
      <h1>Bihar cupboard workshop</h1>
      {s.snapshot ? <>
        <p>The local server has the legacy Pune scenario. Starting Bihar replaces its chat and purchase-order history.</p>
        <button className="munshi-primary" disabled={s.busy || s.loading} onClick={startV6}>Start a new v6 scenario</button>
      </> : !s.error && <p role="status">Loading the local demo…</p>}
      {problem}
    </section>}
  </main>
  return <main className="free-play"><div className="free-phone" style={{ transform: 'translate(-50%, -50%) scale(' + scale + ')' }}>
    {phone}{problem}
  </div><a href="/story" className="back-story">← Story</a></main>
}
