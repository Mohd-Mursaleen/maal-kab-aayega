export const urlPath = '/capture/v6'

export const shots = [
  { id: 'delegate', t: 0, after: 'delegate', chat: 'owner' },
  { id: 'sharma', t: 4, after: 'sharma', chat: 'sharma' },
  { id: 'delay', t: 8, after: 'sharma', chat: 'owner' },
  { id: 'ask-vikram', t: 12, after: 'ask-vikram', chat: 'owner' },
  { id: 'vikram', t: 16, after: 'vikram', chat: 'vikram' },
  { id: 'dispatch', t: 20, after: 'vikram', chat: 'owner' },
  { id: 'gate', t: 24, after: 'gate', chat: 'store' },
  { id: 'po', t: 28, after: 'gate', chat: 'owner', doc: 'po' },
  { id: 'bill', t: 32, after: 'invoice', chat: 'gupta', doc: 'bill' },
  { id: 'invoice', t: 36, after: 'invoice', chat: 'owner' },
  { id: 'delta', t: 40, after: 'invoice', chat: 'owner', doc: 'compare' },
  { id: 'revise', t: 44, after: 'revise', chat: 'owner' },
  { id: 'summary', t: 48, after: 'revise', chat: 'owner' },
]

export const captureContract = {
  urlPath, ready: '__storyReady', seek: '__seek',
  shots: shots.map(({ id, t }) => ({ id, t })),
}
