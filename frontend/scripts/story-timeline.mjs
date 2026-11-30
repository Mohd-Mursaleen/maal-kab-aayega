import { mountApp } from './jsdom-app.mjs'

const app = await mountApp()
try {
  console.log(JSON.stringify(app.window.__storyTimeline, null, 2))
} finally { await app.close() }
