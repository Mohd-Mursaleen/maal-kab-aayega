import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import Icon from '../Icons.jsx'
import { api } from '../story/api.js'
import DocumentView from '../story/DocumentView.jsx'
import PhoneFrame from '../wa/PhoneFrame.jsx'
import ChatHeader from '../wa/ChatHeader.jsx'
import Composer from '../wa/Composer.jsx'
import MessageBubble from '../wa/MessageBubble.jsx'
import { avatarUrl } from '../wa/Avatar.jsx'
import { captureContract, shots } from './shots.js'
import './capture.css'

async function snapshot(previous, ids) {
  const [state, threads] = await Promise.all([
    api.state(),
    Promise.all([...new Set(ids)].map(async id => [id, await api.messages(id)])),
  ])
  return { state, messages: { ...previous, ...Object.fromEntries(threads) } }
}

async function replay(signal) {
  const seed = await api.reset('v6')
  signal.throwIfAborted()
  const manifest = await api.manifest('v6')
  const initial = await snapshot({}, seed.chats.map(chat => chat.id))
  const turns = []
  let previous = initial
  for (const step of manifest) {
    signal.throwIfAborted()
    const result = await api.step(step)
    const message = result.message || result.user_message
    if (!message) throw new Error('Missing input at ' + step.id)
    const current = await snapshot(previous.messages, ['owner', step.chat, ...(result.routed || []).map(route => route.chat_id)])
    if (!current.messages[step.chat].some(saved => saved.id === message.id)) {
      throw new Error('Input missing from chat history at ' + step.id)
    }
    turns.push({ step, result, snapshot: current })
    previous = current
  }
  if (shots.some(shot => !turns.some(turn => turn.step.id === shot.after))) {
    throw new Error('The capture timeline is missing an API step.')
  }
  return { initial, turns }
}

async function prepareImages(model) {
  if (window.Image.prototype.decode) {
    const images = new Set([
      '/img/wa-doodle.webp', ...['bot', 'gupta', 'sharma', 'store'].map(avatarUrl),
      ...model.turns.map(({ result }) => result.record?.image).filter(Boolean),
    ])
    await Promise.all([...images].map(async src => {
      const image = new window.Image()
      image.src = src
      await image.decode()
    }))
  }
  await document.fonts?.ready
}

const formatDate = value => new Intl.DateTimeFormat('en-GB', {
  day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC',
}).format(new Date(value))
const number = value => Number(value).toLocaleString('en-IN')

function Bill({ invoice, vendor }) {
  return <div className="document-screen" data-screen="bill">
    <header className="viewer-header"><Icon name="pdf" size={21}/> Bill {invoice.invoice_no}</header>
    <div className="sheet">
      <h2>{vendor}</h2>
      <p className="paper-vendor">{formatDate(invoice.date)} · PO {invoice.po_number}</p>
      <dl className="bill-fields">
        <div><dt>Item</dt><dd>{invoice.item}</dd></div>
        <div><dt>Quantity</dt><dd>{number(invoice.qty)} {invoice.unit}</dd></div>
        <div><dt>Basic rate</dt><dd>₹{number(invoice.rate)}/{invoice.unit}</dd></div>
        <div><dt>GST</dt><dd>{number(invoice.gst_percent)}%</dd></div>
      </dl>
      <div className="doc-source"><span className="upload-label">{invoice.source}</span></div>
    </div>
  </div>
}

export default function MunshiCapture() {
  const [preview, setPreview] = useState(null)
  const [started, setStarted] = useState(false)
  const [model, setModel] = useState(null)
  const [shot, setShot] = useState(shots[0])
  const [error, setError] = useState('')
  const list = useRef(null)
  const run = useRef(null)
  useEffect(() => {
    let active = true
    window.__storyReady = false
    api.replayPreview().then(counts => {
      if (active) setPreview(counts)
    }).catch(err => { if (active) setError(err.message) })
    return () => {
      active = false
      run.current?.abort()
      delete window.__storyReady
      delete window.__seek
      delete window.__storyEvidence
      delete window.__storyTimeline
    }
  }, [])

  async function startReplay() {
    if (!preview || run.current) return
    const controller = new AbortController()
    run.current = controller
    setStarted(true)
    try {
      const evidence = await replay(controller.signal)
      await prepareImages(evidence)
      if (controller.signal.aborted) return
      flushSync(() => setModel(evidence))
      window.__storyEvidence = evidence
      window.__storyTimeline = captureContract
      window.__seek = seconds => {
        if (!Number.isFinite(seconds)) throw new TypeError('Seek time must be finite seconds.')
        const next = shots.findLast(item => item.t <= Math.max(0, seconds))
        flushSync(() => setShot(next))
      }
      window.__storyReady = true
    } catch (err) {
      if (!controller.signal.aborted) setError(err.message)
    }
  }

  useLayoutEffect(() => {
    if (list.current) list.current.scrollTop = list.current.scrollHeight
  }, [model, shot])

  if (!model) return <main className="v6-capture">
    <section className="munshi-start v6-replay-start" aria-labelledby="v6-replay-title">
      <h1 id="v6-replay-title">Prerecorded demo replay</h1>
      {error ? <p id="v6-replay-notice" role="alert">{error}. Refresh to check the current demo history.</p> :
        started ? <p role="status">Loading Munshi…</p> :
        preview ? <p id="v6-replay-notice">Starting the replay will erase{' '}
          {number(preview.message_count)} saved {preview.message_count === 1 ? 'message' : 'messages'} and{' '}
          {number(preview.po_count)} purchase {preview.po_count === 1 ? 'order' : 'orders'}, including saved receipts and bill checks, from the local demo.</p> :
          <p id="v6-replay-notice" role="status">Checking the current demo history…</p>}
      {!started && <button id="start-demo-replay" className="munshi-primary" type="button"
        aria-describedby="v6-replay-notice" disabled={!preview || Boolean(error)} onClick={startReplay}>Start demo replay</button>}
      <a href="/">Back to Home</a>
    </section>
  </main>
  const turnIndex = model.turns.findIndex(turn => turn.step.id === shot.after)
  const { state, messages } = model.turns[turnIndex].snapshot
  const contact = state.chats.find(chat => chat.id === shot.chat)
  const thread = shot.id === 'summary' ? [state.pinned] :
    messages[shot.chat].filter(message => message.kind !== 'pinned').slice(-5)
  const invoice = model.turns.slice(0, turnIndex + 1).find(turn => turn.step.id === 'invoice')?.result.record
  const gate = model.turns.find(turn => turn.step.id === 'gate')
  const poNumber = gate.result.owner_messages.find(message => message.meta?.received_date)?.meta.po_number
  return <main className="v6-capture capture" data-shot={shot.id}>
    <PhoneFrame label="Verma ji’s Android phone">
      <div className="display-area" data-chat={contact.id}>
        <ChatHeader name={contact.name} avatar={contact.kind === 'owner' ? 'bot' : contact.id} status={null} capture/>
        <div className="wa-conversation">
          <div className="wa-messages" ref={list} onLoad={() => { if (list.current) list.current.scrollTop = list.current.scrollHeight }}>
            <div className="wa-date">{formatDate(state.demo_today)}</div>
            {thread.map(message => <MessageBubble key={message.id} message={message} portrait capture/>)}
          </div>
          <Composer state={{ chat: contact.id }}/>
        </div>
        {shot.doc && <div className="doc-overlay">
          {shot.doc === 'bill' ? <Bill invoice={invoice} vendor={contact.name}/> :
            <DocumentView state={{ doc: shot.doc, pos: state.pos, invoice, poNumber, reveal: 'delta' }}/>}
        </div>}
      </div>
    </PhoneFrame>
  </main>
}
