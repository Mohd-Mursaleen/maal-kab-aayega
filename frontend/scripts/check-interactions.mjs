import assert from 'node:assert/strict'
import { mock } from 'node:test'
import { api } from '../src/story/api.js'
import { readThread, sendToThread } from '../src/freePlayThread.js'

export async function checkFreePlay() {
  const stored = []
  const write = mock.method(api, 'text', async (chat, text) => stored.push({ chat, text }))
  const read = mock.method(api, 'messages', async () => { throw new Error('Thread unavailable') })
  try {
    assert.deepEqual(await sendToThread('owner', 'Meri PO?'), { error: 'Message sent. Thread unavailable', reload: true })
    read.mock.mockImplementation(async () => stored)
    assert.deepEqual((await readThread('owner')).messages, [{ chat: 'owner', text: 'Meri PO?' }])
    assert.equal(write.mock.callCount(), 1)
    write.mock.mockImplementation(async () => { throw new Error('Send failed') })
    assert.deepEqual(await sendToThread('owner', 'Meri PO?'), { draft: 'Meri PO?', error: 'Send failed' })
  } finally { write.mock.restore(); read.mock.restore() }
}
