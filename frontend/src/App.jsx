import FreePlay from './FreePlay.jsx'
import Story from './story/Story.jsx'
import { MotionConfig, useReducedMotion } from 'framer-motion'
export default function App() {
  const reduced = useReducedMotion()
  return <MotionConfig reducedMotion="user" skipAnimations={!!reduced}>{window.location.pathname.replace(/\/$/, '') === '/play' ? <FreePlay /> : <Story />}</MotionConfig>
}
