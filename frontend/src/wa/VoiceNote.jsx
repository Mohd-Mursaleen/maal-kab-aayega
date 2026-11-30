import { useEffect, useRef, useState } from 'react'
import Icon from '../Icons.jsx'

export function durationLabel(seconds = 0) {
  const whole = Math.max(0, Math.floor(seconds || 0))
  return Math.floor(whole / 60) + ':' + String(whole % 60).padStart(2, '0')
}

export function Waveform({ recording = false, seconds = 0 }) {
  return <span aria-hidden="true" className={'voice-wave' + (recording ? ' recording' : '')}>
    {[5, 11, 7, 18, 23, 13, 6, 15, 20, 10, 6, 14, 24, 19, 8, 13, 17, 7, 11, 5].map((height, i) =>
      <i key={i} style={{ height: recording ? height * (.45 + .55 * Math.abs(Math.sin(seconds * 6 + i))) : height }}/>)}
  </span>
}

export default function VoiceNote({ message, meta, capture, sampleUrls }) {
  const [playing, setPlaying] = useState(false)
  const player = useRef(null)
  const src = message.audio_url || meta.audio_url || sampleUrls?.[meta.sample_id]
  useEffect(() => () => player.current?.pause(), [])
  function toggle() {
    if (capture || !src) return
    if (playing) { player.current.pause(); setPlaying(false); return }
    player.current ||= new Audio(src)
    player.current.onended = () => setPlaying(false)
    player.current.play().then(() => setPlaying(true)).catch(() => setPlaying(false))
  }
  return <>
    <div className="voice-note"><button type="button" aria-label={playing ? 'Pause voice note' : 'Play voice note'} disabled={!src} onClick={toggle}><Icon name={playing ? 'pause' : 'play'} size={20}/></button>
      <Waveform/><time>{durationLabel(message.duration_s ?? meta.duration_s)}</time></div>
    <p className="transcript-chip">{message.transcript || meta.transcript || message.text}</p>
  </>
}
