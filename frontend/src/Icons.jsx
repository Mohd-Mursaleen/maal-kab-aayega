const paths = {
  back: <path d="m14 6-6 6 6 6M8 12h12" />,
  chevron: <path d="m9 5 7 7-7 7" />,
  down: <path d="m6 9 6 6 6-6" />,
  mic: <><rect x="9" y="2" width="6" height="13" rx="3" /><path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3m-4 0h8" /></>,
  play: <path d="m8 4 12 8-12 8Z" fill="currentColor" stroke="none" />,
  pause: <path d="M7 5h4v14H7zm6 0h4v14h-4z" fill="currentColor" stroke="none" />,
  stop: <rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" stroke="none" />,
  clip: <path d="m8 13 7-7a3 3 0 0 1 4 4l-9 9a5 5 0 0 1-7-7l10-10m-2 9-5 5" />,
  keyboard: <><rect x="2" y="5" width="20" height="14" rx="2" /><path d="M6 9h.01M10 9h.01M14 9h.01M18 9h.01M6 12h.01M10 12h.01M14 12h.01M18 12h.01M7 16h10" /></>,
  send: <path d="m3 3 19 9-19 9 4-9-4-9Zm4 9h15" />,
  close: <path d="m6 6 12 12M6 18 18 6" />,
  pin: <><path d="m9 3 6 0-1 6 4 4H6l4-4-1-6ZM12 13v8" /></>,
  check: <path d="m3 12 5 5L19 6m-6 10 2 1 7-8" />,
  chat: <path d="M21 11.5a9 9 0 0 1-13.5 7.8L2 21l1.7-5.5A9 9 0 1 1 21 11.5ZM8 12h.01M12 12h.01M16 12h.01" />,
  reset: <path d="M3 10a9 9 0 1 1 2 8M3 4v6h6" />,
  calendar: <><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M16 3v4M8 3v4M3 11h18m-10 4 3 2-3 2" /></>,
  truck: <><path d="M1 5h13v12H1zM14 9h4l4 4v4h-8" /><circle cx="5" cy="18" r="2" /><circle cx="18" cy="18" r="2" /></>,
  alert: <><path d="m12 3 10 18H2L12 3ZM12 9v5m0 3h.01" /></>,
  forward: <path d="m14 4 7 6-7 6v-4C8 12 5 14 3 19c0-8 4-11 11-11V4Z" />,
  signal: <path d="M4 19v-3m5 3v-7m5 7V8m5 11V4" />,
  battery: <><rect x="2" y="7" width="17" height="10" rx="2" /><path d="M22 10v4M5 10h11v4H5z" /></>,
}

export default function Icon({ name, size = 20, ...props }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" {...props}>{paths[name] || paths.chat}</svg>
}
