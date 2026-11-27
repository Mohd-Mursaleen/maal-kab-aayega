export function subtitleWindow(text, progress, size = 12) {
  const words = text.trim().split(/\s+/).filter(Boolean)
  const current = Math.min(words.length - 1, Math.floor(words.length * progress))
  const start = Math.floor(Math.max(0, current) / size) * size
  return { words: words.slice(start, start + size), current: current - start }
}
