export const spring = { type: 'spring', stiffness: 260, damping: 28 }
export const panelMotion = { initial: { opacity: 0, x: 48 }, animate: { opacity: 1, x: 0 }, exit: { opacity: 0, x: -48 }, transition: spring }
export const bubbleMotion = { initial: { opacity: 0, scale: 0.92, y: 8 }, animate: { opacity: 1, scale: 1, y: 0 }, transition: spring }
