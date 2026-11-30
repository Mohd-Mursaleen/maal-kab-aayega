import Icon from '../Icons.jsx'
import { durationLabel, Waveform } from './VoiceNote.jsx'

import { ownerSamples } from '../story/samples.js'

export default function Composer({ state, interactive, onDraft, onSend, onHold, onLift, onCancel, onSample, onDismiss, onChooseSample, onSendBill }) {
  const { chat, draft = '', micHeld, micSeconds, samplePicker, v6 } = state
  return <div className="input-deck" data-mic={micHeld ? 'holding' : 'idle'}>
    {samplePicker && <section role="dialog" aria-label={v6 ? 'Choose a prerecorded voice sample' : 'Choose a voice sample'} className="sample-sheet">
      <header><strong>{v6 ? 'Prerecorded owner samples' : 'Choose a voice note'}</strong><button onClick={onDismiss} aria-label="Close samples"><Icon name="close" size={18}/></button></header>
      {ownerSamples.map(([id, text]) => <button key={id} onClick={() => onSample(id)}><Icon name="mic" size={17}/>{text}</button>)}
    </section>}
    <div className="wa-composer-area"><div className="wa-composer">
      <div className="wa-input">{micHeld ? <div className="recording-strip" aria-label="Recording"><i/><time>{durationLabel(micSeconds)}</time><Waveform recording seconds={micSeconds}/></div> : <>
        {!v6 && <Icon name="emoji" size={23}/>}<textarea aria-label="Message" placeholder="Message" rows={1} value={draft} readOnly={!interactive}
          onChange={e => onDraft?.(e.target.value)} onKeyDown={e => { if (interactive && e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); onSend?.() } }}/>
        {!v6 && <><Icon name="clip" size={21}/>{!draft && <Icon name="camera" size={21}/>}</>}</>}
      </div>
      {draft ? <button className="wa-send" aria-label="Send message" disabled={v6 && !interactive} onClick={onSend}><Icon name="send" size={21}/></button> : chat === 'owner' &&
        <button className="wa-send" aria-label="Hold to talk" aria-pressed={!!micHeld} disabled={state.busy || (v6 && !interactive)}
          onPointerDown={e => { if (e.button !== 0 || e.isPrimary === false) return; e.preventDefault(); e.currentTarget.setPointerCapture?.(e.pointerId); onHold?.() }}
          onPointerUp={onLift} onPointerCancel={onCancel} onLostPointerCapture={onCancel}
          onKeyDown={e => { if (e.key === ' ') { e.preventDefault(); if (!e.repeat) onHold?.() } }}
          onKeyUp={e => { if (e.key === ' ') { e.preventDefault(); onLift?.() } }}>
          <Icon name="mic" size={22}/></button>}
    </div></div>
    {state.sampleNote && <p className="sample-note">{state.sampleNote}</p>}
    {v6 && onChooseSample && !samplePicker && !micHeld && <button className="munshi-composer-action" disabled={!interactive} onClick={onChooseSample}>Use a prerecorded sample</button>}
    {v6 && onSendBill && <button className="munshi-composer-action" disabled={!interactive} onClick={onSendBill}>Send structured demo bill G-118</button>}
  </div>
}
