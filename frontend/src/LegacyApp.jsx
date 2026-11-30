import { MotionConfig } from 'framer-motion'
import FreePlay from './FreePlay.jsx'
import Home from './Home.jsx'
import Story from './story/Story.jsx'
import MunshiCapture from './capture/MunshiCapture.jsx'
import { urlPath as munshiPath } from './capture/shots.js'

export default function LegacyApp() {
  const path = window.location.pathname.replace(/\/$/, '')
  const params = new URLSearchParams(window.location.search)
  if (path === munshiPath) return <MunshiCapture/>
  if (!path) return <Home replayPath={munshiPath}/>
  const capture = path === '/story' && params.get('capture') === '1'
  return <MotionConfig reducedMotion={capture ? 'always' : 'user'} skipAnimations={capture}>
    {path === '/play' || path === '/play/v6' ? <FreePlay v6={path === '/play/v6'}/> : <Story capture={capture} phoneOnly={capture && params.get('w') === '1080'}/>}
  </MotionConfig>
}
