import { useCallback, useEffect, useRef, useState } from 'react'
import { api, dayLabel, messageKey, sampleUrl } from './api.js'
import { playAudio, stopAudio } from './audio.js'
import Icon from './Icons.jsx'
import Phone from './Chat.jsx'
import POBoard from './POBoard.jsx'

export default function App() {
  const [state, setState] = useState(null)
  const [messages, setMessages] = useState({})
  const [samples, setSamples] = useState([])
  const [samplesError, setSamplesError] = useState(false)
  const [open, setOpen] = useState({ supplier: null, factory: null })
  const [mobileTab, setMobileTab] = useState('supplier')
  const [pending, setPending] = useState({})
  const [optimistic, setOptimistic] = useState({})
  const [notices, setNotices] = useState({})
  const [latencies, setLatencies] = useState({})
  const [flashes, setFlashes] = useState({})
  const [connectionError, setConnectionError] = useState('')
  const [demoAction, setDemoAction] = useState(null)
  const [recordingOwner, setRecordingOwner] = useState(null)
  const [toast, setToast] = useState('')
  const snapshot = useRef(null)
  const selected = useRef(open)
  const sending = useRef(new Set())
  const initialized = useRef(new Set())
  const seen = useRef(new Set())
  const played = useRef(new Set())
  const interacted = useRef(false)
  const pollBusy = useRef(false)
  const refreshQueued = useRef(false)
  const epoch = useRef(0)
  const localSequence = useRef(0)
  selected.current = open

  const applyState = useCallback((next) => {
    const previous = snapshot.current
    if (previous) {
      const oldLines = new Map(previous.pos.flatMap((po) => po.lines).map((line) => [line.id, JSON.stringify(line)]))
      const changed = next.pos.flatMap((po) => po.lines).filter((line) => oldLines.get(line.id) !== JSON.stringify(line))
      if (changed.length) setFlashes((current) => ({ ...current, ...Object.fromEntries(changed.map((line) => [line.id, Date.now()])) }))
    }
    snapshot.current = next
    setState(next)
  }, [])

  const autoplay = useCallback((message) => {
    if (!interacted.current || !message || played.current.has(messageKey(message))) return
    played.current.add(messageKey(message))
    playAudio({ key: messageKey(message), url: message.audio_url, text: message.text, fallback: true }, { autoplay: true })
  }, [])

  const refresh = useCallback(async () => {
    if (pollBusy.current) {
      refreshQueued.current = true
      return
    }
    pollBusy.current = true
    const version = epoch.current
    const chatIds = [...new Set(Object.values(selected.current).filter(Boolean))].filter((id) => !sending.current.has(id))
    try {
      const results = await Promise.allSettled([api.state(), ...chatIds.map((id) => api.messages(id))])
      if (epoch.current !== version) return
      if (results[0].status === 'fulfilled') {
        applyState(results[0].value)
        setConnectionError(results.some((result) => result.status === 'rejected') ? 'Chat refresh nahi hua. Dobara connect ho raha hai…' : '')
      } else setConnectionError('Backend se connection nahi ho paaya. Dobara connect ho raha hai…')
      const updates = {}
      const newBots = []
      for (let index = 0; index < chatIds.length; index += 1) {
        const result = results[index + 1]
        const id = chatIds[index]
        if (result.status !== 'fulfilled' || sending.current.has(id)) continue
        updates[id] = result.value
        for (const message of result.value) {
          const key = messageKey(message)
          if (initialized.current.has(id) && !seen.current.has(key) && message.sender === 'bot' && !['pinned', 'system'].includes(message.kind)) newBots.push(message)
          seen.current.add(key)
        }
        initialized.current.add(id)
      }
      if (Object.keys(updates).length) setMessages((current) => ({ ...current, ...updates }))
      if (newBots.length) autoplay(newBots.sort((a, b) => a.id - b.id).at(-1))
    } finally {
      pollBusy.current = false
      if (refreshQueued.current) {
        refreshQueued.current = false
        refresh()
      }
    }
  }, [applyState, autoplay])

  const loadSamples = useCallback(() => {
    setSamplesError(false)
    api.samples().then(setSamples).catch(() => setSamplesError(true))
  }, [])

  useEffect(() => {
    refresh()
    loadSamples()
    const interval = setInterval(() => {
      refresh()
      setFlashes((current) => {
        const next = Object.fromEntries(Object.entries(current).filter(([, timestamp]) => Date.now() - timestamp < 3500))
        return Object.keys(next).length === Object.keys(current).length ? current : next
      })
    }, 2000)
    return () => { clearInterval(interval); stopAudio() }
  }, [refresh, loadSamples])

  useEffect(() => { refresh() }, [open, refresh])
  useEffect(() => {
    if (!toast) return
    const timeout = setTimeout(() => setToast(''), 3300)
    return () => clearTimeout(timeout)
  }, [toast])

  function notice(chatId, text) {
    const message = { id: `local-${++localSequence.current}`, chat_id: chatId, created_at: new Date().toISOString(), kind: 'system', sender: 'bot', text }
    setNotices((current) => ({ ...current, [chatId]: [...(current[chatId] || []), message] }))
  }

  async function send(chatId, payload) {
    if (sending.current.has(chatId) || demoAction) return
    sending.current.add(chatId)
    epoch.current += 1
    setPending((current) => ({ ...current, [chatId]: true }))
    const localUrl = payload.blob ? URL.createObjectURL(payload.blob) : null
    const user = {
      id: `sending-${++localSequence.current}`, chat_id: chatId, sender: 'user', kind: payload.text ? 'text' : 'voice',
      text: payload.sample?.transcript || payload.text || 'Voice note bhej rahe hain…', transcript: payload.sample?.transcript ?? payload.text,
      audio_url: payload.sample ? sampleUrl(payload.sample) : localUrl, created_at: new Date().toISOString(),
    }
    setOptimistic((current) => ({ ...current, [chatId]: user }))
    try {
      const response = payload.text ? await api.text(chatId, payload.text) : await api.voice(chatId, payload)
      const received = [response.user_message, ...response.bot_messages]
      received.forEach((message) => seen.current.add(messageKey(message)))
      setMessages((current) => {
        const next = { ...current }
        for (const message of received) {
          next[message.chat_id] = [...(next[message.chat_id] || []).filter((old) => messageKey(old) !== messageKey(message)), message].sort((a, b) => a.id - b.id)
        }
        return next
      })
      setLatencies((current) => ({ ...current, ...Object.fromEntries(response.bot_messages.map((message) => [messageKey(message), response.latency_ms])) }))
      if (response.pos_changed?.length) {
        const lines = (snapshot.current?.pos || []).filter((po) => response.pos_changed.includes(po.po_number)).flatMap((po) => po.lines)
        setFlashes((current) => ({ ...current, ...Object.fromEntries(lines.map((line) => [line.id, Date.now()])) }))
      }
      autoplay(response.bot_messages.filter((message) => message.chat_id === chatId && !['pinned', 'system'].includes(message.kind)).at(-1))
    } catch (error) {
      notice(chatId, /demo mode/i.test(error.message) ? 'Demo mode: live audio needs GROQ_API_KEY. Sample clip bhejein.' : `Bheja nahi gaya: ${error.message}`)
    } finally {
      sending.current.delete(chatId)
      epoch.current += 1
      setPending((current) => ({ ...current, [chatId]: false }))
      setOptimistic((current) => ({ ...current, [chatId]: null }))
      if (localUrl) URL.revokeObjectURL(localUrl)
      refresh()
    }
  }

  async function runDemo(action) {
    if (demoAction || sending.current.size || recordingOwner) return
    setDemoAction(action)
    epoch.current += 1
    stopAudio(true)
    try {
      const next = await api.demo(action)
      if (action === 'reset') {
        snapshot.current = null
        setMessages({})
        setNotices({})
        setLatencies({})
        setFlashes({})
        initialized.current.clear()
        seen.current.clear()
        played.current.clear()
      }
      applyState(next)
      setToast(action === 'reset' ? 'Demo reset' : `Aaj: ${dayLabel(next.demo_today)}`)
    } catch (error) {
      setToast(`Demo update nahi hua: ${error.message}`)
    } finally {
      epoch.current += 1
      setDemoAction(null)
      refresh()
    }
  }

  const chatMessages = (id) => [...(messages[id] || []), ...(notices[id] || []), ...(optimistic[id] ? [optimistic[id]] : [])].sort((a, b) => Date.parse(a.created_at) - Date.parse(b.created_at) || (Number(a.id) || Infinity) - (Number(b.id) || Infinity))
  const toolbarBusy = !!demoAction || Object.values(pending).some(Boolean) || !!recordingOwner
  const phoneProps = (group) => {
    const id = open[group]
    return {
      chats: (state?.chats || []).filter((chat) => group === 'supplier' ? chat.kind === 'supplier' : chat.kind !== 'supplier'),
      openId: id, onOpen: (nextId) => setOpen((current) => ({ ...current, [group]: nextId })),
      messages: chatMessages(id), latency: latencies, pinned: state?.pinned,
      busy: !!pending[id] || !!demoAction, loading: !state,
      demoMode: state?.demo_mode, samples: samples.filter((sample) => sample.chat_id === id), samplesError, onRetrySamples: loadSamples,
      onSend: (payload) => send(id, payload), onNotice: (text) => notice(id, text),
      recordingElsewhere: !!recordingOwner && recordingOwner !== id,
      onRecording: (chatId, active) => setRecordingOwner((current) => active ? chatId : current === chatId ? null : current),
    }
  }

  return <main className={`presenter active-${mobileTab}`} onPointerDownCapture={() => { interacted.current = true }} onKeyDownCapture={() => { interacted.current = true }}>
    <header className="stage-header"><div className="brand"><span className="brand-mark"><Icon name="mic" size={25} /></span><div><h1>Maal Kab Aayega</h1><p>Har voice note ka hisaab.</p></div></div><div className="stage-controls"><div className="demo-context"><span className="demo-date">Aaj: {dayLabel(state?.demo_today)}</span>{state && <span className={`mode-pill ${state.demo_mode ? 'mode-demo' : 'mode-live'}`}><i />{state.demo_mode ? 'demo mode (no API key)' : 'live: Whisper + LLM'}</span>}</div><div className="demo-buttons"><button aria-label="Reset demo" disabled={toolbarBusy} onClick={() => runDemo('reset')}><Icon name="reset" size={16} />{demoAction === 'reset' ? 'Resetting…' : 'Reset demo'}</button><button aria-label="Simulate tomorrow" disabled={toolbarBusy} onClick={() => runDemo('simulate-tomorrow')}><Icon name="calendar" size={16} />{demoAction === 'simulate-tomorrow' ? 'Updating…' : 'Simulate tomorrow'}</button></div></div></header>
    {connectionError && <div className="connection-error" role="status"><span className="spinner" />{connectionError}</div>}
    <nav className="mobile-tabs" aria-label="Demo panels">{[['supplier', 'Supplier'], ['factory', 'Factory'], ['board', 'PO board']].map(([tab, label]) => <button key={tab} aria-label={`Show ${label}`} aria-current={mobileTab === tab ? 'page' : undefined} className={mobileTab === tab ? 'selected' : ''} onClick={() => setMobileTab(tab)}>{label}</button>)}</nav>
    <div className="stage-panels"><Phone title="Supplier phone" description="Supplier bolta hai." {...phoneProps('supplier')} /><Phone title="Factory phone" description="Factory ko pata chalta hai." factory {...phoneProps('factory')} /><POBoard pos={state?.pos || []} today={state?.demo_today} flashes={flashes} loading={!state} /></div>
    <footer className="stage-footer"><span>{state?.factory || 'Shree Auto Components, Pune'}</span><span>Voice note → confirmation → PO update</span></footer>
    {toast && <div className="toast" role="status"><Icon name="check" size={18} />{toast}</div>}
  </main>
}
