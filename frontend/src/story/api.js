async function request(path, method = 'GET', payload) {
  const multipart = payload instanceof FormData
  const response = await fetch('/api' + path, {
    method, cache: 'no-store',
    ...(payload && { body: multipart ? payload : JSON.stringify(payload) }),
    ...(payload && !multipart && { headers: { 'Content-Type': 'application/json' } }),
  })
  if (!response.ok) throw new Error(method + ' ' + path + ' (' + response.status + ')')
  return response.json()
}

const chatPath = id => '/chats/' + encodeURIComponent(id)
const scenarioQuery = scenario => scenario ? '?scenario=' + encodeURIComponent(scenario) : ''

function voice(chat, { audio, sample_id }) {
  const form = new FormData()
  if (audio) form.append('audio', audio, 'voice-note.' + (audio.type.includes('mp4') ? 'mp4' : audio.type.includes('ogg') ? 'ogg' : 'webm'))
  else form.set('sample_id', sample_id)
  return request(chatPath(chat) + '/voice', 'POST', form)
}

export const api = {
  replayPreview: () => request('/demo/replay-preview'),
  reset: scenario => request('/demo/reset' + scenarioQuery(scenario), 'POST'),
  manifest: scenario => request('/story/manifest' + scenarioQuery(scenario)),
  state: () => request('/state'),
  pos: () => request('/pos'),
  messages: id => request(chatPath(id) + '/messages'),
  text: (id, text) => request(chatPath(id) + '/text', 'POST', { text }),
  voice,
  step(step) {
    if (step.call === 'text' || step.call === 'document') {
      return request(chatPath(step.chat) + '/' + step.call, 'POST', step.payload)
    }
    return voice(step.chat, step.payload)
  },
}
