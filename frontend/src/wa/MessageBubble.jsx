import VoiceNote from './VoiceNote.jsx'
import { motion } from 'framer-motion'
import Icon from '../Icons.jsx'
import { bubbleMotion } from './motion.js'

function DocumentPhoto({ src, label }) {
  if (!src) return <div className="photo-placeholder"><Icon name="pdf" size={34} /><span>{label || 'Document photo'}</span></div>
  return <img className="wa-photo" src={src} alt={label} />
}
export function MessageBubble({ message, capture, onDoc, sampleUrls, portrait = false }) {
  if (message.kind === 'system') return <div className="wa-date">{message.text}</div>
  const agent = ['bot', 'agent'].includes(message.sender)
  const outgoing = message.chat_id === 'owner' ? !agent : agent
  let meta = message.meta ?? message.meta_json ?? {}
  if (typeof meta === 'string') { try { meta = JSON.parse(meta) } catch { meta = {} } }
  const photo = message.photo || meta.image || meta.image_url
  const Article = capture ? 'article' : motion.article
  return <Article {...(capture ? {} : bubbleMotion)} data-kind={message.kind} data-message-id={message.id}
    className={'wa-bubble ' + (outgoing ? 'wa-outgoing ' : 'wa-incoming ') + (message.kind === 'alert' ? 'wa-alert' : '')}>
    <svg className="wa-tail" width="8" height="13" viewBox="0 0 8 13" aria-hidden="true"><path d="M0 0H8V13Z" fill={outgoing ? '#D9FDD3' : '#fff'} /></svg>
    {message.kind === 'alert' && <strong className="wa-alert-title"><Icon name="alert" size={15} /> {portrait ? 'ध्यान दें' : 'ALERT'}</strong>}
    {message.kind === 'pinned' && <strong className="summary-title"><Icon name="pin" size={15} /> {portrait ? 'आज का हिसाब' : 'Aaj ka hisaab'}</strong>}
    {message.kind === 'image' || photo ? <DocumentPhoto src={photo} label={message.text} /> : message.kind === 'document' ?
      <button className="wa-document" onClick={onDoc}><span><Icon name="pdf" size={26} /><b>PDF</b></span><div><strong>{message.text}</strong><small>1 page · PDF</small></div></button> : null}
    {message.kind === 'voice' && <VoiceNote message={message} meta={meta} capture={capture} sampleUrls={sampleUrls}/>}
    {message.kind !== 'document' && message.kind !== 'voice' && <p className="wa-text">{message.text?.split(/(\*[^*]+\*)/).map((part, i) => part.startsWith('*') ? <strong key={i}>{part.slice(1, -1)}</strong> : part)}</p>}
    <div className="wa-meta">
      {portrait && meta.sample && <small className="recording-label">Bundled v5 demo audio</small>}
      {(photo || meta.source === 'structured upload') && <small className="upload-label">structured upload</small>}
      {!portrait && <time>{message.time || '10:42'}</time>}
      {outgoing && <Icon name="check" size={16} className={message.pending ? 'wa-ticks-grey' : 'wa-ticks'} />}
    </div>
  </Article>
}
export default MessageBubble
