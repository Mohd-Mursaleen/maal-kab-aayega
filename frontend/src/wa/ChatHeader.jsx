import Icon from '../Icons.jsx'
import Avatar from './Avatar.jsx'
export default function ChatHeader({ name = 'Maal Kab Aayega', avatar = 'bot', status = 'online', onBack = () => {} }) {
  return <header className="wa-chat-header">
    <button className="wa-icon wa-back" aria-label="Back to chat list" onClick={onBack}><Icon name="back" /></button>
    <Avatar id={avatar} name={name} />
    <div className="wa-contact"><strong>{name}</strong><span>{status}</span></div>
    <button className="wa-icon" aria-label="Video call"><Icon name="video" /></button><button className="wa-icon" aria-label="Voice call"><Icon name="call" size={22} /></button><button className="wa-icon wa-menu" aria-label="Chat menu"><Icon name="menu" /></button>
  </header>
}
