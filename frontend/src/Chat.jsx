import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import Icon from './Icons.jsx'
import { messageKey, sampleUrl } from './api.js'
import { stopAudio } from './audio.js'
import { clockTime, useRecorder } from './useRecorder.js'
import PhoneFrame from './wa/PhoneFrame.jsx'
import ChatHeader from './wa/ChatHeader.jsx'
import ChatList from './wa/ChatList.jsx'
import MessageBubble from './wa/MessageBubble.jsx'
import VoiceNote from './wa/VoiceNote.jsx'
import PinnedSummary from './wa/PinnedSummary.jsx'
import TypingIndicator from './wa/TypingIndicator.jsx'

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
  return <div className="sheet-layer">
    <button className="sheet-scrim" aria-label="Close samples" onClick={onClose} tabIndex={-1} />
    <section ref={sheet} className="samples-sheet" role="dialog" aria-modal="true" aria-label="Sample voice clips">
      <div className="sheet-handle" />
      <header className="sheet-header"><div><h3>Sample voice clips</h3><p>Ek clip bhejein. Bot khud samajh lega.</p></div><button className="icon-button" aria-label="Close samples" onClick={onClose}><Icon name="close" /></button></header>
      <div className="sample-list">
        {error ? <div className="empty-note">Samples load nahi hue. <button aria-label="Reload sample clips" onClick={onRetry}>Try again</button></div> : !samples.length && <p className="empty-note">Is chat ke liye sample nahi hai. Mic se poochiye.</p>}
        {samples.map((sample) => <article className="sample-row" key={sample.id}>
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
          {typing ? <input aria-label="Type a fallback message" placeholder="Message" value={text} maxLength={10000} disabled={disabled || recording} onChange={(event) => setText(event.target.value)} autoFocus /> : <span className="composer-placeholder">Message</span>}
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


function ChatScreen({ chat, messages, latency = {}, pinned, busy, onBack, ...composerProps }) {
  const scroll = useRef(null)
  useEffect(() => { if (scroll.current) scroll.current.scrollTop = scroll.current.scrollHeight }, [messages, busy])
  return <>
    <ChatHeader name={chat.id === 'manager' ? 'Maal Kab Aayega · Alerts' : 'Maal Kab Aayega'} avatar="bot" status={busy ? 'typing…' : 'online'} onBack={onBack} />
    {chat.id === 'manager' && <PinnedSummary pinned={pinned} />}
    <div className="wa-messages" ref={scroll} role="log" aria-label={`${chat.name} messages`} aria-live="polite"><div className="wa-date">TODAY</div>
      {messages.filter((m) => m.kind !== 'pinned').map((message, i, all) => <MessageBubble key={messageKey(message)} message={message} first={i === 0 || message.sender !== all[i - 1].sender} latency={latency[messageKey(message)]} />)}
      {!messages.length && <p className="wa-empty">Poochiye: “Aaj kaunsa maal aana hai?”</p>}
      {busy && <TypingIndicator />}
    </div>
    <Composer key={chat.id} chatId={chat.id} busy={busy} {...composerProps} />
  </>
}
export default function Phone({ chats, openId, onOpen, messages, loading, ...chatProps }) {
  const chat = chats.find((c) => c.id === openId)
  const label = chat ? `${chat.id === 'store' ? 'Store keeper' : chat.name} · ${chat.kind === 'supplier' ? 'supplier' : 'factory'}` : 'Your factory · all chats'
  return <PhoneFrame label={label}><AnimatePresence mode="wait" initial={false}><motion.div className="wa-conversation" key={chat?.id || 'list'} initial={{ opacity: 0, x: chat ? 48 : -48 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -48 }} transition={{ duration: .2 }}>
    {chat ? <ChatScreen chat={chat} messages={messages} onBack={() => onOpen(null)} {...chatProps} /> : <ChatList chats={chats} onOpen={onOpen} loading={loading} />}
  </motion.div></AnimatePresence></PhoneFrame>
}
