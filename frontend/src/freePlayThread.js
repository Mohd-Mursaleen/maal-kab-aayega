import { api } from './story/api.js'

export async function readThread(chat) {
  try {
    return { messages: await api.messages(chat) }
  } catch (error) {
    return { error: error.message, reload: true }
  }
}

async function sendAndRead(chat, send, sent, failed = {}) {
  try {
    await send()
  } catch (error) {
    return { ...failed, error: error.message }
  }
  const result = await readThread(chat)
  if (result.reload) result.error = sent + ' ' + result.error
  return result
}

export function sendToThread(chat, text) {
  return sendAndRead(chat, () => api.text(chat, text), 'Message sent.', { draft: text })
}

export function sendDemoBill(chat) {
  return sendAndRead(chat, () => api.step({ call: 'document', chat, payload: { kind: 'invoice', ref: 'G-118' } }), 'Bill sent.')
}
