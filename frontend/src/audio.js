import { useSyncExternalStore } from 'react'

// Exactly one owner for real clips, browser Hindi speech, or transcript timing.
let snapshot = { key: null, text: '', playing: false, progress: 0, duration: 0, missing: [], error: '' }
const listeners = new Set()
let player, ticker, resolvePlayback, utterance, synthesis, audioContext, speechText = ''
let mode = '', elapsed = 0, lastTick = 0, stalled = 0, previousTime = 0, generation = 0
const update = (patch) => { snapshot = { ...snapshot, ...patch }; listeners.forEach((fn) => fn()) }
const subscribe = (fn) => { listeners.add(fn); return () => listeners.delete(fn) }
export const useAudio = () => useSyncExternalStore(subscribe, () => snapshot)
export const getAudio = () => snapshot
const estimatedDuration = () => Math.max(.8, snapshot.text.length * .055)

function releaseMedia() {
  if (!player) return
  player.onended = player.onerror = player.ontimeupdate = player.onloadedmetadata = player.onplaying = null
  player.pause()
  player.removeAttribute('src')
  player.load()
  player = null
}
function release() {
  generation++
  clearInterval(ticker)
  releaseMedia()
  if (utterance) {
    utterance.onend = utterance.onerror = utterance.onboundary = null
    synthesis?.cancel()
  }
  utterance = synthesis = null
  mode = ''
}
function finish(error = '') {
  release()
  update({ playing: false, progress: 1, ...(error ? { error } : {}) })
  const resolve = resolvePlayback
  resolvePlayback = null
  resolve?.()
}
export function stopAudio(clearMissing = false) {
  release()
  const resolve = resolvePlayback
  resolvePlayback = null
  update({ key: null, text: '', playing: false, progress: 0, error: '', ...(clearMissing ? { missing: [] } : {}) })
  resolve?.()
}
export function pauseAudio() {
  update({ playing: false })
  player?.pause()
  if (utterance) synthesis?.pause()
}
export function resumeAudio() {
  if (!snapshot.key || snapshot.progress >= 1) return
  lastTick = performance.now()
  update({ playing: true })
  if (utterance) synthesis?.resume()
  if (mode === 'voices' && snapshot.text && hindiVoice()) speak()
  if (player) {
    const audio = player
    audio.play().then(() => { if (player === audio && !snapshot.playing) audio.pause() }).catch(() => { if (player === audio) startFallback() })
  }
}
function hindiVoice() {
  return synthesis?.getVoices().find((voice) => /^hi[-_]IN$/i.test(voice.lang))
}
function speak() {
  if (!snapshot.playing) return
  const voice = hindiVoice()
  if (!voice) { mode = 'voices'; elapsed = 0; return }
  mode = 'speech'
  elapsed = 0
  const token = generation
  utterance = new window.SpeechSynthesisUtterance(speechText || snapshot.text)
  utterance.voice = voice
  utterance.lang = 'hi-IN'
  utterance.onend = () => { if (token === generation) finish() }
  utterance.onerror = () => { if (token === generation) finish('Browser Hindi speech unavailable') }
  utterance.onboundary = (event) => {
    if (token === generation && snapshot.playing && Number.isFinite(event.charIndex)) update({ progress: Math.min(.99, event.charIndex / Math.max(1, (speechText || snapshot.text).length)) })
  }
  update({ error: 'Using browser Hindi speech' })
  try { synthesis.resume(); synthesis.speak(utterance) } catch { finish('Browser Hindi speech unavailable') }
}
function startFallback() {
  if (mode !== 'media') return
  releaseMedia() // Never synthesize over an active clip, including a stalled stream.
  synthesis = typeof window !== 'undefined' ? window.speechSynthesis : null
  mode = 'voices'
  elapsed = 0
  lastTick = performance.now()
  update({ duration: estimatedDuration(), progress: 0 })
  if (snapshot.text && synthesis && window.SpeechSynthesisUtterance && hindiVoice()) speak()
}
function tick() {
  const now = performance.now()
  const delta = now - lastTick
  lastTick = now
  if (!snapshot.playing) return
  elapsed += delta
  if (mode === 'media') {
    if (player?.currentTime > previousTime) { stalled = 0; previousTime = player.currentTime }
    else stalled += delta
    if (stalled >= 8000) {
      if (player?.src) update({ missing: [...new Set([...snapshot.missing, player.src])] })
      startFallback()
    }
  } else if (mode === 'voices') {
    // Chromium may populate voices asynchronously. Give it a bounded opportunity.
    if (snapshot.text && synthesis && window.SpeechSynthesisUtterance && hindiVoice()) speak()
    else if (elapsed >= 350) { mode = 'timer'; elapsed = 0; update({ error: 'Hindi voice unavailable · following transcript' }) }
  } else if (mode === 'timer') {
    update({ progress: Math.min(1, elapsed / (snapshot.duration * 1000)) })
    if (elapsed >= snapshot.duration * 1000) finish()
  } else if (mode === 'speech') {
    update({ progress: Math.max(snapshot.progress, Math.min(.99, elapsed / (snapshot.duration * 1000))) })
    // Some engines never fire onend/onerror. Count active time, so pause is safe.
    if (elapsed > (snapshot.duration * 2 + 8) * 1000) finish('Browser Hindi speech timed out')
  }
}
export function playUrl(url, { key = url || 'speech', text = '', speech_text = '' } = {}) {
  stopAudio()
  speechText = speech_text
  update({ key, text, playing: true, duration: Math.max(1, text.length * .055), progress: 0 })
  mode = 'media'; elapsed = stalled = previousTime = 0; lastTick = performance.now()
  return new Promise((resolve) => {
    resolvePlayback = resolve
    ticker = setInterval(tick, 50)
    if (!url || snapshot.missing.includes(url)) { startFallback(); return }
    let audio
    try { audio = new Audio(url) } catch { startFallback(); return }
    player = audio
    const failed = () => {
      if (player !== audio) return
      update({ missing: [...new Set([...snapshot.missing, url])] })
      startFallback()
    }
    audio.onloadedmetadata = () => { if (Number.isFinite(audio.duration)) update({ duration: audio.duration }) }
    audio.ontimeupdate = () => {
      if (player === audio && snapshot.playing && Number.isFinite(audio.duration) && audio.duration > 0) update({ progress: Math.min(1, audio.currentTime / audio.duration) })
    }
    audio.onended = () => { if (player === audio) finish() }
    audio.onerror = failed
    audio.play().then(() => { if (player === audio && !snapshot.playing) audio.pause() }).catch(failed)
  })
}
export function playAudio({ key, url, text, speech_text }, { autoplay = false } = {}) {
  if (!autoplay && snapshot.key === key && snapshot.progress < 1) {
    if (snapshot.playing) pauseAudio(); else resumeAudio()
    return
  }
  return playUrl(url, { key, text, speech_text })
}
export function unlockAudio() {
  const AudioContext = window.AudioContext || window.webkitAudioContext
  if (AudioContext) {
    audioContext ||= new AudioContext()
    audioContext.resume().catch(() => {})
    const source = audioContext.createBufferSource()
    source.buffer = audioContext.createBuffer(1, 1, 22050)
    source.connect(audioContext.destination)
    source.start()
  }
}
