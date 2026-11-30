import { useEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { replayStory, frameAt } from './runner.js'
import { rows } from './timeline.js'
import { subtitleWindow } from './subtitles.js'
import { endSound, narrate, pauseSound, playCue, prepareMedia, resumeSound, unlockAudio } from '../audio.js'
import StoryPhone from './StoryPhone.jsx'
import Icon from '../Icons.jsx'
import { avatarUrl } from '../wa/Avatar.jsx'
import './story.css'

export function useStageScale(width, height) {
  const measure = () => Math.min(window.innerWidth / width, window.innerHeight / height)
  const [scale, setScale] = useState(measure)
  useEffect(() => {
    const resize = () => setScale(measure())
    window.addEventListener('resize', resize)
    return () => window.removeEventListener('resize', resize)
  }, [width, height])
  return scale
}

async function prepareCaptureImages(story, phoneOnly) {
  if (!window.Image.prototype.decode) return
  const images = new Set(['/img/wa-doodle.webp', '/img/docs/weigh-slip.webp', ...['bot', 'gupta', 'sharma', 'store'].map(avatarUrl)])
  if (!phoneOnly) for (const row of rows) images.add('/img/scenes/' + row.scene + '.webp')
  for (const { result } of story.turns) {
    const photo = result.record?.image || result.message?.meta?.image
    if (photo) images.add(photo)
  }
  await Promise.all([...images].map(async src => {
    const image = new Image()
    image.src = src
    await image.decode().catch(() => {})
  }))
  await document.fonts?.ready
}

const opening = { row: 1, elapsed: 0, duration: rows[0].target, screen: 'chat', chat: 'owner', messages: {}, cards: [], t: 0 }
export default function Story({ capture, phoneOnly }) {
  const [story, setStory] = useState(null)
  const [time, setTime] = useState(0)
  const [status, setStatus] = useState(capture ? 'loading' : 'ready')
  const [error, setError] = useState('')
  const playhead = useRef(0), audio = useRef(null), loading = useRef(false), mounted = useRef(false)
  const scale = useStageScale(phoneOnly ? 1080 : 1920, phoneOnly ? 1920 : 1080)
  const state = story ? frameAt(story, time) : opening
  const row = rows[state.row - 1]
  const playing = status === 'playing'

  useEffect(() => {
    mounted.current = true
    return () => { mounted.current = false }
  }, [])
  useEffect(() => {
    if (!capture) return
    let active = true
    window.__storyReady = false
    replayStory().then(async model => {
      await prepareCaptureImages(model, phoneOnly)
      if (!active) return
      flushSync(() => { setStory(model); setTime(0); setStatus('paused') })
      const { timeline, ...evidence } = model
      window.__storyEvidence = evidence
      window.__storyTimeline = timeline
      window.__seek = seconds => {
        if (!Number.isFinite(seconds)) throw new TypeError('Seek time must be finite seconds.')
        flushSync(() => setTime(Math.min(model.timeline.total_s, Math.max(0, seconds))))
      }
      window.__storyReady = true
    }).catch(e => { if (active) { setError(e.message); setStatus('error') } })
    return () => {
      active = false
      delete window.__seek
      delete window.__storyReady
      delete window.__storyEvidence
      delete window.__storyTimeline
    }
  }, [capture, phoneOnly])

  async function start(initialRow = 1) {
    if (capture || loading.current) return
    loading.current = true
    unlockAudio()
    setError('')
    setStatus('loading')
    try {
      const model = await replayStory()
      if (!mounted.current) return
      const buffers = await prepareMedia(model.clips)
      if (!mounted.current) return
      audio.current = buffers
      setStory(model)
      playhead.current = model.timeline.rows[initialRow - 1].start
      setTime(playhead.current)
      setStatus('playing')
    } catch (e) {
      if (mounted.current) { setError(e.message); setStatus('error') }
    } finally { loading.current = false }
  }
  function pauseOrPlay() {
    if (!story || status === 'ended' || status === 'error') return start()
    if (!playing) unlockAudio()
    setStatus(playing ? 'paused' : 'playing')
  }
  function goto(id) {
    if (!Number.isInteger(id) || id < 1 || id > rows.length) return
    if (!story) return start(id)
    playhead.current = story.timeline.rows[id - 1].start
    setTime(playhead.current)
    if (!playing) setStatus('paused')
  }
  useEffect(() => {
    if (capture || !playing || !story) return
    let last = performance.now(), frame, part, previousTime = null
    resumeSound(audio.current.pad)
    function advance(now) {
      const from = playhead.current
      const t = Math.min(story.timeline.total_s, from + (now - last) / 1000)
      const clip = story.clips.find(c => t >= c.start && t < c.end)
      if (clip !== part || from !== previousTime) {
        narrate(audio.current.voices.get(clip?.url), clip ? t - clip.start : 0)
        part = clip
      }
      for (const cue of story.timeline.sfx) {
        if ((cue.t > from || (from !== previousTime && cue.t === from)) && cue.t <= t) playCue(cue.sound)
      }
      playhead.current = previousTime = t
      setTime(t)
      last = now
      if (t === story.timeline.total_s) { setStatus('ended'); return }
      frame = requestAnimationFrame(advance)
    }
    advance(last)
    return () => { cancelAnimationFrame(frame); pauseSound() }
  }, [capture, playing, story])
  useEffect(() => {
    if (!capture) return () => endSound()
  }, [capture])
  useEffect(() => {
    if (capture) return
    function press(e) {
      if (e.repeat || e.ctrlKey || e.metaKey || e.altKey || status === 'loading') return
      if (e.code === 'Space') { e.preventDefault(); pauseOrPlay() }
      if (e.key === 'ArrowRight') goto(row.id + 1)
      if (e.key === 'ArrowLeft') goto(row.id - 1)
      if (e.key.toLowerCase() === 'r') start()
    }
    window.addEventListener('keydown', press)
    window.__story = { row: row.id, status, goto, play: () => { if (!playing) pauseOrPlay() }, pause: () => { if (playing) setStatus('paused') } }
    return () => { window.removeEventListener('keydown', press); delete window.__story }
  })
  const caption = state.caption
  const subtitle = caption && subtitleWindow(caption.text, (time - caption.t_start) / (caption.t_end - caption.t_start), 8)
  return <main className={'story-viewport' + (capture ? ' capture' : '')}><div className={'stage' + (phoneOnly ? ' phone-only' : '')}
    data-time={state.t} data-row={state.row} data-layout={phoneOnly ? 'phone' : 'world'} style={{ transform: 'translate(-50%, -50%) scale(' + scale + ')' }}>
    {!phoneOnly && <><div className="world"><div className="scene-layer">
      {row.id > 1 && state.elapsed < .4 && <img className="scene-img" alt="" src={'/img/scenes/' + rows[row.id - 2].scene + '.webp'} style={{ transform: 'scale(1.06)' }}/>}
      <img className="scene-img" alt="" src={'/img/scenes/' + row.scene + '.webp'}
      style={{ opacity: row.id > 1 ? Math.min(1, state.elapsed / .4) : 1, transform: 'scale(' + (1 + .06 * state.elapsed / state.duration) + ')' }}/></div></div>
      <div className="world-desk"><span className="location-dot"/> Pune <i/> Verma ji ki factory</div></>}
    <div className="phone-position"><StoryPhone state={{ ...state, capture }}/></div>
    {!phoneOnly && (status === 'ready' || state.title) && <div className="title-block"><h1>Maal Kab<br/> Aayega<span>.</span></h1>
      {status === 'ready' && <button className="start" onClick={() => start()}><Icon name="play" size={18}/> Start</button>}</div>}
    {error && <div className="title-block"><p role="alert">{error}</p>{!capture && <button className="start" onClick={() => start()}>Retry</button>}</div>}
    {!phoneOnly && subtitle && <div className="caption-zone"><p className="caption">{subtitle.words.slice(0, subtitle.current + 1).join(' ')}</p></div>}
    {!capture && <><div className="transport"><div className="transport-text"><span>{state.row} / {rows.length}</span><b>{row.title}</b></div>
      {status === 'loading' && <span role="status">Loading…</span>}
      {story && status !== 'loading' && <div className="transport-buttons"><button aria-label="Previous row" disabled={row.id === 1} onClick={() => goto(row.id - 1)}>←</button>
        <button aria-label={playing ? 'Pause' : status === 'ended' ? 'Replay' : 'Resume'} onClick={pauseOrPlay}><Icon name={playing ? 'pause' : 'play'} size={16}/></button>
        <button aria-label="Next row" disabled={row.id === rows.length} onClick={() => goto(row.id + 1)}>→</button></div>}
      <a href="/play">Free play ↗</a></div><div className="progress-line"><i style={{ transform: 'scaleX(' + (story ? time / story.timeline.total_s : 0) + ')' }}/></div></>}
  </div></main>
}
