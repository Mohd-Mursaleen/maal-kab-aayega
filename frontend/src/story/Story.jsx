import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, MotionConfig, motion } from 'framer-motion'
import useStory from './useStory.js'
import StoryPhone from './StoryPhone.jsx'
import Callouts from './Callouts.jsx'
import ExtractionChips from './ExtractionChips.jsx'
import LiveMic from './LiveMic.jsx'
import POBoard from '../POBoard.jsx'
import Icon from '../Icons.jsx'
import { spring } from '../wa/motion.js'
import { handleStoryKey } from './keyboard.js'
import { subtitleWindow } from './subtitles.js'
import PanelPresence from './PanelPresence.js'
import './story.css'
const WIDTH = 1600, HEIGHT = 900
function useStageScale() {
  const [scale, setScale] = useState(() => Math.min(window.innerWidth / WIDTH, window.innerHeight / HEIGHT))
  useEffect(() => { const resize = () => setScale(Math.min(window.innerWidth / WIDTH, window.innerHeight / HEIGHT)); window.addEventListener('resize', resize); return () => window.removeEventListener('resize', resize) }, [])
  return scale
}
export default function Story() {
  const story = useStory()
  const stage = useRef(null)
  const scale = useStageScale()
  const [mic, setMic] = useState(false)
  const [panelRevision, setPanelRevision] = useState(0)
  const resumeAfterMic = useRef(false)
  const chapter = story.chapters[story.chapterIndex]
  const ready = ['ready', 'loading'].includes(story.status)
  const visible = Object.entries(story.phones).filter(([, p]) => p.visible).sort((a, b) => (a[1].side === 'right' ? 1 : 0) - (b[1].side === 'right' ? 1 : 0))
  const pair = visible.length + (story.board.show ? 1 : 0) > 1
  useEffect(() => setMic(false), [story.chapterIndex])
  useEffect(() => {
    const key = (event) => handleStoryKey(event, story, { mic, ready })
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [story, mic, ready])
  const busy = story.navigating || ready
  const subtitle = story.subtitle?.text ? subtitleWindow(story.subtitle.text, story.subtitle.progress) : null
  const openMic = () => {
    if (story.health?.demo_mode || !chapter.expected || busy) return
    resumeAfterMic.current = story.status !== 'paused'
    story.pause() // Pause synchronously, before the panel mounts or permission is requested.
    setMic(true)
  }
  const closeMic = () => { setMic(false); if (resumeAfterMic.current) story.resume() }
  return <MotionConfig reducedMotion="user"><main className={`story-viewport ${story.status === 'paused' ? 'story-paused' : ''}`}>
    <div className="stage" ref={stage} role="region" aria-label="Demo story" style={{ transform: `translate(-50%, -50%) scale(${scale})` }}>
      <header className="story-top"><a className="story-brand" href="/" aria-label="Maal Kab Aayega home"><img src="/img/av-bot.webp" alt="" width="28" height="28" /><strong>Maal Kab Aayega</strong></a><div className="story-factory">Shree Auto Components, Pune <span>·</span> Friday, 10:42</div></header>
      <nav className="chapter-progress" aria-label="Story chapters">{story.chapters.map((c, i) => <div key={c.id} className={`${i === story.chapterIndex ? 'active' : ''} ${i < story.chapterIndex ? 'done' : ''}`} aria-current={i === story.chapterIndex ? 'step' : undefined}><span>{i < story.chapterIndex ? <Icon name="check" size={11} /> : ''}</span><b>{c.title}</b></div>)}</nav>
      <div className={`story-scene ${pair ? 'is-pair' : ''} ${story.title ? 'is-dimmed' : ''}`}>
        <PanelPresence onExitComplete={() => setPanelRevision((revision) => revision + 1)}>
          {visible.map(([id, phone]) => <motion.div layout="position" transition={spring} key={id} className={`story-phone story-phone-${id}`} initial={{ opacity: 0, x: 48 }} animate={{ opacity: story.title ? .3 : 1, x: 0 }} exit={{ opacity: 0, x: -48 }}><StoryPhone id={id} phone={phone} inbox={story.inbox} pinned={story.data?.pinned} /></motion.div>)}
          {story.board.show && <motion.div layout="position" key="board" className={`story-board-wrap ${story.board.full ? 'board-full' : ''}`} initial={{ opacity: 0, x: 48 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: 48 }} transition={spring}><POBoard pos={story.data?.pos} today={story.data?.demo_today} highlight={story.board.highlight} flashes={story.flashes} />{story.closing && <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="story-end"><p>Whisper large v3 on Groq · LLM extraction with rule fallback · Sarvam Bulbul Hindi voice · runs with <code>docker compose up</code></p><div><button className="story-button" onClick={story.restart}>Replay ↺</button><a className="story-button primary" href="/play">Try it yourself →</a></div></motion.div>}</motion.div>}
        </PanelPresence>
      </div>
      <AnimatePresence>{story.board.tab && !story.board.show && <motion.div key="board-tab" className="story-board-tab" initial={{ opacity: 0, x: 48 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: 48 }}><Icon name="truck" size={22} /><span>PO<br />board</span><i /></motion.div>}</AnimatePresence>
      <AnimatePresence>{story.title && <motion.div className="story-title-reveal" key="title" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}><motion.img initial={{ scale: .6 }} animate={{ scale: 1 }} transition={spring} src="/img/av-bot.webp" alt="Maal Kab Aayega bot" width="96" height="96" /><h1>Maal Kab Aayega</h1><p>The bot that listens to supplier voice notes<br />and keeps every PO updated.</p></motion.div>}</AnimatePresence>
      <aside className="story-narration" aria-label="Chapter narration">
        <div className="story-chapter-label">{String(story.chapterIndex + 1).padStart(2, '0')} / 09 <span>{chapter.title}</span></div>
        <div className="story-caption" aria-live="polite" aria-atomic="true"><AnimatePresence mode="wait"><motion.div key={story.caption.text} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -8 }} transition={{ duration: .16 }}><h2>{story.caption.text}</h2><p>{story.caption.sub}</p></motion.div></AnimatePresence></div>
        <ExtractionChips chips={story.chips} stageRef={stage} />
        {subtitle && <div className="story-subtitle" aria-live="off"><small>Live subtitles</small><p>{subtitle.words.map((word, i) => <span key={i} className={i === subtitle.current ? 'spoken' : ''} aria-current={i === subtitle.current ? 'true' : undefined}>{word} </span>)}</p></div>}
      </aside>
      <Callouts callouts={story.callouts} stageRef={stage} chapterIndex={story.chapterIndex} layoutKey={`${pair}-${story.chips.length}-${story.board.show}-${scale}-${panelRevision}`} />
      <footer className="story-bottom">
        <div className="story-controls"><div className="story-control-row"><button className="story-button" disabled={busy || story.chapterIndex === 0} onClick={story.back}>← Peeche</button><button className="story-button" disabled={busy || story.status === 'ended'} onClick={story.status === 'paused' ? story.resume : story.pause}>{story.status === 'paused' ? 'Resume ▶' : 'Pause ⏸'}</button><button className="story-button primary" disabled={busy || story.status === 'ended'} onClick={story.next}>{story.navigating ? 'Finishing…' : 'Aage →'}</button></div>
          <div className="story-control-row secondary-row"><button className="auto-toggle" role="switch" aria-checked={story.auto} aria-label="Auto advance story" onClick={() => story.setAuto(!story.auto)}><i />Auto</button><button className={`mic-override ${story.health?.demo_mode ? 'mic-disabled' : ''}`} aria-disabled={!!story.health?.demo_mode || !chapter.expected || busy} onClick={openMic}>{story.health?.demo_mode ? 'mic: key not set, using sample' : 'Speak it yourself 🎤'}</button><a href="/play" className="story-play-link">Try it yourself</a></div>
          <div className="keyboard-hint">← → chapters <span>·</span> Space pause <span>·</span> A auto <span>·</span> R replay</div>
        </div>
      </footer>
      <AnimatePresence>{mic && chapter.expected && !story.health?.demo_mode && <LiveMic chapter={chapter} onClose={closeMic} onSend={(blob) => { setMic(false); story.live(blob) }} />}</AnimatePresence>
      {story.toast && <div className="story-toast" role="alert">{story.toast}</div>}
      <AnimatePresence>{ready && <motion.div className="story-start-overlay" exit={{ opacity: 0 }}><section className="story-start-card" role="dialog" aria-modal="true" aria-label="Start demo"><img src="/img/av-bot.webp" alt="Maal Kab Aayega bot" width="88" height="88" /><span className="start-kicker">A FACTORY’S DAY, IN VOICE NOTES</span><h1>Maal Kab Aayega</h1><p>Factory POs from WhatsApp voice notes.<br />Watch the demo.</p><button className="story-start-button" onClick={story.start} disabled={story.status === 'loading'}>{story.status === 'loading' ? 'Preparing the factory…' : 'Start demo ▶'}</button><span className="story-mode"><i />{story.health ? story.health.demo_mode ? 'demo mode (no API key)' : 'live: Whisper + LLM' : 'Connecting to the demo'}</span><a href="/play">Or try it yourself</a></section></motion.div>}</AnimatePresence>
    </div>
  </main></MotionConfig>
}
