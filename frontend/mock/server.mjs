import http from 'node:http'
import { pathToFileURL } from 'node:url'
import { manifest, orders } from './fixtures.mjs'
if (process.env.NODE_ENV === 'production') throw new Error('This fixture server is for local development.')
let threads, pos, seq, summary, bill
function reset() {
  threads = Object.fromEntries(['owner', 'gupta', 'sharma', 'patel', 'store'].map(id => [id, []]))
  pos = structuredClone(orders)
  seq = 0
  summary = new Map()
  bill = null
  return { ok: true }
}
reset()
function add(chat_id, sender, kind, text, meta = {}) {
  const message = { id: ++seq, chat_id, sender, kind, text, speech_text: text, meta }
  threads[chat_id].push(message)
  return message
}
function pinned() {
  let message = threads.owner.find(m => m.kind === 'pinned')
  const body = [...summary.values()].join('\n')
  if (message) message.text = message.speech_text = body
  else message = add('owner', 'agent', 'pinned', body)
  return message
}
function reply(chat, call, data) {
  const coil = pos.find(p => p.po_number === 451).lines[0]
  if (chat === 'owner') {
    const user_message = add(chat, 'user', 'text', data.text)
    const owner_messages = []
    const routed = []
    const route = (chat_id, text) => { add(chat_id, 'agent', 'text', text); routed.push({ chat_id, text }) }
    if (/revised/i.test(data.text) && bill) {
      if (bill.rate > coil.rate) {
        route('gupta', '451 ka rate ' + coil.rate + ' tha, bill G-118 mein ' + bill.rate + ' hai. Revised bill bhej do.')
        owner_messages.push(add(chat, 'bot', 'text', 'Gupta se naya bill maanga hai.'))
      } else owner_messages.push(add(chat, 'bot', 'text', 'Bill G-118: revised bill ki zaroorat nahi.'))
    }
    else if (/aaj hi/i.test(data.text)) route('sharma', '448 ke nut aaj hi nikaal do, kal line pe chahiye.')
    else if (/gupta|sharma/i.test(data.text) && !/revised/i.test(data.text)) {
      if (/gupta/i.test(data.text)) route('gupta', '451 wali coil nikli? Gaadi number bhejna.')
      if (/sharma/i.test(data.text)) route('sharma', '448 ke nut kab nikalenge?')
    } else add('owner', 'agent', 'text', [...summary.values()].join('\n') || 'Aaj Gupta Steel ki CR coil aani hai, PO 451.')
    return { user_message, owner_messages, routed }
  }
  const owner_messages = []
  let record, message
  if (call === 'document') {
    const invoice = data.kind === 'invoice'
    record = { po_number: 451, item: 'CR coil', qty: 2000, unit: 'kg', source: 'fixture (no OCR)', ...(invoice
      ? { invoice_no: 'G-118', rate: Number(process.env.MOCK_BILL_RATE || 68), image: '/img/docs/invoice-g118.webp' }
      : { challan_no: 'GS/1142', image: '/img/docs/challan-gupta.webp' }) }
    message = add(chat, 'user', 'image', invoice ? 'Bill G-118' : 'Challan GS/1142', { fixture: true, image: record.image })
    if (invoice) {
      bill = record
      const excess = (bill.rate - coil.rate) * (coil.received_qty || bill.qty)
      const text = excess > 0 ? 'Gupta ke bill G-118 mein Rs ' + bill.rate + '/kg hai. PO 451 mein Rs ' + coil.rate + '/kg tha. ' + (coil.received_qty || bill.qty).toLocaleString('en-IN') + ' kg pe Rs ' + excess.toLocaleString('en-IN') + ' zyada, GST se pehle.' : 'Bill G-118: rate PO ke barabar (Rs ' + coil.rate + '/kg).'
      owner_messages.push(add('owner', 'agent', excess > 0 ? 'alert' : 'text', text))
      summary.set('gupta', '*Gupta 451* coil aa gayi, tol mein 2,000 kg. ' + (excess > 0 ? 'Bill under review.' : text))
    }
  } else {
    message = add(chat, 'user', 'text', data.text, { fixture: true })
    if (chat === 'gupta') summary.set(chat, '*Gupta 451* gaadi nikli, MH12 AB 4521. Pahunchne ka time nahi bataya.')
    if (chat === 'sharma') {
      summary.set(chat, '*Sharma 448* nut kal subah niklenge, ravivaar ko pahunchenge.')
      owner_messages.push(add('owner', 'agent', 'alert', '*Sharma 448*: nut ravivaar ko aayenge. Chahiye: Sat 28 Nov. Ek din late.'))
    }
    if (chat === 'patel') summary.set(chat, '*Patel 455* 800 peti ready, pickup aapka.')
    if (chat === 'store') {
      coil.received_qty = 2000
      coil.status = 'received'
      summary.set('gupta', '*Gupta 451* coil aa gayi, tol mein 2,000 kg.')
      owner_messages.push(add('owner', 'bot', 'text', 'Gupta 451: coil aa gayi. Tol ka parcha: 2,000 kg.'))
    }
  }
  owner_messages.push(pinned())
  return { message, record, owner_messages }
}
export const fixtureServer = http.createServer(async (req, res) => {
  const send = (code, json) => { res.writeHead(code, { 'Content-Type': 'application/json' }); res.end(JSON.stringify(json)) }
  try {
    if (req.method === 'POST' && req.url === '/api/demo/reset') return send(200, reset())
    if (req.method === 'GET' && req.url === '/api/story/manifest') return send(200, manifest)
    if (req.method === 'GET' && req.url === '/api/pos') return send(200, pos)
    const [, chat, call] = /^\/api\/chats\/(\w+)\/(text|document|messages)$/.exec(req.url) || []
    if (!threads[chat]) return send(404, { error: 'Unknown chat or route' })
    if (req.method === 'GET' && call === 'messages') return send(200, threads[chat])
    if (req.method !== 'POST' || call === 'messages') return send(405, {})
    let body = ''
    for await (const chunk of req) body += chunk
    return send(200, reply(chat, call, JSON.parse(body)))
  } catch (error) { send(400, { error: error.message }) }
})
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  fixtureServer.listen(3012, '127.0.0.1', () => console.log('Development fixture API on http://127.0.0.1:3012'))
}
