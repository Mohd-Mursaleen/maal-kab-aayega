// Buttons retain focus after clicks; only text entry and the mic dialog own keys.
export function handleStoryKey(event, story, { mic = false, ready = false } = {}) {
  if (mic || event.defaultPrevented || event.repeat || event.altKey || event.ctrlKey || event.metaKey) return
  if (event.target?.isContentEditable || event.target?.closest?.('input, textarea, select, [contenteditable]:not([contenteditable="false"]), [role="textbox"]')) return
  const key = event.key?.toLowerCase()
  if (event.code === 'Space') { event.preventDefault(); if (ready) story.start(); else if (story.auto) story.status === 'paused' ? story.resume() : story.pause(); else story.next() }
  else if (key === 'arrowright') { event.preventDefault(); story.next() }
  else if (key === 'arrowleft') { event.preventDefault(); story.back() }
  else if (key === 'a') { event.preventDefault(); story.setAuto(!story.auto) }
  else if (key === 'r') { event.preventDefault(); story.restart() }
}
