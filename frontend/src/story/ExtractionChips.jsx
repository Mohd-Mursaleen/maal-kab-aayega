import { useLayoutEffect, useRef, useState } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import { spring } from '../wa/motion.js'
export default function ExtractionChips({ chips, stageRef }) {
  const row = useRef(null)
  const [origin, setOrigin] = useState(null)
  const reduced = useReducedMotion()
  useLayoutEffect(() => {
    if (!chips.length) { setOrigin(null); return }
    const stage = stageRef.current
    const target = [...stage.querySelectorAll('[data-target="transcript"]')].at(-1)
    if (!target || !row.current) return
    const from = target.getBoundingClientRect()
    const to = row.current.getBoundingClientRect()
    const scale = stage.getBoundingClientRect().width / 1600
    setOrigin({ x: (from.left + from.width / 2 - to.left - to.width / 2) / scale, y: (from.top + from.height / 2 - to.top) / scale })
  }, [chips, stageRef])
  return <div className="story-chips" data-target="chips" ref={row}>{chips.map((chip, i) => <motion.span key={`${chip.id}-${!!origin}`} initial={{ opacity: 0, x: reduced ? 0 : origin?.x || 0, y: reduced ? 0 : origin?.y || -25, scale: .8 }} animate={{ opacity: 1, x: 0, y: 0, scale: 1 }} transition={{ ...spring, delay: i * .12 }}>{chip.text}</motion.span>)}</div>
}
