import assert from 'node:assert/strict'
import { test } from 'node:test'
import { mountApp, until } from './jsdom-app.mjs'

const capture = '/capture/v6'
const preview = '/api/demo/replay-preview'
const reset = '/api/demo/reset?scenario=v6'
const startSelector = 'button#start-demo-replay'
const scriptUrl = capture + '?mode=script&script=1&capture=1'

function savedDemo() {
  const writes = []
  const calls = []
  let counts = { message_count: 9, po_count: 5 }
  let finishReset
  return {
    writes, calls,
    finishReset: () => finishReset?.(Response.json({ chats: [] })),
    handle(request) {
      const { pathname, search } = new URL(request.url)
      const path = pathname + search
      calls.push([request.method, path])
      if (request.method === 'GET' && path === preview) return Response.json(counts)
      if (request.method === 'POST') {
        writes.push(path)
        if (path === reset) {
          counts = { ...counts, message_count: 1 }
          return new Promise(resolve => { finishReset = resolve })
        }
      }
      return new Response(null, { status: 404 })
    },
  }
}

async function startButton(root) {
  const button = await until(() => root.querySelector(startSelector + ':enabled'))
  assert.equal(button.textContent, 'Start demo replay')
  return button
}

test('Home chooses the replay preview and browser Back leaves the saved demo alone', async () => {
  const api = savedDemo()
  const { root, window, render, close } = await mountApp('/', { api })
  try {
    assert.match(root.textContent, /Five cupboards due tomorrow.*Bihar/s)
    assert.equal(root.querySelector('a[href="/play/v6"]').textContent, 'Open interactive chat')
    assert(root.querySelector('a[href="/story"]'))
    assert(root.querySelector('a[href="/play"]'))
    const replay = root.querySelector(`a[href="${capture}"]`)
    assert.match(replay.textContent, /prerecorded/)
    assert.deepEqual(api.calls, [])

    // jsdom does not load a new document on link navigation. Follow the selected link in its history.
    let cancelled
    window.addEventListener('click', event => {
      cancelled = event.defaultPrevented
      event.preventDefault()
      if (!cancelled) window.history.pushState(null, '', replay.href)
    }, { once: true })
    replay.click()
    assert.equal(cancelled, false)
    render()
    const button = await startButton(root)
    assert.match(root.querySelector('#' + button.getAttribute('aria-describedby')).textContent,
      /erase 9 saved messages and 5 purchase orders, including saved receipts and bill checks/)
    assert.equal(root.querySelector('a[href="/"]').textContent, 'Back to Home')
    assert.equal(window.__storyReady, false)

    const back = new Promise(resolve => window.addEventListener('popstate', resolve, { once: true }))
    window.history.back()
    await back
    render()
    assert.equal(window.location.pathname, '/')
    assert(root.querySelector('.munshi-home'))
    assert.deepEqual(api.calls, [['GET', preview]])
  } finally {
    await close()
  }
})

test('direct entry and refresh with script flags only read the preview until an explicit click', async () => {
  const api = savedDemo()
  for (const path of [capture, scriptUrl, scriptUrl]) {
    const { window, root, close } = await mountApp(path, { api })
    try {
      await startButton(root)
      assert.match(root.textContent, /9 saved messages and 5 purchase orders/)
      assert.equal(window.__storyReady, false)
      assert.equal(window.__seek, undefined)
      assert.deepEqual(api.writes, [])
    } finally {
      await close()
    }
  }
  assert.deepEqual(api.calls, Array.from({ length: 3 }, () => ['GET', preview]))
})

test('an explicit click starts one reset and refresh waits for consent again', async () => {
  const api = savedDemo()
  const first = await mountApp(scriptUrl, { api })
  try {
    const button = await startButton(first.root)
    button.click()
    button.click()
    await until(() => first.root.querySelector('[role="status"]')?.textContent === 'Loading Munshi…')
    assert.deepEqual(api.writes, [reset])
  } finally {
    await first.close()
    api.finishReset()
  }

  const refreshed = await mountApp(scriptUrl, { api })
  try {
    await startButton(refreshed.root)
    assert.match(refreshed.root.textContent, /1 saved message and 5 purchase orders/)
    assert.equal(refreshed.window.__storyReady, false)
    assert.deepEqual(api.calls, [['GET', preview], ['POST', reset], ['GET', preview]])
  } finally {
    await refreshed.close()
  }
})
