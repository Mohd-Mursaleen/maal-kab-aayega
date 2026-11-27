import Icon from '../Icons.jsx'
export default function Composer({ recording = false, children, onMic, input, onSamples }) {
  return <div className="wa-composer-area">{children}<div className="wa-composer">
    <div className="wa-input"><button className="wa-icon" aria-label="Emoji"><Icon name="emoji" /></button>{recording ? <span className="wa-recording"><i />recording audio…</span> : input || <span className="wa-placeholder">Message</span>}<button className="wa-icon" aria-label="Attach sample voice note" onClick={onSamples}><Icon name="clip" /></button><button className="wa-icon" aria-label="Camera"><Icon name="camera" /></button></div>
    <button className={`wa-mic ${recording ? 'is-recording' : ''}`} aria-label="Record voice note" onClick={onMic}><Icon name="mic" /></button>
  </div></div>
}
