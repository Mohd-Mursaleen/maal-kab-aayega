import { useLayoutEffect, useRef } from 'react'
import { motion } from 'framer-motion'
import PhoneFrame from '../wa/PhoneFrame.jsx'
import ChatList from '../wa/ChatList.jsx'
import ChatHeader from '../wa/ChatHeader.jsx'
import Avatar from '../wa/Avatar.jsx'
import MessageBubble from '../wa/MessageBubble.jsx'
import Composer from '../wa/Composer.jsx'
import Icon from '../Icons.jsx'
import { spring } from '../wa/motion.js'
import DocumentView from './DocumentView.jsx'
import { chats, chatName, searchResults } from './chatData.js'

const businessDate = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeZone: 'UTC' })

export default function StoryPhone({ state, actions = {} }) {
  const list = useRef(null)
  const messages = state.messages[state.chat] || []
  const contact = state.chats?.find(chat => chat.id === state.chat)
  const pinned = state.v6 && messages.find(message => message.kind === 'pinned')
  const name = contact?.name || chatName(state.chat)
  const status = state.v6 ? (state.busy ? 'Sending…' : 'Writing as ' + (state.chat === 'owner' ? 'Verma ji' : name)) : (state.busy ? 'typing…' : 'online')
  const screen = state.screen
  useLayoutEffect(() => {
    if (list.current) list.current.scrollTop = list.current.scrollHeight
  }, [messages, state.micHeld, screen, state.chat, state.doc, state.draft, state.cards])
  const Panel = state.capture ? 'div' : motion.div
  const animation = state.capture ? {} : { initial: { opacity: .55, x: 30 }, animate: { opacity: 1, x: 0 }, transition: spring }
  const key = screen === 'chat' ? screen + state.chat : screen
  return <PhoneFrame label="Verma ji’s Android phone">
    <div className="display-area">
      <Panel key={key} {...animation} data-chat={state.chat} className="screen-content" data-screen={state.doc ? undefined : screen}>
        {screen === 'list' && <ChatList chats={state.chats || chats} onOpen={actions.openChat} onSearch={actions.search} loading={state.loading} local={state.v6}/>}
        {screen === 'search' && <div className="search-screen"><header><button onClick={actions.back} aria-label="Back to chats"><Icon name="back"/></button><span>{state.query}</span><Icon name="search"/></header><h3>Messages</h3>{searchResults.map(([id, day]) => {
          const chat = chats.find(c => c.id === id)
          return <button className="result" key={id} onClick={() => actions.openChat?.(id)}><Avatar capture={state.capture} id={id}/><div><strong>{chat.name}</strong><p>{chat.preview.split('kal').map((s,i) => <span key={i}>{i > 0 && <mark>kal</mark>}{s}</span>)}</p></div><time>{day}</time></button>
        })}</div>}
        {screen === 'chat' && <>
          <ChatHeader capture={state.capture} name={name} avatar={state.chat === 'owner' ? 'bot' : state.chat} status={status} onBack={actions.back} backDisabled={state.v6 && state.busy} local={state.v6}/>
          {pinned && <details className="munshi-summary">
            <summary><Icon name="pin" size={16}/> Order summary</summary>
            <div><MessageBubble message={pinned} portrait/></div>
          </details>}
          <div className="wa-conversation">
            {(!state.cards.length || state.row !== 3) && <div className="wa-messages" ref={list} onLoad={() => { if (list.current) list.current.scrollTop = list.current.scrollHeight }}><div className="wa-date">{state.v6 ? businessDate.format(new Date(state.demoToday + 'T00:00:00Z')) : 'TODAY'}</div>
              {state.v6 && !messages.some(message => message !== pinned) && <p className="wa-empty">{state.loading ? 'Loading chat…' : 'No messages yet.'}</p>}
              {!state.v6 && !messages.length && state.chat === 'owner' && <div className="contact-intro"><Avatar capture={state.capture} id="bot" size={60}/><strong>Maal Kab Aayega</strong></div>}
              {messages.filter(message => message !== pinned).map(m => <MessageBubble key={m.id} message={m} sampleUrls={state.sampleUrls} capture={state.capture} portrait={state.v6} onDoc={actions.openDoc}/>)}
              {state.slip && <figure className="weigh-slip"><img src="/img/docs/weigh-slip.webp" alt="Weigh slip"/><figcaption>{state.slip.received_qty.toLocaleString('en-IN')} {state.slip.unit}</figcaption></figure>}
            </div>}
            {state.cards.length > 0 && <div className="vendor-cards">{state.cards.map(c => <Panel key={c.chat_id} {...animation}><header><Avatar capture={state.capture} id={c.chat_id} size={34}/><div><strong>{chatName(c.chat_id)}</strong><small>Agent → vendor</small></div></header><p>{c.text}<Icon name="check" size={16}/></p></Panel>)}</div>}
            <Composer state={state} {...actions.composer}/>
          </div>
        </>}
      </Panel>
      {state.doc && <Panel className="doc-overlay" key={state.doc} {...animation}><DocumentView state={state} onClose={actions.closeDoc}/></Panel>}
    </div>
  </PhoneFrame>
}
