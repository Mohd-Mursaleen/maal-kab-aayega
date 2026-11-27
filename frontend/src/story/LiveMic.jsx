import { useRef, useState } from 'react'
import { motion } from 'framer-motion'
import { clockTime, useRecorder } from '../useRecorder.js'
import Icon from '../Icons.jsx'
export default function LiveMic({ chapter, onClose, onSend }) {
  const [notice, setNotice] = useState('')
  const cancelled = useRef(false)
  const recorder = useRecorder({ onRecorded: (blob) => { if (!cancelled.current) onSend(blob) }, onNotice: setNotice, onBusy: () => {} })
  const recording = recorder.phase !== 'idle'
  return <motion.section initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="live-mic-panel" role="dialog" aria-modal="true" aria-label="Speak it yourself">
    <header><strong>Your voice. The same bot.</strong><button className="wa-icon" aria-label="Close live microphone" onClick={() => { cancelled.current = true; recorder.stop(); onClose() }}><Icon name="close" size={18} /></button></header>
    <p>Say: “{chapter.expected}”</p>
    <button className="live-record" aria-label="Hold to record your voice note" onPointerDown={(event) => { event.currentTarget.setPointerCapture(event.pointerId); recorder.start() }} onPointerUp={() => recorder.stop()} onPointerCancel={() => recorder.stop()} onKeyDown={(event) => { if (event.code === 'Space' && !event.repeat) { event.preventDefault(); recorder.start() } }} onKeyUp={(event) => { if (event.code === 'Space') { event.preventDefault(); recorder.stop() } }}><Icon name={recording ? 'stop' : 'mic'} />{recording ? `${clockTime(recorder.seconds)} · release to send` : 'Hold to record'}</button>
    {(notice || recorder.micError) && <small role="alert">{notice || 'Allow microphone access, or continue with the sample.'}</small>}
  </motion.section>
}
