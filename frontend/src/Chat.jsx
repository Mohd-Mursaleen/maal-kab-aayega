import { useEffect, useRef, useState } from 'react'
import Icon from './Icons.jsx'
import { messageKey, sampleUrl } from './api.js'
import { playAudio, stopAudio, useAudio } from './audio.js'
import { clockTime, useRecorder } from './useRecorder.js'

export function Avatar({ chat, small = false }) {
  const initials = chat?.id === 'store' ? null : (chat?.name || '').split(' ').slice(0, 2).map((word) => word[0]).join('')
  return <span className={`avatar avatar-${chat?.id || 'store'} ${small ? 'avatar-small' : ''}`} aria-hidden="true">{initials || <Icon name="mic" size={24} />}</span>
}

function VoiceNote({ message, preview = false }) {
  const playback = useAudio()
  const key = preview ? `preview:${message.id}` : messageKey(message)
  const active = playback.key === key
  const playing = active && playback.playing
  const missing = message.audio_url && playback.missing.includes(message.audio_url)
  const text = message.transcript || message.text || ''
  const fallback = message.sender === 'bot'
  const duration = active ? playback.duration : Math.max(2, text.split(/\s+/).length / 2.5)
  const progress = active ? playback.progress : 0
  return <div className={`voice-note ${preview ? 'voice-preview' : ''}`}>
    <button className="voice-play icon-button" aria-label={`${playing ? 'Pause' : 'Play'} ${preview ? 'sample preview' : 'voice note'}`} disabled={!fallback && (!message.audio_url || missing)} onClick={() => playAudio({ key, url: message.audio_url, text, fallback })}>
      <Icon name={playing ? 'pause' : 'play'} size={22} />
    </button>
    {!preview && <div className="voice-track">
      <div className="waveform" aria-hidden="true">{Array.from({ length: 34 }, (_, index) => <i key={index} className={index / 34 <= progress ? 'played' : ''} style={{ height: `${5 + ((index * 17 + text.length * 3) % 22)}px` }} />)}</div>
      <div className="voice-duration"><span>{clockTime(playing ? duration * progress : duration)}</span><span>{fallback ? 'Hindi voice' : 'Voice note'}</span></div>
    </div>}
    {(missing || (!fallback && !message.audio_url)) && <span className="clip-missing">clip missing</span>}
    {active && playback.error && <span className="clip-missing">{playback.error}</span>}
  </div>
}

function MessageBubble({ message, latency }) {
  let meta = {}
  try { meta = JSON.parse(message.meta_json || '{}') } catch { /* Older messages may lack metadata. */ }
  if (message.kind === 'system') return <div className="system-message" role="status">{message.text}</div>
  const outgoing = message.sender === 'user'
  const voice = message.kind === 'voice' || (!outgoing && !['system', 'pinned'].includes(message.kind))
  const text = outgoing ? message.transcript ?? message.text : message.text
  const time = new Date(message.created_at).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })
  return <article className={`message ${outgoing ? 'outgoing' : 'incoming'} ${message.kind === 'alert' ? 'alert-message' : ''}`} aria-label={`${outgoing ? 'You' : 'Bot'}: ${text || 'Voice note'}`}>
    {meta.forwarded_from && <div className="forwarded-label"><Icon name="forward" size={13} />Forwarded</div>}
    {message.kind === 'alert' && <div className="alert-label"><Icon name="alert" size={13} />ALERT</div>}
    {voice && <VoiceNote message={message} />}
    <p className={voice ? 'transcript' : 'message-text'}>{text || 'Awaaz saaf nahi aayi.'}</p>
    <div className="message-footer">{latency != null && !outgoing && <span className="latency">{latency} ms</span>}<time dateTime={message.created_at}>{time}</time>{outgoing && <Icon name="check" size={16} />}</div>
  </article>
}

function PinnedSummary({ pinned }) {
  const [expanded, setExpanded] = useState(false)
  if (!pinned) return null
  return <div className={`pinned-summary ${expanded ? 'is-expanded' : ''}`}>
    <button className="pinned-toggle" onClick={() => setExpanded(!expanded)} aria-label={expanded ? 'Collapse pinned summary' : 'Expand pinned summary'} aria-expanded={expanded}>
      <Icon name="pin" size={19} /><span><strong>Pinned · Aaj ka hisaab</strong><span>{pinned.text?.split('\n')[1] || 'Daily PO summary'}</span></span><Icon name="down" size={17} />
    </button>
    {expanded && <p>{pinned.text}</p>}
  </div>
}

function SamplesSheet({ samples, onClose, onSend, busy, error, onRetry }) {
  const sheet = useRef(null)
  useEffect(() => {
    const previous = document.activeElement
    const first = sheet.current?.querySelector('button')
    first?.focus()
    const onKey = (event) => {
      if (event.key === 'Escape') onClose()
      if (event.key !== 'Tab') return
      const buttons = Array.from(sheet.current?.querySelectorAll('button:not(:disabled)') || [])
      if (!buttons.length) return
      if (event.shiftKey && document.activeElement === buttons[0]) {
        event.preventDefault()
        buttons.at(-1).focus()
      } else if (!event.shiftKey && document.activeElement === buttons.at(-1)) {
        event.preventDefault()
        buttons[0].focus()
      }
    }
    document.addEventListener('keydown', onKey)
    return () => { document.removeEventListener('keydown', onKey); previous?.focus() }
  }, [onClose])
  const sorted = [...samples].sort((a, b) => (Number(a.step) || 999) - (Number(b.step) || 999) || a.id.localeCompare(b.id))
  return <div className="sheet-layer">
    <button className="sheet-scrim" aria-label="Close samples" onClick={onClose} tabIndex={-1} />
    <section ref={sheet} className="samples-sheet" role="dialog" aria-modal="true" aria-label="Sample voice clips">
      <div className="sheet-handle" />
      <header className="sheet-header"><div><h3>Sample voice clips</h3><p>Ek clip bhejein. Bot khud samajh lega.</p></div><button className="icon-button" aria-label="Close samples" onClick={onClose}><Icon name="close" /></button></header>
      <div className="sample-list">
        {error ? <div className="empty-note">Samples load nahi hue. <button aria-label="Reload sample clips" onClick={onRetry}>Try again</button></div> : !sorted.length && <p className="empty-note">Is chat ke liye sample nahi hai. Mic se poochiye.</p>}
        {sorted.map((sample) => <article className="sample-row" key={sample.id}>
          <div className="sample-title"><span className={`step-badge ${sample.step === 'extra' ? 'step-extra' : ''}`}>{sample.step === 'extra' ? '+' : sample.step}</span><strong>{sample.label}</strong></div>
          <p>{sample.transcript || '(Unclear audio · retry ka demo)'}</p>
          <div className="sample-actions"><VoiceNote preview message={{ ...sample, sender: 'user', audio_url: sampleUrl(sample), text: sample.transcript }} /><button className="sample-send" disabled={busy} aria-label={`Send sample: ${sample.label}`} onClick={() => { stopAudio(); onSend({ sample }); onClose() }}>Send <Icon name="send" size={14} /></button></div>
        </article>)}
      </div>
      <footer className="sheet-footer">MP3 missing ho toh bhi transcript bhej sakte hain.</footer>
    </section>
  </div>
}

function Composer({ chatId, samples, demoMode, onSend, onNotice, busy, recordingElsewhere, onRecording, samplesError, onRetrySamples }) {
  const [showSamples, setShowSamples] = useState(false)
  const [typing, setTyping] = useState(false)
  const [text, setText] = useState('')
  const mouseHold = useRef(false)
  const pointerType = useRef(null)
  const recorder = useRecorder({ onRecorded: (blob) => onSend({ blob }), onNotice, onBusy: (active) => onRecording(chatId, active) })
  const recording = recorder.phase !== 'idle'
  const disabled = busy || recordingElsewhere
  const closeSheet = useRef(() => setShowSamples(false)).current

  const begin = () => { stopAudio(); recorder.start() }
  const finishMouse = () => {
    if (!mouseHold.current) return
    mouseHold.current = false
    recorder.stop()
  }
  return <>
    <div className="composer-area">
      {recorder.micError && <div className="mic-error" role="alert">Mic permission chahiye. Browser ke address bar me mic allow karein, ya niche sample clip bhejein.</div>}
      {demoMode && !recording && <div className="demo-hint">Demo mode · <button aria-label="Choose a demo sample clip" onClick={() => setShowSamples(true)} disabled={disabled}>sample clip bhejein</button></div>}
      {recording && <div className="recording-status" role="status"><span className="recording-dot" /><strong>{recorder.phase === 'requesting' ? 'Mic khul raha hai…' : clockTime(recorder.seconds)}</strong><span>{recorder.phase === 'requesting' ? 'Mic permission allow karein' : 'Release to send · tap to stop'}</span></div>}
      <form className="composer" onSubmit={(event) => { event.preventDefault(); if (!text.trim() || disabled || recording) return; onSend({ text: text.trim() }); setText('') }}>
        <div className="composer-tools">
          <button type="button" className={`samples-button ${demoMode ? 'samples-prominent' : ''}`} aria-label="Open sample clips" disabled={disabled || recording} onClick={() => setShowSamples(true)}><Icon name="clip" size={19} /><span>Samples</span></button>
          {typing ? <input aria-label="Type a fallback message" placeholder="PO ka update…" value={text} maxLength={10000} disabled={disabled || recording} onChange={(event) => setText(event.target.value)} autoFocus /> : <span className="composer-placeholder">Voice note bhejein</span>}
          <button type="button" className="icon-button keyboard-button" aria-label={typing ? 'Hide typing fallback' : 'Show typing fallback'} aria-pressed={typing} disabled={disabled || recording} onClick={() => setTyping(!typing)}><Icon name="keyboard" size={18} /></button>
        </div>
        {typing && text.trim() ? <button className="mic-button" aria-label="Send typed message" disabled={disabled || recording}><Icon name="send" /></button> : <button type="button" className={`mic-button ${recording ? 'is-recording' : ''}`} aria-label={recording ? 'Stop recording and send' : 'Record voice note: hold, or tap on touch screens'} aria-pressed={recording} disabled={disabled}
          onPointerDown={(event) => {
            pointerType.current = event.pointerType
            if (event.pointerType !== 'mouse' || event.button !== 0) return
            event.preventDefault()
            mouseHold.current = true
            if (recording) recorder.stop()
            else begin()
          }}
          onPointerUp={finishMouse} onPointerLeave={finishMouse} onPointerCancel={finishMouse}
          onClick={(event) => {
            if (event.detail !== 0 && pointerType.current === 'mouse') return
            if (recording) recorder.stop()
            else begin()
          }}><Icon name={recording ? 'stop' : 'mic'} size={23} /></button>}
      </form>
      <div className="composer-help">{recording ? '180 sec tak · rukte hi send hoga' : 'Hold to record · touch par tap to start / stop'}</div>
    </div>
    {showSamples && <SamplesSheet samples={samples} onClose={closeSheet} onSend={onSend} busy={disabled} error={samplesError} onRetry={onRetrySamples} />}
  </>
}

function ChatScreen({ chat, messages, latency, pinned, busy, onBack, ...composerProps }) {
  const scroll = useRef(null)
  const nearBottom = useRef(true)
  const [hasNew, setHasNew] = useState(false)
  const lastKey = messages.at(-1) ? messageKey(messages.at(-1)) : ''
  const goBottom = () => {
    if (scroll.current) scroll.current.scrollTop = scroll.current.scrollHeight
    nearBottom.current = true
    setHasNew(false)
  }
  useEffect(() => {
    if (nearBottom.current || messages.at(-1)?.sender === 'user' || busy) goBottom()
    else setHasNew(true)
  }, [lastKey, busy, messages.length])
  return <>
    <header className="chat-header"><button className="icon-button back-button" aria-label="Back to chat list" onClick={onBack}><Icon name="back" /></button><Avatar chat={chat} small /><div className="chat-heading"><h3>{chat.name}</h3><span>{chat.id === 'store' ? 'bot · Hindi / Hinglish' : 'online'}</span></div><Icon name="mic" size={20} /></header>
    {chat.id === 'manager' && <PinnedSummary pinned={pinned} />}
    <div className="conversation-wrap">
      <div className="messages" ref={scroll} role="log" aria-label={`${chat.name} messages`} aria-live="polite" aria-relevant="additions" onScroll={() => {
        const element = scroll.current
        nearBottom.current = element.scrollHeight - element.scrollTop - element.clientHeight < 90
        if (nearBottom.current) setHasNew(false)
      }}>
        <div className="conversation-date">Aaj</div>
        <div className="conversation-notice"><Icon name="mic" size={14} />Hindi bolo. Hisaab apne aap.</div>
        {messages.filter((message) => message.kind !== 'pinned').map((message) => <MessageBubble key={messageKey(message)} message={message} latency={latency[messageKey(message)]} />)}
        {!messages.some((message) => message.kind !== 'pinned') && <div className="chat-empty"><Icon name="chat" size={32} /><p>{chat.id === 'manager' ? 'Supplier updates, alerts aur forwarded notes yahan aayenge.' : 'Poochiye: “Aaj kaunsa maal aana hai?”'}</p></div>}
        {busy && <div className="pending-bubble" role="status"><span className="spinner" />sun raha hoon<span className="listening-dots">...</span></div>}
      </div>
      {hasNew && <button className="new-messages" aria-label="Scroll to latest message" onClick={goBottom}><Icon name="down" size={18} />New message</button>}
    </div>
    <Composer key={chat.id} chatId={chat.id} busy={busy} {...composerProps} />
  </>
}

function ChatList({ chats, factory, onOpen, loading }) {
  return <div className="chat-list-screen">
    <header className="list-header"><div><h3>WhatsApp</h3><Icon name="chat" size={22} /></div><span>Chats</span></header>
    <div className="chat-list">
      <div className="list-intro">{factory ? 'Factory ki baat, ek jagah.' : 'Supplier se seedha update.'}</div>
      {loading && <div className="empty-note"><span className="spinner" /> Chats load ho rahe hain…</div>}
      {chats.map((chat) => {
        const last = chat.last_message
        const preview = last?.transcript || last?.text || (chat.id === 'manager' ? 'Daily summary & supplier alerts' : 'Voice note se poochiye')
        return <button className="chat-list-row" key={chat.id} aria-label={`Open ${chat.name}`} onClick={() => onOpen(chat.id)}><Avatar chat={chat} /><span className="chat-list-content"><span className="chat-list-top"><strong>{chat.name}</strong><span>{last ? new Date(last.created_at).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' }) : ''}</span></span><span className="chat-list-bottom"><span>{last?.kind === 'voice' && <Icon name="mic" size={13} />}{preview}</span>{chat.unread > 0 && <b className="unread-badge" aria-label={`${chat.unread} unread messages`}>{chat.unread}</b>}</span></span></button>
      })}
    </div>
    <div className="list-bottom-note"><Icon name="mic" size={18} /><strong>{factory ? 'Maal kab aayega? Bas pooch lo.' : 'Update bolke bhejo. Kaam ho gaya.'}</strong><p>{factory ? 'Spoken questions. Instant answers.' : 'Hindi aur Hinglish voice notes.'}</p></div>
  </div>
}

export default function Phone({ title, description, factory = false, chats, openId, onOpen, messages, loading, ...chatProps }) {
  const chat = chats.find((item) => item.id === openId)
  return <section className={`phone-panel ${factory ? 'factory-panel' : 'supplier-panel'}`} aria-label={title}>
    <div className="panel-heading"><div><h2>{title}</h2><p>{description}</p></div><span className="panel-count">{chats.length} chats</span></div>
    <div className="phone"><div className="phone-status" aria-hidden="true"><span>9:41</span><div className="phone-speaker" /><span><Icon name="signal" size={14} /><Icon name="battery" size={19} /></span></div>
      {chat ? <ChatScreen key={chat.id} chat={chat} messages={messages} onBack={() => onOpen(null)} {...chatProps} /> : <ChatList chats={chats} factory={factory} onOpen={onOpen} loading={loading} />}
      <div className="phone-home" aria-hidden="true"><span /></div>
    </div>
  </section>
}
