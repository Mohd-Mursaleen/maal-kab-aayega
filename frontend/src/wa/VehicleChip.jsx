import { useLayoutEffect, useRef, useState } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import Icon from '../Icons.jsx'
import { spring } from './motion.js'
export default function VehicleChip({ vehicle }) {
  const ref = useRef(null)
  const [origin, setOrigin] = useState({ x: -30, y: 0 })
  const reduced = useReducedMotion()
  useLayoutEffect(() => {
    const stage = ref.current?.closest('.stage')
    const transcript = stage && [...stage.querySelectorAll('[data-target="transcript"]')].at(-1)
    if (!transcript) return
    const from = transcript.getBoundingClientRect(), to = ref.current.getBoundingClientRect()
    const scale = stage.getBoundingClientRect().width / 1600
    setOrigin({ x: (from.left - to.left) / scale, y: (from.top - to.top) / scale })
  }, [vehicle])
  return <span className="vehicle-chip-anchor" ref={ref}><motion.span key={`${vehicle}-${origin.x}`} initial={{ opacity: 0, x: reduced ? 0 : origin.x, y: reduced ? 0 : origin.y }} animate={{ opacity: 1, x: 0, y: 0 }} transition={spring} className="vehicle-number" data-target="vehicle"><Icon name="truck" size={12} />{vehicle}</motion.span></span>
}
