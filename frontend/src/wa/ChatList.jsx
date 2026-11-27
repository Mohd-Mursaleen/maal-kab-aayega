import { motion } from 'framer-motion'
import Icon from '../Icons.jsx'
import Avatar from './Avatar.jsx'
import { spring } from './motion.js'
export default function ChatList({ chats, onOpen = () => {}, loading }) {
  return <div className="wa-list-screen">
    <header className="wa-list-header"><strong>WhatsApp</strong><button className="wa-icon" aria-label="Camera"><Icon name="camera" /></button><button className="wa-icon" aria-label="Search chats"><Icon name="search" /></button><button className="wa-icon" aria-label="WhatsApp menu"><Icon name="menu" /></button></header>
    <div className="wa-tabs"><b>Chats <span>{chats.filter((c) => c.unread).length}</span></b><span>Updates</span><span>Calls</span></div>
    <div className="wa-chat-list">
      {loading && <p className="wa-empty">Connecting to the factory…</p>}
      {chats.map((chat) => {
        const last = chat.last_message
        const kind = chat.previewKind || last?.kind
        const preview = chat.preview || last?.transcript || last?.text || 'Voice note se poochiye'
        return <motion.button layout="position" transition={spring} className="wa-chat-row" key={chat.id} aria-label={`Open ${chat.name}`} onClick={() => onOpen(chat.id)}>
          <Avatar id={chat.avatar || chat.id} name={chat.name} size={50} />
          <span className="wa-row-body"><span className="wa-row-top"><strong>{chat.name}</strong><time className={chat.unread ? 'wa-unread-time' : ''}>{chat.time || '10:42'}</time></span>
          <span className="wa-row-bottom"><span className="wa-preview">{last?.sender === 'user' && <Icon name="check" size={16} />}{kind === 'voice' ? <><Icon name="mic" size={16} />{chat.duration || '0:11'}</> : kind === 'image' ? <><Icon name="camera" size={16} />Photo</> : preview}</span>{chat.muted && <Icon name="muted" size={15} />}{chat.pinned && <Icon name="pin" size={15} />}{chat.unread > 0 && <b className="wa-unread">{chat.unread}</b>}</span></span>
        </motion.button>
      })}
    </div>
    <button className="wa-fab" aria-label="New chat" onClick={() => chats[0] && onOpen(chats[0].id)}><Icon name="chat" size={25} /></button>
  </div>
}
