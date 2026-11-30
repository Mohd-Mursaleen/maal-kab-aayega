import { useState } from 'react'
const images = {
  bot: ['agent'], sharma: ['sharma-v4', 'sharma'], gupta: ['gupta-v4', 'gupta'],
  patel: ['patel-v4', 'patel'], store: ['store', 'stores'], manager: ['manager'],
  transport: ['transport'], family: ['owner', 'purchase'],
}
export const avatarUrl = id => '/img/av-' + (images[id] || ['purchase'])[0] + '.webp'

export default function Avatar({ id = 'bot', name = '', size = 40, capture = false }) {
  const [failed, setFailed] = useState([])
  if (id === 'vikram') return <span className="wa-avatar avatar-fallback" aria-label={name} style={{ width: size, height: size, fontSize: size * .5 }}>V</span>
  if (capture) return <img className="wa-avatar" src={avatarUrl(id)} alt={name || id} width={size} height={size}/>
  const file = (images[id] || ['purchase']).find(file => !failed.includes(file))
  if (!file) return <span className={'wa-avatar avatar-fallback ' + (id === 'bot' ? 'agent-avatar' : '')} aria-label={name || id} style={{ width: size, height: size, fontSize: size * .5 }}>{id === 'bot' ? '✓' : (name || id).slice(0, 1)}</span>
  return <img className="wa-avatar" src={'/img/av-' + file + '.webp'} onError={() => setFailed(previous => [...previous, file])} alt={name || id} width={size} height={size} />
}
