import { useEffect, useRef } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import PhoneFrame from '../wa/PhoneFrame.jsx'
import ChatHeader from '../wa/ChatHeader.jsx'
import ChatList from '../wa/ChatList.jsx'
import MessageBubble from '../wa/MessageBubble.jsx'
import Composer from '../wa/Composer.jsx'
import PinnedSummary from '../wa/PinnedSummary.jsx'
import TypingIndicator from '../wa/TypingIndicator.jsx'
const labels = { intro: 'Purchase team · factory buyer', sharma: 'Sharma Fasteners · supplier', gupta: 'Gupta Steel · supplier', store: 'Store keeper · godown', manager: 'Purchase manager' }
export default function StoryPhone({ id, phone, inbox, pinned }) {
  const scroll = useRef(null)
  useEffect(() => { if (scroll.current) scroll.current.scrollTop = scroll.current.scrollHeight }, [phone.messages, phone.typing, phone.expanded])
  const group = id === 'intro'
  const screen = phone.screen === 'list' ? 'list' : 'chat'
  return <PhoneFrame label={labels[id]}>
    <AnimatePresence mode="wait" initial={false}>
      <motion.div className="wa-conversation" key={screen} initial={{ opacity: 0, x: screen === 'chat' ? 50 : -50 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -50 }} transition={{ duration: .25 }}>
        {screen === 'list' ? <ChatList chats={inbox} /> : <>
          <ChatHeader name={group ? 'Purchase Dept 🏭' : id === 'manager' ? 'Maal Kab Aayega · Alerts' : 'Maal Kab Aayega'} avatar={group ? 'purchase' : 'bot'} status={phone.headerStatus || (group ? 'You, Sharma, Gupta, Mehta Sir +8' : 'online')} />
          {id === 'manager' && <PinnedSummary pinned={pinned} expanded={phone.expanded} />}
          <div className="wa-messages" ref={scroll} role="log" aria-label={`${labels[id]} messages`} aria-live="off"><div className="wa-date">TODAY</div>
            {!group && !phone.messages.length && <div className="wa-chat-welcome"><img src="/img/av-bot.webp" alt="Maal Kab Aayega bot" width="46" height="46" /><p>Hindi bolo.<br />Hisaab apne aap.</p></div>}
            {phone.messages.map((message, index) => <MessageBubble key={message.id} message={message} first={index === 0 || message.sender !== phone.messages[index - 1].sender || message.senderName !== phone.messages[index - 1].senderName} />)}
            {phone.typing && <TypingIndicator />}
          </div>
          <Composer recording={phone.recording} />
        </>}
      </motion.div>
    </AnimatePresence>
  </PhoneFrame>
}
