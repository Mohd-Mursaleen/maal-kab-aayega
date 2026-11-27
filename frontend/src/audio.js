import { useSyncExternalStore } from 'react'

let snapshot = { key: null, playing: false, progress: 0, duration: 0, missing: [], error: '' }
const listeners = new Set()
let player = null
let utterance = null
let speechTimer = null
let generation = 0

function update(patch) {
  snapshot = { ...snapshot, ...patch }
  listeners.forEach((listener) => listener())
}

function cleanup() {
  if (player) {
    player.onended = player.onerror = player.ontimeupdate = player.onloadedmetadata = null
    player.pause()
    player.removeAttribute('src')
    player.load()
    player = null
  }
  if (utterance) window.speechSynthesis?.cancel()
  utterance = null
  clearInterval(speechTimer)
}

export function stopAudio(clearMissing = false) {
  generation += 1
  cleanup()
  update({ key: null, playing: false, progress: 0, error: '', ...(clearMissing ? { missing: [] } : {}) })
}

function speak(text, token) {
  if (!('speechSynthesis' in window) || !text) {
    update({ playing: false, error: 'Audio available nahi hai. Transcript neeche hai.' })
    return
  }
  utterance = new SpeechSynthesisUtterance(text)
  utterance.lang = 'hi-IN'
  const voice = window.speechSynthesis.getVoices().find((item) => item.lang.toLowerCase() === 'hi-in')
  if (voice) utterance.voice = voice
  utterance.rate = 0.95
  const duration = Math.max(2, text.split(/\s+/).length / 2.5)
  update({ duration, playing: true })
  utterance.onstart = () => {
    if (generation !== token) return
    let elapsed = 0
    let previous = Date.now()
    speechTimer = setInterval(() => {
      const now = Date.now()
      if (snapshot.playing) elapsed += now - previous
      previous = now
      if (generation === token) update({ progress: Math.min(0.96, elapsed / (duration * 1000)) })
    }, 100)
  }
  utterance.onend = () => {
    if (generation !== token) return
    clearInterval(speechTimer)
    utterance = null
    update({ playing: false, progress: 1 })
  }
  utterance.onerror = (event) => {
    if (generation !== token) return
    clearInterval(speechTimer)
    utterance = null
    update({ playing: false, error: event.error === 'not-allowed' ? '' : 'Voice unavailable. Transcript neeche hai.' })
  }
  window.speechSynthesis.speak(utterance)
}

export function playAudio({ key, url, text, fallback = false }, { autoplay = false } = {}) {
  if (snapshot.key === key && !autoplay && snapshot.progress < 1) {
    if (snapshot.playing) {
      if (player) player.pause()
      if (utterance) window.speechSynthesis.pause()
      update({ playing: false })
      return
    }
    if (player) {
      const token = generation
      update({ playing: true })
      player.play().catch(() => { if (token === generation) update({ playing: false }) })
      return
    }
    if (utterance && !snapshot.error) {
      window.speechSynthesis.resume()
      update({ playing: true })
      return
    }
  }
  stopAudio()
  const token = generation
  update({ key, playing: true, progress: 0, duration: Math.max(2, (text || '').split(/\s+/).length / 2.5) })
  if (!url || snapshot.missing.includes(url)) {
    if (fallback) speak(text, token)
    else update({ playing: false })
    return
  }
  const audio = new Audio(url)
  player = audio
  let failed = false
  const missing = () => {
    if (token !== generation || failed) return
    failed = true
    update({ missing: [...new Set([...snapshot.missing, url])], playing: false })
    cleanup()
    if (fallback) speak(text, token)
  }
  audio.onloadedmetadata = () => {
    if (token === generation && Number.isFinite(audio.duration)) update({ duration: audio.duration })
  }
  audio.ontimeupdate = () => {
    if (token === generation && Number.isFinite(audio.duration) && audio.duration > 0) {
      update({ progress: audio.currentTime / audio.duration, duration: audio.duration })
    }
  }
  audio.onended = () => {
    if (token === generation) update({ playing: false, progress: 1 })
  }
  audio.onerror = missing
  audio.play().catch((error) => {
    if (token !== generation) return
    if (error.name === 'NotAllowedError' || error.name === 'AbortError') update({ playing: false })
    else missing()
  })
}

const subscribe = (listener) => {
  listeners.add(listener)
  return () => listeners.delete(listener)
}
export const useAudio = () => useSyncExternalStore(subscribe, () => snapshot)
