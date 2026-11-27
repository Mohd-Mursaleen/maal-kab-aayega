// The presentation is data. API turns stay here so the story is auditable.
const step = (type) => (payload = {}) => ({ type, ...payload })
const show = step('show'), hide = (panel) => ({ type: 'hide', panel }), board = step('board')
const bubble = step('bubble'), send = step('send'), playSample = step('playSample'), replies = step('replies')
const caption = step('caption'), callout = step('callout'), chips = step('chips'), typing = step('typing')
const wait = (ms) => ({ type: 'wait', ms })
export const AUTO_GAP_MS = 350
const image = (id, senderName, file, text) => bubble({ phone: 'intro', message: { id, sender: 'bot', senderName, kind: 'image', image: file, caption: text } })
const text = (id, senderName, content, extra = {}) => bubble({ phone: 'intro', message: { id, sender: 'bot', senderName, kind: 'text', text: content, ...extra } })
export const introChats = [
  { id: 'purchase', name: 'Purchase Dept 🏭', avatar: 'purchase', pinned: true, muted: true, preview: 'Sharma: ➡️ Forwarded: challan', unread: 3, time: '10:42' },
  { id: 'sharma', name: 'Sharma Fasteners', previewKind: 'voice', duration: '0:14', unread: 3, time: '10:42' },
  { id: 'gupta', name: 'Gupta Steel', previewKind: 'voice', duration: '0:31', unread: 2, time: '10:41' },
  { id: 'patel', name: 'Patel Packaging', preview: 'maal kal pakka 👍', unread: 4, time: '10:39' },
  { id: 'transport', name: 'Jai Mata Di Transport', preview: 'Bhai gaadi nikal gayi', unread: 1, time: '10:38' },
  { id: 'store', name: 'Stores Team', avatar: 'store', previewKind: 'image', time: '10:36', muted: true },
  { id: 'accounts', name: 'Rahul (Accounts)', avatar: 'manager', preview: 'Sir payment?', unread: 2, time: '10:34' },
  { id: 'manager', name: 'Mehta Sir', preview: 'Line 2 ka update bhejo', time: '10:31' },
  { id: 'khan', name: 'Khan Tools', avatar: 'sharma', preview: 'invoice bhej diya sir', time: '10:28' },
  { id: 'bharat', name: 'Bharat Bearings', avatar: 'gupta', preview: '🙏 OK sir', time: '10:19' },
  { id: 'line2', name: 'Line 2 maintenance', avatar: 'purchase', muted: true, preview: 'Coil kitne baje tak?', unread: 5, time: '10:12' },
  { id: 'mummy', name: 'Mummy ❤️', avatar: 'patel', preview: 'Khana kha liya?', time: '09:57' },
]
export const chapters = [
  { id: 'intro', title: 'The daily chaos', caption: "A factory buyer’s WhatsApp, 10:42 on a Friday", sub: 'Har PO ka update voice note mein aata hai.', steps: [
    show({ phone: 'intro', side: 'solo', screen: 'list' }), wait(900), { type: 'inbox', count: 9, move: 'transport' }, wait(900), { type: 'inbox', count: 14, move: 'sharma' }, wait(900),
    show({ phone: 'intro', side: 'solo', screen: 'group' }), wait(600),
    image('nuts', 'Stores Team', 'nuts', '6x6 ke dabbe ready hain'), wait(600), image('cartons', 'Patel Packaging', 'cartons', 'packing ho gaya ✅'), wait(600),
    image('challan', 'Sharma Fasteners', 'challan', 'PO 448 challan'), wait(400),
    bubble({ phone: 'intro', message: { id: 'intro-voice-1', sender: 'bot', senderName: 'Sharma Fasteners', avatar: 'sharma', kind: 'voice', duration: 14, showTranscript: false, audio_url: '/media/samples/01_sharma_update.mp3' } }), wait(400),
    text('payment', 'Rahul (Accounts)', 'Sir payment?'), wait(400), image('truck', 'Jai Mata Di Transport', 'truck', 'gaadi nikal gayi 🚚'), wait(400),
    bubble({ phone: 'intro', message: { id: 'invoice', sender: 'bot', senderName: 'Gupta Steel', forwarded: true, kind: 'document' } }), wait(400),
    bubble({ phone: 'intro', message: { id: 'intro-voice-2', sender: 'bot', senderName: 'Gupta Steel', avatar: 'gupta', kind: 'voice', duration: 31, showTranscript: false, audio_url: '/media/samples/05_gupta_delay.mp3' } }), wait(400),
    text('pakka', 'Patel Packaging', 'maal kal pakka 👍'), wait(400), image('coil', 'Gupta Steel', 'coil', ''), wait(900),
    text('mehta', 'Mehta Sir', 'Sharma ka maal kab aayega??', { reactions: true }), typing({ phone: 'intro', on: true, status: 'Mehta Sir is typing…' }), wait(1000),
    caption({ text: 'Factories run purchase orders on WhatsApp voice notes.', sub: 'Koi Excel mein nahi likhta, toh kisi ko pata nahi maal kab aayega.' }), wait(2000), typing({ phone: 'intro', on: false }), { type: 'title' }, wait(2000),
  ] },
  { id: 'supplier', title: '1 · Voice note', caption: 'Step 1 · The supplier sends a voice note from the truck', sub: 'Sharma ji bolte hain, likhte nahi.', expected: 'Sir, PO 448 ka maal kal subah niklega, 6x6 ke 5000 nut, washer parso bhejunga.', chat: 'sharma', sample: '01_sharma_update', steps: [
    hide('intro'), show({ phone: 'sharma', side: 'solo' }), send({ chat: 'sharma', sample: '01_sharma_update', defer: true }), playSample({ sample: '01_sharma_update' }), callout({ target: 'voice-sharma', text: 'voice note, no typing' }), wait(500),
  ] },
  { id: 'understands', title: '2 · Read back', caption: 'Step 2 · The bot reads it back before saving', sub: 'Galat save nahi hota: pehle sun, phir confirm.', steps: [
    typing({ phone: 'sharma', on: true }), wait(400), typing({ phone: 'sharma', on: false }), replies({ sample: '01_sharma_update' }),
    chips({ from: 'transcript', items: ['PO 448', '5,000 nut 6x6', 'kal subah', 'washer parso', 'due 28 → late'] }), callout({ target: 'transcript', text: 'understood from speech' }), wait(1000),
  ] },
  { id: 'confirm', title: '3 · Confirm & save', caption: 'Step 3 · One “haan” and the PO board updates itself', sub: 'Zero typing. Board apne aap update.', chat: 'sharma', sample: '02_sharma_yes', expected: 'Haan sir, sahi hai.', steps: [
    send({ chat: 'sharma', sample: '02_sharma_yes' }), board({ show: true, highlight: [448] }), callout({ target: 'po-448-item', text: 'PO 448 updated' }), wait(700), callout({ target: 'po-448-washer', text: 'Manager alerted' }), wait(700),
  ] },
  { id: 'missing', title: '4 · Missing info', caption: 'Step 4 · It asks for what is missing', sub: 'Gaadi number aur bill, awaaz se.', chat: 'sharma', sample: '03_sharma_vehicle', expected: 'MH12 AB 4521, bill shaam ko.', steps: [
    board({ show: false, tab: true }), wait(300), send({ chat: 'sharma', sample: '03_sharma_vehicle' }), chips({ from: 'transcript', items: ['MH12 AB 4521', 'bill shaam ko'] }), board({ show: true, highlight: [448] }),
    bubble({ phone: 'sharma', message: { id: 'sharma-truck', kind: 'image', sender: 'user', image: 'truck', caption: 'gaadi nikal gayi 🚚' } }), callout({ target: 'vehicle', text: 'vehicle noted' }), wait(900),
  ] },
  { id: 'store', title: '5 · Just ask', caption: 'Step 5 · The store keeper just asks', sub: 'Godown se, bina app khole.', chat: 'store', sample: '04_store_today', expected: 'Aaj kaunsa maal aana hai?', steps: [
    board({ show: false, tab: false }), hide('sharma'), show({ phone: 'store', side: 'solo' }), send({ chat: 'store', sample: '04_store_today' }), { type: 'arrivals', phone: 'store' }, callout({ target: 'arrivals', text: 'answered in {latency} ms' }), wait(1600),
  ] },
  { id: 'delay', title: '6 · Delay alert', caption: 'The supplier reports a delay. The bot checks the date.', sub: 'Coil Monday ko aayega. Pehle supplier se pakka karte hain.', chat: 'gupta', sample: '05_gupta_delay', expected: 'Coil Monday se pehle nahi ho payega.', steps: [
    hide('store'), show({ phone: 'gupta', side: 'solo' }), send({ chat: 'gupta', sample: '05_gupta_delay' }), caption({ text: 'The supplier confirms Monday.', sub: 'Haan ji, Monday ko pakka.' }), send({ chat: 'gupta', sample: '05b_gupta_yes' }), show({ phone: 'manager', side: 'right' }), { type: 'managerAlert' }, callout({ target: 'manager-alert', text: 'alert: line 2 at risk on Monday' }), wait(1000),
  ] },
  { id: 'summary', title: '7 · Daily hisaab', caption: 'Step 7 · Every morning, the day’s hisaab is pinned', sub: 'Due today, late, bill pending: ek jagah.', chat: 'store', sample: '04d_store_received', expected: 'PO 448 ka maal aa gaya, 4800 nut.', steps: [
    hide('gupta'), { type: 'summary', expanded: true }, wait(2000), caption({ text: 'The store keeper reports what reached the gate.', sub: '5,000 nut mangaye the. Kitne aaye?' }), show({ phone: 'store', side: 'left' }), send({ chat: 'store', sample: '04d_store_received' }), hide('manager'), board({ show: true, highlight: [448] }), { type: 'receiptCaption', board: true }, callout({ target: 'short', text: '{short} short at the gate' }), wait(1200),
  ] },
  { id: 'close', title: 'The whole picture', caption: 'Zero typing. Every voice note becomes PO status.', sub: 'Bolo, confirm karo, hisaab tayyar.', steps: [
    hide('store'), hide('manager'), hide('gupta'), hide('sharma'), board({ show: true, highlight: [], full: true }), { type: 'close' }, wait(5000),
  ] },
]
