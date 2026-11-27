import { useState } from 'react'
import Icon from '../Icons.jsx'
export default function PinnedSummary({ pinned, expanded: controlled }) {
  const [expanded, setExpanded] = useState(false)
  if (!pinned) return null
  const open = controlled ?? expanded
  return <div className="wa-pinned" data-target="pinned"><button aria-label="Expand Aaj ka hisaab" aria-expanded={open} onClick={() => setExpanded(!expanded)}><Icon name="pin" size={18} /><span><strong>Aaj ka hisaab</strong><small>Pinned · daily PO summary</small></span><Icon name="down" size={17} /></button>{open && <div className="wa-summary">{pinned.text?.split('\n').map((line, i) => <p key={i}>{line}</p>)}</div>}</div>
}
