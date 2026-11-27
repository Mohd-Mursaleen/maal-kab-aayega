import Icon from './Icons.jsx'
import { formatNumber, relativeDate } from './api.js'

function POLine({ line, today, flash }) {
  return <div className={`po-line ${flash ? 'line-changed' : ''}`}>
    <div className="po-line-title"><div><strong>{line.item}</strong><span>{formatNumber(line.qty)} {line.unit}</span></div><span className={`status-chip status-${line.status}`}><i />{line.status}</span></div>
    <div className="po-line-details"><span><Icon name="truck" size={15} />Dispatch <strong title={line.dispatch_date || 'Not confirmed'}>{relativeDate(line.dispatch_date, today)}</strong>{line.eta_note && <span>{line.eta_note}</span>}</span>{line.vehicle_number && <span className="vehicle-number">{line.vehicle_number}</span>}</div>
    <div className="po-line-footer"><span className={`invoice-chip invoice-${line.invoice_status}`}>Bill {line.invoice_status === 'sent' ? 'received' : 'pending'}{line.invoice_note ? ` · ${line.invoice_note}` : ''}</span>{line.short_qty > 0 && <span className="short-qty">{formatNumber(line.short_qty)} {line.unit !== 'pcs' ? `${line.unit} ` : ''}short</span>}{line.status === 'received' && <span className="received-qty">Received {formatNumber(line.received_qty)}</span>}</div>
  </div>
}

export default function POBoard({ pos, today, flashes, loading }) {
  const delayed = pos.filter((po) => po.lines.some((line) => line.status === 'delayed')).length
  return <section className="board-panel" aria-label="PO board">
    <div className="panel-heading"><div><h2>PO board</h2><p>Voice notes se, apne aap.</p></div><span className="board-live"><i />Live</span></div>
    <div className="board-surface">
      <header className="board-header"><div><Icon name="truck" size={21} /><h3>Purchase orders</h3></div><span>{pos.length} POs{delayed > 0 && <b>{delayed} delayed</b>}</span></header>
      <div className="po-cards">
        {loading && <div className="empty-note"><span className="spinner" /> Loading purchase orders…</div>}
        {pos.map((po) => <article className="po-card" key={po.po_number}>
          <header className="po-card-header"><div><h4>PO {po.po_number}</h4><p>{po.supplier}</p></div><div className="po-due"><span>Due</span><strong title={po.due_date}>{relativeDate(po.due_date, today)}</strong></div></header>
          {po.needed_for && <div className="needed-for"><Icon name="alert" size={13} />Needed for {po.needed_for}</div>}
          {po.lines.map((line) => <POLine key={`${line.id}-${flashes[line.id] || ''}`} line={line} today={today} flash={!!flashes[line.id]} />)}
        </article>)}
      </div>
      <footer className="board-footer"><Icon name="mic" size={15} />Bolo. Confirm karo. Board update ho gaya.</footer>
    </div>
  </section>
}
