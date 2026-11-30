// The start gesture unlocks the one context used by narration, cues and the pad.
let context
const buffers = new Map()
export function unlockAudio() {
  const AudioContext = globalThis.window?.AudioContext || globalThis.window?.webkitAudioContext
  if (!AudioContext) return
  context ||= new AudioContext()
  context.resume().catch(() => {})
  const source = context.createBufferSource()
  source.buffer = context.createBuffer(1, 1, 22050)
  source.connect(context.destination)
  source.start()
}
async function optional(url, options) {
  try {
    const response = await fetch(url, options)
    if (response.ok && !response.headers.get('content-type')?.includes('text/html')) return response
  } catch { /* Optional local media can be absent while building the story. */ }
}
function load(url) {
  if (!context) return Promise.resolve(null)
  if (!buffers.has(url)) buffers.set(url, (async () => {
    const response = await optional(url)
    if (response) return context.decodeAudioData(await response.arrayBuffer())
  })().catch(() => null).then(buffer => {
    if (!buffer) buffers.delete(url)
    return buffer
  }))
  return buffers.get(url)
}
const db = value => 10 ** (value / 20)
let pad, padGain, voice, active = false
const effects = new Set()
let audioEpoch = 0
function start(buffer, output, offset = 0, loop = false) {
  if (!buffer || !context || (!loop && offset >= buffer.duration)) return
  const source = context.createBufferSource()
  source.buffer = buffer
  source.loop = loop
  source.connect(output)
  source.start(0, offset)
  return source
}
function volume(speaking) {
  if (padGain) padGain.gain.setTargetAtTime(db(speaking ? -32 : -24), context.currentTime, .07)
}
export function stopVoice() {
  if (voice) { voice.onended = null; voice.stop(); voice = null }
  volume(false)
}
export function narrate(buffer, offset) {
  stopVoice()
  if (!active) return
  voice = start(buffer, context?.destination, offset)
  if (voice) {
    volume(true)
    voice.onended = () => { voice = null; volume(false) }
  }
}
export function resumeSound(padBuffer) {
  active = true
  context?.resume().catch(() => {})
  if (!pad && padBuffer) {
    padGain = context.createGain()
    padGain.gain.value = db(-24)
    padGain.connect(context.destination)
    pad = start(padBuffer, padGain, 0, true)
  }
}
export function pauseSound() {
  audioEpoch++
  active = false
  stopVoice()
  for (const s of effects) s.stop()
  effects.clear()
  context?.suspend().catch(() => {})
}
export function endSound() {
  pauseSound()
  if (pad) { pad.stop(); pad = null; padGain.disconnect(); padGain = null }
}
export function playCue(name) {
  const epoch = audioEpoch
  load('/sfx/' + name + '.mp3').then(buffer => {
    if (!active || epoch !== audioEpoch || !buffer) return
    const src = start(buffer, context.destination)
    effects.add(src)
    src.onended = () => effects.delete(src)
  })
}
export async function prepareMedia(clips) {
  const entries = await Promise.all([...new Set(clips.map(c => c.url).filter(Boolean))].map(async url => [url, await load(url)]))
  return { voices: new Map(entries), pad: await load('/music/pad.mp3') }
}
