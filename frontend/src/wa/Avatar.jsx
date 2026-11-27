const images = { bot: 'bot', sharma: 'sharma', gupta: 'gupta', patel: 'patel', store: 'stores', manager: 'manager', purchase: 'purchase', transport: 'transport' }
export default function Avatar({ id = 'bot', name = '', size = 40 }) {
  return <img className="wa-avatar" src={`/img/av-${images[id] || 'purchase'}.webp`} alt={name || id} width={size} height={size} />
}
