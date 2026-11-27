import { useEffect, useRef, useState } from 'react'

const MIME_TYPES = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg']
export const clockTime = (seconds) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`

export function useRecorder({ onRecorded, onNotice, onBusy }) {
  const [phase, setPhase] = useState('idle')
  const [seconds, setSeconds] = useState(0)
  const [micError, setMicError] = useState(false)
  const session = useRef(null)
  const callbacks = useRef({ onRecorded, onNotice, onBusy })
  useEffect(() => { callbacks.current = { onRecorded, onNotice, onBusy } })

  function finishTimers(current) {
    clearInterval(current?.ticker)
    clearTimeout(current?.limit)
  }

  function stop() {
    const current = session.current
    if (!current) return
    current.stopRequested = true
    finishTimers(current)
    if (current.recorder?.state === 'recording') current.recorder.stop()
    current.stream?.getTracks().forEach((track) => track.stop())
  }

  async function start() {
    if (session.current) return
    const current = { stopRequested: false, cancelled: false, chunks: [] }
    session.current = current
    setMicError(false)
    setSeconds(0)
    setPhase('requesting')
    callbacks.current.onBusy(true)
    try {
      if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) throw new Error('unsupported')
      current.stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      if (current.cancelled || current.stopRequested) {
        current.stream.getTracks().forEach((track) => track.stop())
        if (!current.cancelled) {
          session.current = null
          setPhase('idle')
          callbacks.current.onBusy(false)
        }
        return
      }
      const mimeType = MIME_TYPES.find((type) => MediaRecorder.isTypeSupported(type))
      const recorder = new MediaRecorder(current.stream, mimeType ? { mimeType } : undefined)
      current.recorder = recorder
      recorder.ondataavailable = (event) => {
        if (event.data.size) current.chunks.push(event.data)
      }
      recorder.onstop = () => {
        finishTimers(current)
        current.stream.getTracks().forEach((track) => track.stop())
        if (current.cancelled) return
        session.current = null
        setPhase('idle')
        callbacks.current.onBusy(false)
        const blob = new Blob(current.chunks, { type: recorder.mimeType || mimeType || 'audio/webm' })
        if (!current.failed && blob.size > 0) callbacks.current.onRecorded(blob)
        else if (!current.failed) callbacks.current.onNotice('Voice note khaali hai. Thoda aur boliye.')
      }
      recorder.onerror = () => {
        current.failed = true
        callbacks.current.onNotice('Recording nahi ho paayi. Dobara try karein, ya sample bhejein.')
        stop()
        // Some browsers end a failed recorder without firing stop.
        if (recorder.state === 'inactive') {
          finishTimers(current)
          session.current = null
          setPhase('idle')
          callbacks.current.onBusy(false)
        }
      }
      recorder.start()
      current.started = Date.now()
      setPhase('recording')
      current.ticker = setInterval(() => setSeconds(Math.min(180, (Date.now() - current.started) / 1000)), 200)
      // Leave room for container packet padding within the API's strict 180s cap.
      current.limit = setTimeout(() => {
        callbacks.current.onNotice('3 min limit')
        stop()
      }, 179500)
    } catch {
      current.stream?.getTracks().forEach((track) => track.stop())
      if (current.cancelled) return
      session.current = null
      setPhase('idle')
      setMicError(true)
      callbacks.current.onBusy(false)
    }
  }

  useEffect(() => () => {
    const current = session.current
    if (!current) return
    current.cancelled = true
    finishTimers(current)
    if (current.recorder?.state === 'recording') current.recorder.stop()
    current.stream?.getTracks().forEach((track) => track.stop())
    callbacks.current.onBusy(false)
  }, [])

  return { phase, seconds, micError, start, stop }
}
