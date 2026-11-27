import Icon from '../Icons.jsx'
import './wa.css'
export default function PhoneFrame({ label, children }) {
  return <section className="wa-device" aria-label={label}>
    <div className="wa-phone-label">{label}</div>
    <div className="wa-bezel"><div className="wa-screen">
      <div className="wa-status" aria-hidden="true"><b>10:42</b><span className="wa-camera-hole" /><span><Icon name="signal" size={16} /><Icon name="wifi" size={16} /><Icon name="battery" size={21} /></span></div>
      {children}
      <div className="wa-home" aria-hidden="true"><span /></div>
    </div></div>
  </section>
}
