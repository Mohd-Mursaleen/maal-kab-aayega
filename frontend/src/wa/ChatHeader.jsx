import Icon from '../Icons.jsx'
import Avatar from './Avatar.jsx'
export default function ChatHeader({ name = 'Maal Kab Aayega', avatar = 'bot', status = 'online', capture, local, backDisabled, onBack = () => {} }) {
  return <header className="wa-chat-header">
    <button className="wa-icon wa-back" aria-label="Back to chat list" disabled={backDisabled} onClick={onBack}><Icon name="back" /></button>
    <Avatar capture={capture} id={avatar} name={name} />
    <div className="wa-contact"><strong>{name}</strong><span>{status}</span></div>
    {!local && <><span aria-hidden="true"><Icon name="video" size={21}/></span><span aria-hidden="true"><Icon name="call" size={19}/></span>
      <button className="wa-icon wa-menu" aria-label="Chat menu"><Icon name="menu" /></button></>}
  </header>
}
