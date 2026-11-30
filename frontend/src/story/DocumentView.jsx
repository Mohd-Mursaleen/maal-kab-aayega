import Icon from '../Icons.jsx'
import { comparison } from './runner.js'
const number = n => Number(n).toLocaleString('en-IN', { maximumFractionDigits: 2 })
const date = value => new Intl.DateTimeFormat('en-GB', { month: 'short', day: 'numeric' }).format(new Date(value + 'T12:00:00'))
export default function DocumentView({ state, onClose }) {
  const compare = state.doc === 'compare'
  const cmp = compare ? comparison(state.pos, state.invoice) : null
  const po = cmp?.po || state.pos.find(p => Number(p.po_number) === Number(state.poNumber))
  const unit = cmp?.line.unit
  if (state.doc === 'invoice') return <div className="invoice-view" data-screen="invoice">
    <header className="viewer-header">Gupta Steel · Bill {state.invoice.invoice_no}</header>
    <img src={state.invoice.image} alt={'Gupta Steel invoice ' + state.invoice.invoice_no}/>
    <p>structured upload</p>
  </div>
  return <div className="document-screen" data-reveal={compare ? state.reveal : undefined} data-screen={compare ? 'compare' : 'document'}>
    <header className="viewer-header"><button onClick={onClose} aria-label="Close document"><Icon name="back"/></button>{compare ? 'Bill ' + state.invoice.invoice_no + ' · Rate check' : 'PO ' + state.poNumber + '.pdf'}<Icon name="pdf" size={21}/></header>
    <div className="sheet"><div className="paper-heading"><div className="paper-stamp"><Icon name="pdf" size={24}/></div>{compare ? <span>Bill comparison</span> : 'Purchase order details'}</div>
      <h2>{compare ? 'Rate check' : 'Purchase order'}</h2>
      <p className="paper-vendor">{po?.supplier} · PO {po?.po_number}</p>
      {compare && cmp ? <>
        <div className="line-item"><strong>{cmp.line.item}</strong><span>{number(cmp.qty)} {unit} by weight</span></div>
        <div className="compare-grid">
          {[[`PO ${po.po_number}`, cmp.rate, 'po'], [`Bill ${state.invoice.invoice_no}`, cmp.bill, 'bill']].map(([label, rate, key]) => <div className={state.reveal === key || state.reveal === 'delta' ? 'lit' : ''} key={key}><span>{label}</span><strong>₹{number(rate)}<small> / {unit}</small></strong><small>Basic rate</small></div>)}
        </div>
        {state.reveal === 'delta' && <div className={'difference ' + (cmp.delta > 0 ? 'excess' : '')}><span>{cmp.delta > 0 ? 'Zyada · GST se pehle' : cmp.delta === 0 ? 'Rate matches PO' : 'Below PO rate'}</span><strong>Rs {number(Math.abs(cmp.excess))}</strong><p>Rs {number(cmp.delta)}/{unit} × {number(cmp.qty)} {unit} = Rs {number(cmp.excess)}</p></div>}
        <div className="doc-source"><span className="upload-label">structured upload</span> Bill {state.invoice.invoice_no} · supplied fields</div>
      </> : <><table>
        <thead><tr><th>Item</th><th>Quantity</th><th>Rate</th><th>Due</th></tr></thead>
        <tbody>{po?.lines.map((line, i) => <tr key={line.id ?? i} className="selected">
          <td>{line.item}</td><td>{number(line.qty)} {line.unit}</td>
          <td>₹{number(line.rate)}/{line.unit}</td><td>{date(line.due_date || po.due_date)}</td>
        </tr>)}</tbody>
      </table><div className="doc-source">Basic rates · before GST</div></>}
    </div>
  </div>
}
