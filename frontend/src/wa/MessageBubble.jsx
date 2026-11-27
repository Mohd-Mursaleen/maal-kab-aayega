import { motion } from 'framer-motion'
import Icon from '../Icons.jsx'
import { dayLabel, formatNumber, relativeDate } from '../api.js'
import VoiceNote from './VoiceNote.jsx'
import { bubbleMotion } from './motion.js'
const colors = ['#1FA855', '#D3396D', '#0063CB', '#E37F00']
export default function MessageBubble({ message, first = true, latency }) {
  if (message.kind === 'system') return <div className="wa-date">{message.text}</div>
  const outgoing = message.sender === 'user'
  let meta = {}
  try { meta = JSON.parse(message.meta_json || '{}') } catch { /* Decorative messages have no metadata. */ }
  const voice = message.kind === 'voice' || (!outgoing && !!message.audio_url)
  const image = message.kind === 'image'
  const text = outgoing ? message.transcript ?? message.text : message.text
  const time = message.time || (message.created_at ? new Date(message.created_at).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' }) : '10:42')
  const senderColor = colors[[...(message.senderName || '')].reduce((n, c) => n + c.charCodeAt(0), 0) % colors.length]
  return <motion.article {...bubbleMotion} transition={{ ...bubbleMotion.transition, x: { type: 'tween', duration: .4 } }} animate={message.kind === 'alert' ? { opacity: 1, scale: 1, y: 0, x: [0, -4, 4, -2, 0] } : bubbleMotion.animate} className={`wa-bubble ${outgoing ? 'wa-outgoing' : 'wa-incoming'} ${image ? 'wa-image-bubble' : ''} ${message.kind === 'alert' ? 'wa-alert' : ''}`} data-target={message.bubbleTarget}>
    {first && <svg className="wa-tail" width="8" height="13" viewBox="0 0 8 13" aria-hidden="true"><path d="M0 0H8V13Z" fill={outgoing ? '#D9FDD3' : '#FFFFFF'} /></svg>}
    {message.senderName && <div className="wa-sender" style={{ color: senderColor }}>{message.senderName}</div>}
    {(message.forwarded || meta.forwarded_from) && <div className="wa-forwarded"><Icon name="forward" size={15} />Forwarded</div>}
    {message.kind === 'alert' && <strong className="wa-alert-title"><Icon name="alert" size={16} />ALERT · Purchase update</strong>}
    {voice && <VoiceNote message={message} />}
    {image && <img className="wa-photo" src={`/img/${message.image}.webp`} alt={message.caption || message.image} width={240} height={message.image === 'invoice' ? 320 : 180} loading="lazy" />}
    {message.kind === 'document' && <div className="wa-document"><span><Icon name="pdf" size={32} /><b>PDF</b></span><div><strong>Invoice_GS_1187.pdf</strong><small>1 page · PDF · 212 kB</small></div></div>}
    {((voice && message.showTranscript !== false && text) || (!voice && text) || message.caption) && <p className={voice ? 'wa-transcript' : 'wa-text'} data-target={voice && outgoing ? 'transcript' : undefined}>{(message.caption || text || '').split(/(\s+)/).map((word, i) => <motion.span key={`${message.id}-${i}`} initial={{ opacity: voice ? 0 : 1 }} animate={{ opacity: 1 }} transition={{ delay: voice ? Math.min(i * .025, 1.2) : 0 }}>{word}</motion.span>)}</p>}
    {message.kind === 'arrivals' && <div className="wa-arrivals"><strong>Aaj aur aane wale din</strong>{message.rows?.map(({ po, line }) => <div key={line.id}><b>{po.supplier}</b><span>{line.item} · {formatNumber(line.qty)} {line.unit}</span><small>{dayLabel(line.dispatch_date || line.due_date)} · {relativeDate(line.dispatch_date || line.due_date, message.today)} {line.eta_note} {line.vehicle_number && `· ${line.vehicle_number}`}</small></div>)}</div>}
    <div className={`wa-meta ${image && !message.caption ? 'wa-meta-overlay' : ''}`}>{latency != null && <span className="wa-latency">{latency} ms</span>}<time>{time}</time>{outgoing && <Icon name="check" size={17} className={message.pending ? 'wa-ticks-grey' : 'wa-ticks'} />}</div>
    {message.reactions && <div className="wa-reactions">😰 2</div>}
  </motion.article>
}
