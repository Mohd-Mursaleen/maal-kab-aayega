// Development server only. This module is never imported by the player.
const text = (id, chat, call, text) => ({ id, chat, call, payload: call === 'vendor_text' ? { text, fixture: true } : { text } })
const doc = (id, kind) => ({ id, chat: 'gupta', call: 'document', payload: { kind, fixture: 'G-118' } })
export const manifest = [
  text('ask', 'owner', 'owner_text', 'Gupta se pooch coil nikli kya. Sharma ke nut bhi dekh lena.'),
  text('gupta-truck', 'gupta', 'vendor_text', 'nikli sir MH12 AB 4521'),
  doc('challan', 'challan'),
  text('sharma-eta', 'sharma', 'vendor_text', 'sir kal subah niklega, ravivaar ko pahunchega'),
  text('patel_ready', 'patel', 'vendor_text', '800 peti ready hai, pickup aapka'),
  text('urge', 'owner', 'owner_text', 'Sharma ko bolo aaj hi nikaalo.'),
  text('receipt', 'store', 'store_text', '451 ki coil aa gayi, tol me 2000 kg'),
  doc('invoice', 'invoice'),
  text('revise', 'owner', 'owner_text', 'Gupta se revised bill mangao.'),
]
const po = (po_number, chat_id, supplier, due_date, lines) => ({ po_number, chat_id, supplier, due_date, lines: lines.map(([item, qty, unit, rate]) => ({ item, qty, unit, rate, received_qty: 0, status: 'open', due_date })) })
export const orders = [
  po(448, 'sharma', 'Sharma Fasteners', '2026-11-28', [['nut 6x6', 5000, 'pcs', 1.20], ['washer M6', 2000, 'pcs', .40]]),
  po(451, 'gupta', 'Gupta Steel', '2026-11-27', [['CR coil', 2000, 'kg', 62]]),
  po(452, 'gupta', 'Gupta Steel', '2026-12-01', [['HR sheet', 1000, 'kg', 58]]),
  po(455, 'patel', 'Patel Packaging', '2026-11-29', [['carton', 800, 'pcs', 18]]),
  po(456, 'patel', 'Patel Packaging', '2026-12-02', [['carton', 300, 'pcs', 18]]),
]
