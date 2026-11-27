async function request(path, options = {}) {
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), options.method === 'POST' ? 120000 : 12000)
  try {
    const response = await fetch(`/api${path}`, { ...options, signal: controller.signal })
    const data = await response.json().catch(() => ({}))
    if (!response.ok) throw new Error(data.error || `Request failed (${response.status})`)
    return data
  } catch (error) {
    if (error.name === 'AbortError') throw new Error('Response mein der ho rahi hai. Dobara try karein.')
    throw error
  } finally {
    clearTimeout(timeout)
  }
}

export const api = {
  health: () => request('/health'),
  state: () => request('/state'),
  samples: () => request('/samples'),
  messages: (chatId) => request(`/chats/${encodeURIComponent(chatId)}/messages`),
  voice: (chatId, { sample, blob }) => {
    const form = new FormData()
    if (sample) form.append('sample_id', sample.id)
    if (blob) {
      const extension = blob.type.includes('mp4') ? 'mp4' : blob.type.includes('ogg') ? 'ogg' : 'webm'
      form.append('audio', blob, `voice-note.${extension}`)
    }
    return request(`/chats/${encodeURIComponent(chatId)}/voice`, { method: 'POST', body: form })
  },
  text: (chatId, text) => request(`/chats/${encodeURIComponent(chatId)}/text`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }),
  }),
  demo: (action) => request(`/demo/${action}`, { method: 'POST' }),
}

export function dayLabel(day) {
  if (!day) return '…'
  return new Intl.DateTimeFormat('en-GB', { weekday: 'short', day: 'numeric', month: 'short' })
    .format(new Date(`${day}T12:00:00`)).replace(',', '')
}

export function relativeDate(day, today) {
  if (!day) return 'Abhi nahi mila'
  const distance = Math.round((Date.parse(`${day}T12:00:00Z`) - Date.parse(`${today}T12:00:00Z`)) / 86400000)
  return ({ '-1': 'beeta kal', 0: 'aaj', 1: 'kal', 2: 'parso' })[distance]
    || new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short' }).format(new Date(`${day}T12:00:00`))
}

export const messageKey = (message) => `${message.chat_id}:${message.id}:${message.created_at}`
export const sampleUrl = (sample) => `/media/samples/${encodeURIComponent(sample.file)}`
export const formatNumber = (number) => new Intl.NumberFormat('en-IN').format(number)
