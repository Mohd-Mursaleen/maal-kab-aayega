import { JSDOM } from 'jsdom'
import { fileURLToPath } from 'node:url'
import { setTimeout as delay, setImmediate as nextTurn } from 'node:timers/promises'
import { createServer } from 'vite'
import { mockApi } from './mock-server.mjs'

export async function until(check) {
  for (let i = 0; i < 500; i++) {
    const result = check()
    if (result) return result
    const error = document.querySelector('[role=alert]')
    if (error) throw new Error(error.textContent)
    await delay(10)
  }
  throw new Error('Timed out waiting for ' + check)
}

export async function mountApp(path = '/story?capture=1', options = {}) {
  const { handle, writes } = options.api ?? mockApi(options)
  const requests = []
  const origin = 'http://localhost'
  const dom = new JSDOM('<!doctype html><html><body><div id="root"></div></body></html>', { url: origin + path })
  dom.window.HTMLElement.prototype.scrollIntoView = function () {}
  const originals = new Map()
  for (const [name, value] of Object.entries({ window: dom.window, document: dom.window.document, navigator: dom.window.navigator,
    HTMLElement: dom.window.HTMLElement, SVGElement: dom.window.SVGElement, Element: dom.window.Element, sessionStorage: dom.window.sessionStorage,
    fetch: (url, init) => {
      const req = new Request(new URL(url, origin), init)
      requests.push(req.url)
      return handle(req)
    } })) {
    originals.set(name, Object.getOwnPropertyDescriptor(globalThis, name))
    Object.defineProperty(globalThis, name, { value, configurable: true, writable: true })
  }
  const vite = await createServer({ root: fileURLToPath(new URL('../', import.meta.url)), envDir: false, configFile: false,
    logLevel: 'silent', server: { middlewareMode: true, hmr: false, watch: null, ws: false }, appType: 'custom', optimizeDeps: { noDiscovery: true } })
  const { createElement } = await import('react')
  const { createRoot } = await import('react-dom/client')
  const { flushSync } = await import('react-dom')
  // Keep archived film regressions separate from the public workshop entry.
  const { default: App } = await vite.ssrLoadModule(options.appModule || '/src/LegacyApp.jsx')
  const root = createRoot(document.querySelector('#root'))
  const render = () => flushSync(() => root.render(createElement(App)))
  async function close() {
    flushSync(() => root.unmount())
    await nextTurn()
    await vite.close()
    dom.window.close()
    for (const [key, desc] of originals) {
      if (desc) Object.defineProperty(globalThis, key, desc)
      else delete globalThis[key]
    }
  }
  try {
    render()
    const { pathname, searchParams } = new URL(dom.window.location.href)
    if (pathname === '/story' && searchParams.get('capture') === '1') await until(() => dom.window.__storyReady)
    return { window: dom.window, root: document.querySelector('#root'), writes, requests, render, close }
  } catch (error) { await close(); throw error }
}
