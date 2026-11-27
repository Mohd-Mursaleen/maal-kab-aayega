import { useEffect, useRef, useSyncExternalStore } from 'react'
import { useAudio } from '../audio.js'
import { chapters } from './script.js'
import { StoryRunner } from './runner.js'
export default function useStory() {
  const ref = useRef(null)
  if (!ref.current) ref.current = new StoryRunner()
  const runner = ref.current
  const state = useSyncExternalStore(runner.subscribe, runner.getSnapshot)
  const audio = useAudio()
  useEffect(() => { runner.init(); return () => runner.dispose() }, [runner])
  return { ...state, chapters, subtitle: audio.playing || (state.status === 'paused' && audio.key) ? { text: audio.text, progress: audio.progress } : null, start: runner.start, next: runner.next, back: runner.back, pause: runner.pause, resume: runner.resume, restart: runner.restart, setAuto: runner.setAuto, live: runner.live }
}
