// Local HTTP double for the v5 contract. The browser bundle never imports it.
import { createServer } from 'node:http'
import { readFile, stat } from 'node:fs/promises'
import { pathToFileURL } from 'node:url'
import { orders } from '../mock/fixtures.mjs'

const voice = (chat, sample_id) => ({ id: sample_id, chat, call: (['owner', 'store'].includes(chat) ? chat : 'vendor') + '_voice', payload: { sample_id } })
const doc = kind => ({ id: kind, chat: 'gupta', call: 'document', payload: { kind, ref: 'G-118' } })
export const manifest = [voice('owner', 'owner_ask_status'), voice('gupta', 'gupta_dispatched'), doc('challan'),
  voice('sharma', 'sharma_tomorrow'), voice('owner', 'owner_urge_sharma'), voice('store', 'store_received'), doc('invoice'), voice('owner', 'owner_revised_bill')]
const transcripts = {
  owner_ask_status: 'गुप्ता का कॉइल कब आएगा? शर्मा के नट भी देख लो।',
  gupta_dispatched: 'हाँ सर, कॉइल निकल गई। गाड़ी एम एच बारह ए बी चार पाँच दो एक।',
  sharma_tomorrow: 'सर, नट कल सुबह निकलेंगे। रविवार को पहुँच जाएँगे।',
  owner_urge_sharma: 'शर्मा को बोलो आज ही निकालो।',
  store_received: 'चार सौ इक्यावन की कॉइल आ गई। तौल में दो हज़ार किलो।',
  owner_revised_bill: 'गुप्ता से रिवाइज़्ड बिल मंगाओ।',
}

export function mockApi({ rate = 68, onTime = false, narration, samples, files = [] } = {}) {
  let threads, pos, seq, invoice
  const writes = []
  function reset() {
    threads = Object.fromEntries(['owner', 'gupta', 'sharma', 'patel', 'store'].map(id => [id, []]))
    pos = structuredClone(orders)
    invoice = null
    seq = 0
    add('owner', 'bot', 'pinned', 'Aaj ka hisaab')
  }
  function add(chat_id, sender, kind, text, extra = {}) {
    const m = { id: ++seq, chat_id, sender, kind, text, ...extra }
    threads[chat_id].push(m)
    return m
  }
  reset()
  function submit(chat, call, input) {
    const routed = [], owner_messages = []
    const coil = pos.find(p => p.po_number === 451).lines[0]
    const owner = (kind, text) => owner_messages.push(add('owner', 'bot', kind, text))
    const route = (chat_id, text) => routed.push(add(chat_id, 'agent', 'text', text))
    const summary = text => { threads.owner[0].text = text; owner_messages.push(threads.owner[0]) }
    if (call === 'document') {
      const bill = input.kind === 'invoice'
      const record = { po_number: 451, unit: 'kg', item: 'CR coil', qty: 2000, source: 'structured upload',
        ...(bill ? { invoice_no: input.ref, rate, image: '/img/docs/invoice-g118.webp' } : { challan_no: input.ref, image: '/img/docs/challan-gupta.webp' }) }
      const message = add(chat, 'user', 'image', (bill ? 'Bill ' : 'Challan ') + input.ref, { meta: { image: record.image, source: record.source } })
      if (bill) {
        invoice = record
        const excess = (rate - coil.rate) * (coil.received_qty || record.qty)
        coil.invoice_status = excess > 0 ? 'under_review' : 'matched'
        owner(excess > 0 ? 'alert' : 'text', excess > 0
          ? 'Gupta ke bill G-118 mein Rs ' + rate + '/kg hai. PO 451 mein Rs ' + coil.rate + '/kg tha. 2,000 kg pe Rs ' + excess.toLocaleString('en-IN') + ' zyada, GST se pehle.'
          : 'Bill G-118: rate PO ke barabar (Rs ' + rate + '/kg).')
        summary('Gupta 451 · 2,000 kg · ' + coil.invoice_status)
      }
      return { message, record, owner_messages, alerts: owner_messages.filter(m => m.kind === 'alert') }
    }
    if (call === 'text') return { message: add(chat, 'user', 'text', input.text) }
    if (input.audio) return { source: 'no_key', transcript: null, hint: 'GROQ_API_KEY not set; use a sample clip' }
    const sample = input.sample_id, transcript = transcripts[sample]
    if (!transcript || !manifest.some(s => s.chat === chat && s.payload.sample_id === sample)) throw new Error('Unknown sample')
    const message = add(chat, 'user', 'voice', transcript, { transcript, duration_s: 3.8, meta: { sample: true, sample_id: sample } })
    switch (sample) {
      case 'owner_ask_status':
        route('gupta', '451 wali coil nikli? Gaadi number bhejna.')
        route('sharma', '448 ke nut kab nikalenge?')
        owner('text', 'Gupta aur Sharma se pooch raha hoon.')
        break
      case 'gupta_dispatched':
        Object.assign(coil, { status: 'dispatched', vehicle: 'MH12 AB 4521' })
        summary('Gupta 451 · Dispatched · ' + coil.vehicle)
        break
      case 'sharma_tomorrow': {
        const nut = pos.find(p => p.po_number === 448).lines[0]
        Object.assign(nut, { arrival_date: onTime ? nut.due_date : '2026-11-29', arrival_reported: 1 })
        if (!onTime) owner('alert', 'Sharma 448: nut ravivaar ko aayenge. Chahiye: Sat 28 Nov. Ek din late.')
        summary(threads.owner[0].text + '\nSharma 448 · ' + nut.arrival_date)
        break
      }
      case 'owner_urge_sharma': route('sharma', '448 ke nut aaj hi nikaal do.'); break
      case 'store_received':
        Object.assign(coil, { status: 'received', received_qty: 2000, short_qty: 0 })
        owner('text', 'Gupta 451: coil aa gayi. Tol ka parcha: 2,000 kg.')
        summary('Gupta 451 · Received · 2,000 kg')
        break
      case 'owner_revised_bill':
        if (invoice?.rate > coil.rate) {
          route('gupta', '451 ka rate ' + coil.rate + ' tha, bill G-118 mein ' + invoice.rate + ' hai. Revised bill bhej do.')
          owner('text', 'Gupta se naya bill maanga hai.')
        } else owner('text', 'Revised bill ki zaroorat nahi.')
    }
    return { message, transcript, source: 'sample', key_set: false, routed, owner_messages, alerts: owner_messages.filter(m => m.kind === 'alert') }
  }
  async function handle(req) {
    const send = (status, value) => Response.json(value, { status })
    try {
      const path = new URL(req.url).pathname
      if (path === '/audio/story/manifest.json' || path === '/media/samples/manifest.json') {
        const story = path.startsWith('/audio')
        const entries = story ? narration : samples
        return send(200, entries ?? JSON.parse(await readFile(new URL(story ? '../public/audio/story/manifest.json' : '../../backend/media/samples/manifest.json', import.meta.url), 'utf8')))
      }
      const audio = /^\/(audio\/story|media\/samples)\/([\w.-]+\.mp3)$/.exec(path)
      if (audio && ['HEAD', 'GET'].includes(req.method)) {
        if (files.includes(path)) return new Response(req.method === 'HEAD' ? null : path, { headers: { 'Content-Type': 'audio/mpeg' } })
        const dir = audio[1] === 'audio/story' ? '../public/audio/story/' : '../../backend/media/samples/'
        const file = new URL(dir + audio[2], import.meta.url)
        const info = await stat(file).catch(() => null)
        if (!info) return send(404, {})
        return new Response(req.method === 'HEAD' ? null : await readFile(file), {
          headers: { 'Content-Type': 'audio/mpeg', 'Content-Length': String(info.size) },
        })
      }
      if (req.method === 'GET' && path === '/api/story/manifest') return send(200, manifest)
      if (req.method === 'GET' && path === '/api/pos') return send(200, pos)
      if (req.method === 'POST' && path === '/api/demo/reset') { writes.push({ path }); reset(); return send(200, { ok: true }) }
      const [, chat, call] = /^\/api\/chats\/(\w+)\/(messages|document|voice|text)$/.exec(path) || []
      if (!threads[chat]) return send(404, {})
      if (req.method === 'GET' && call === 'messages') return send(200, threads[chat])
      if (req.method !== 'POST' || call === 'messages') return send(405, {})
      const input = call === 'voice' ? Object.fromEntries(await req.formData()) : await req.json()
      writes.push({ path, input })
      return send(200, submit(chat, call, input))
    } catch (e) { return send(400, { error: e.message }) }
  }
  return { handle, writes }
}
export function mockServer(options) {
  const { handle, writes } = mockApi(options)
  const server = createServer(async (req, res) => {
    const response = await handle(new Request('http://localhost' + req.url, { method: req.method, headers: req.headers,
      ...(req.method === 'POST' && { body: req, duplex: 'half' }) }))
    res.writeHead(response.status, Object.fromEntries(response.headers))
    res.end(Buffer.from(await response.arrayBuffer()))
  })
  return { server, writes }
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  mockServer().server.listen(3012, '127.0.0.1', () => console.log('v5 development API on http://127.0.0.1:3012'))
}
