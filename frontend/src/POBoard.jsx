import { motion } from 'framer-motion'
import Icon from './Icons.jsx'
import VehicleChip from './wa/VehicleChip.jsx'
import { dayLabel, formatNumber, relativeDate } from './api.js'
export default function POBoard({ pos = [], today, flashes = {}, highlight = [], loading = false }) {
  const delayed = pos.filter((po) => po.lines.some((l) => l.status === 'delayed')).length
  return <section className="po-board" aria-label="PO board">
    <header className="po-board-header"><div><span className="board-live"><i />LIVE PO BOARD</span><h2>Shree Auto Components, Pune</h2><p>{dayLabel(today)} <span>·</span> {pos.length} purchase orders <span>·</span> <b>{delayed} delayed</b></p></div><Icon name="truck" size={31} /></header>
    <div className="po-columns"><span>Purchase order / item</span><span>Status / dispatch</span></div>
    <div className="po-board-rows">{loading && <p className="wa-empty">Loading purchase orders…</p>}{pos.map((po) => <div className="po-order" key={po.po_number}><header><strong>PO {po.po_number}</strong><span>{po.supplier}</span>{po.needed_for && <b><Icon name="alert" size={12} /> {po.needed_for}</b>}<small>Due {relativeDate(po.due_date, today)}</small></header>{po.lines.map((line) => <div className={`po-line ${highlight.includes(po.po_number) ? 'po-highlight' : ''}`} data-target={`po-${po.po_number}-${line.item.toLowerCase().includes('washer') ? 'washer' : 'item'}`} key={line.id}>
      {(flashes[line.id] || highlight.includes(po.po_number)) && <motion.div key={flashes[line.id] || `${line.id}-highlight`} className="po-row-flash" initial={{ opacity: 1 }} animate={{ opacity: 0 }} transition={{ duration: 1.5 }} />}
      <div className="po-item"><strong>{line.item}</strong><span>{formatNumber(line.qty)} {line.unit}</span><div className="po-logistics">{line.vehicle_number && <VehicleChip vehicle={line.vehicle_number} />}<small>Bill {line.invoice_status}{line.invoice_note && ` · ${line.invoice_note}`}</small></div></div>
      <div className="po-status"><span className={`status-chip status-${line.status}`}>{line.status}</span><span className="po-eta">{relativeDate(line.dispatch_date || line.due_date, today)} {line.eta_note || ''}</span>{line.short_qty > 0 && <span className="short-qty" data-target="short">{formatNumber(line.short_qty)} short</span>}{line.status === 'received' && <small>{formatNumber(line.received_qty)} received</small>}</div>
    </div>)}</div>)}</div>
    <footer><Icon name="check" size={16} />Updated from confirmed voice notes</footer>
  </section>
}
