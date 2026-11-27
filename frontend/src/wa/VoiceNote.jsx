import Icon from '../Icons.jsx'
import { playAudio, useAudio } from '../audio.js'
import { messageKey } from '../api.js'
import { clockTime } from '../useRecorder.js'
import Avatar from './Avatar.jsx'
export default function VoiceNote({ message }) {
  const playback = useAudio()
  const key = message.audioKey || messageKey(message)
  const active = playback.key === key
  const progress = active ? playback.progress : message.played ? 1 : 0
  const playing = active && playback.playing
  const duration = active ? playback.duration : message.duration || Math.max(2, (message.transcript || message.text || '').length * .055)
  return <div className="wa-voice" data-target={message.target || undefined}>
    <span className="wa-voice-avatar"><Avatar id={message.avatar || (message.sender === 'user' ? message.chat_id : 'bot')} name="Voice note sender" /><span className={progress > 0 ? 'wa-mic-played' : ''}><Icon name="mic" size={15} /></span></span>
    <button className="wa-voice-play" aria-label={`${playing ? 'Pause' : 'Play'} voice note`} onClick={() => playAudio({ key, url: message.audio_url, text: message.transcript || message.text, speech_text: message.speech_text })}><Icon name={playing ? 'pause' : 'play'} size={25} /></button>
    <div className="wa-voice-track"><div className="wa-wave" aria-hidden="true">{Array.from({ length: 40 }, (_, i) => <i key={i} style={{ height: 4 + (i * 13 + 7) % 17, background: i / 40 < progress ? '#53BDEB' : '#8696A0' }} />)}<span className="wa-scrub" style={{ left: `${progress * 100}%` }} /></div><span className="wa-duration">{clockTime(playing ? duration * progress : duration)}</span></div>
  </div>
}
