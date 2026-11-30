import { ownerSamples } from './samples.js'

const narrator = 'Verma ji'
const speech = (text, speaker = narrator, sample = null) => ({ text, speaker, sample })
const owner = i => speech(ownerSamples[i][1], narrator, ownerSamples[i][0])

// Each row reserves reading time after its recordings. All offsets are seconds.
export const rows = [
  [4, 'Ek jagah', 's06_verma_desk_calm', [speech('Ab main ek jagah bolta hoon.')]],
  [11, 'Verma ji ka sawaal', 's02_verma_phone_pov', [owner(0)]],
  [7, 'Dono ko sawaal', 's07a_gupta_yard', [speech('Dono ko sawaal gaya.')]],
  [14, 'Gupta ka dispatch', 's08_truck_leaves_gupta', [speech('Haan sir, coil nikal gayi. Gaadi MH baarah A B chaar paanch do ek.', 'Gupta ji', 'gupta_dispatched'), speech('Gaadi nikli.')]],
  [14, 'Sharma ka jawaab', 's09_nuts_on_pallet', [speech('Sir, nut kal subah niklenge. Ravivaar ko pahunch jayenge.', 'Sharma ji', 'sharma_tomorrow'), speech('Ravivaar? Chahiye kal.')]],
  [9, 'Aaj hi nikaalo', 's10_verma_frown', [owner(1)]],
  [12, 'Gate par tol', 's11_gate_coil_arrives', [speech('Chaar sau ikyaavan ki coil aa gayi. Tol mein do hazaar kilo.', 'Shankar', 'store_received')]],
  [23, 'Bill ka rate', 's12_coil_inside_gate', [speech('Gupta ka bill aaya. Order baasath. Bill adsath. Do hazaar kilo pe baarah hazaar zyada.')]],
  [10, 'Revised bill', 's13_verma_decides', [owner(2)]],
  [6, 'Maal Kab Aayega', 's14_verma_chai', [speech('Galat bill, payment se pehle pakda.')]],
].map(([target, title, scene, lines], i) => ({ id: i + 1, target, title, scene, lines }))

const order = [
  [2, 'owner_voice', 'owner', 'owner_ask_status'],
  [4, 'vendor_voice', 'gupta', 'gupta_dispatched'],
  [4, 'document', 'gupta', 'challan'],
  [5, 'vendor_voice', 'sharma', 'sharma_tomorrow'],
  [6, 'owner_voice', 'owner', 'owner_urge_sharma'],
  [7, 'store_voice', 'store', 'store_received'],
  [8, 'document', 'gupta', 'invoice'],
  [9, 'owner_voice', 'owner', 'owner_revised_bill'],
]

export function bindManifest(manifest) {
  if (!Array.isArray(manifest) || manifest.length !== order.length || new Set(manifest.map(s => s.id)).size !== order.length)
    throw new Error('Expected eight unique v5 manifest steps.')
  return order.map(([row, call, chat, input], i) => {
    const s = manifest[i]
    const valid = call === 'document' ? s.payload?.kind === input && s.payload?.ref === 'G-118' : s.payload?.sample_id === input
    if (!s.id || s.call !== call || s.chat !== chat || !valid) throw new Error('Unexpected manifest step at position ' + (i + 1))
    return { ...s, row }
  })
}

export const rounded = n => Math.round(n * 1e6) / 1e6
const gap = .35

async function mediaEntries(url) {
  try {
    const res = await fetch(url, { cache: 'no-store' })
    if (res.ok) {
      const data = await res.json()
      return Array.isArray(data) ? data : data.clips || data.samples || []
    }
  } catch { /* A missing optional media manifest uses the row targets. */ }
  return []
}

export const readSamples = () => mediaEntries('/media/samples/manifest.json')

export async function readMedia() {
  const [story, samples] = await Promise.all([mediaEntries('/audio/story/manifest.json'), readSamples()])
  // The v4 manifest has a different row numbering and cannot describe v5 clips.
  const narration = story.some(e => Number(e.row) > rows.length) ? [] : story
  async function available(entries, sample) {
    const checked = await Promise.all(entries.map(async e => {
      const missing = { ...e, file: null, duration_s: 0 }
      if (!e.file || !(Number(e.duration_s) > 0)) return missing
      try {
        const response = await fetch(clipUrl(e.file, sample), { method: 'HEAD' })
        return response.ok && !response.headers.get('content-type')?.includes('text/html') ? e : missing
      } catch { return missing }
    }))
    return checked
  }
  const [narrationFiles, sampleFiles] = await Promise.all([
    available(narration, false), available(samples.filter(e => order.some(step => step[3] === e.id)), true),
  ])
  return { narration: narrationFiles, samples: sampleFiles }
}

export function clipUrl(file, sample = false) {
  if (!file) return null
  if (file.startsWith('/media/samples/') || file.startsWith('/audio/story/')) return file
  return (sample ? '/media/samples/' : '/audio/story/') + file.split('/').pop()
}

export function makeTimeline(media, { rateText, recordedRate, flagged, onTimeTranscript }) {
  const timeline = { fps_hint: 30, total_s: 0, rows: [], events: [], sfx: [], captions: [] }
  const clips = []
  for (const row of rows) {
    let lines = row.lines
    const replaceRate = (row.id === 8 && !recordedRate) || (row.id === 10 && !flagged)
    if (replaceRate) lines = [speech(rateText)]
    if (row.id === 5 && onTimeTranscript) lines = [{ ...lines[0], text: onTimeTranscript }]
    const recordings = media.narration.filter(e => parseInt(e.row, 10) === row.id)
    const sampleId = row.lines.find(line => line.sample)?.sample
    const bundled = sampleId && recordings.find(e => e.id === sampleId || e.file?.split('/').pop() === sampleId + '.mp3'
      || (row.lines.length === 1 && recordings.length === 1))
    const parts = lines.flatMap(line => {
      let entries = replaceRate ? [] : recordings.filter(e => e !== bundled)
      if (line.sample) entries = bundled?.file ? [bundled] : media.samples.filter(e => e.id === line.sample)
      return (entries.length ? entries : [null]).map(e => ({
        text: e?.roman || (line.sample && e !== bundled ? line.text : e?.text || line.text),
        speaker: line.speaker, url: clipUrl(e?.file, !!line.sample && e !== bundled),
        duration: e?.file && Number(e.duration_s) > 0 ? Number(e.duration_s) : 0,
      }))
    })
    const missing = parts.filter(p => !p.duration)
    const remaining = row.target - parts.reduce((sum, p) => sum + p.duration + gap, 0)
    const words = missing.reduce((sum, p) => sum + p.text.split(/\s+/).length, 0)
    const start = timeline.total_s
    let cursor = start
    for (const [index, p] of parts.entries()) {
      const duration = p.duration || Math.max(gap, remaining * p.text.split(/\s+/).length / words)
      // The measured rate take starts after the invoice and automatic alert reading holds.
      const t_start = row.id === 8 && p.url?.endsWith('/08b_bill_rate.mp3')
        ? rounded(start + 7) : index ? rounded(cursor + gap) : cursor
      const t_end = rounded(t_start + duration)
      timeline.captions.push({ t_start, t_end, text: p.text, speaker: p.speaker })
      clips.push({ row: row.id, start: t_start, end: t_end, url: p.url })
      cursor = t_end
    }
    timeline.total_s = Math.max(rounded(start + row.target), cursor)
    timeline.rows.push({ id: row.id, start, end: timeline.total_s, clip: parts[0].url, caption: parts.map(p => p.text).join(' ') })
  }
  return { timeline, clips }
}
