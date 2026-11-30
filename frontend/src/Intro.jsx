import { useEffect, useRef, useState } from "react";
import "./intro.css";

// Gate (dark green, tap to start) -> voiced intro synced to Munshi's line -> site.
// Times are seconds from the moment the voice starts; they follow word timings
// measured on /intro/munshi-intro.mp3 (200 ms lead-in baked into the file).
const VOICE = "/intro/munshi-intro.mp3";
const T = {
  name: 2.45, // "Main hoon Munshi"
  tag: 3.35, // "factory ka clerk"
  light: 4.55, // breath before "Bas boliye"
  card1: 4.9,
  chips: 6.4, // "saamaan main dekh lunga"
  card2: 7.6, // "aapse poochkar"
  approve: 8.4, // "supplier se baat"
  chat1: 9.6, // "har update"
  chat2: 10.2, // "ek hi chat mein"
  card3: 11.05, // "aur bill mein"
  mismatch: 11.5, // "gadbadi"
  stamp: 12.4, // "fauran pakad lunga"
  go: 13.6, // "chaliye, shuru karein"
  exit: 15.0,
};
const EXIT_MS = 700;
const d = (s) => ({ "--d": s + "s" });

export const shouldPlayIntro = () => {
  if (typeof window === "undefined") return false;
  if (/jsdom/i.test(window.navigator?.userAgent || "")) return false;
  if (new URLSearchParams(window.location.search).has("nointro")) return false;
  return true;
};

export default function Intro({ onDone }) {
  const [phase, setPhase] = useState("gate"); // gate | play | leave
  const root = useRef(null);
  const voice = useRef(null);
  const timers = useRef([]);
  const raf = useRef(0);
  const started = useRef(false);
  const done = useRef(false);

  useEffect(() => {
    const audio = new window.Audio(VOICE);
    audio.preload = "auto";
    voice.current = audio;
    document.body.style.overflow = "hidden";
    document.body.classList.add("intro-on");
    const key = (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        started.current ? leave() : begin();
      } else if (event.key === "Escape") leave();
    };
    window.addEventListener("keydown", key);
    return () => {
      window.removeEventListener("keydown", key);
      timers.current.forEach(clearTimeout);
      cancelAnimationFrame(raf.current);
      audio.pause();
      document.body.style.overflow = "";
      document.body.classList.remove("intro-on");
    };
  }, []);

  function react(audio) {
    // Drive --amp from the live voice so Munshi pulses as he talks.
    try {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return;
      const ctx = new Ctx();
      const source = ctx.createMediaElementSource(audio);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 512;
      source.connect(analyser);
      analyser.connect(ctx.destination);
      ctx.resume?.();
      const data = new Uint8Array(analyser.fftSize);
      let smooth = 0;
      const tick = () => {
        analyser.getByteTimeDomainData(data);
        let sum = 0;
        for (let i = 0; i < data.length; i++) {
          const v = (data[i] - 128) / 128;
          sum += v * v;
        }
        const level = Math.min(1, Math.sqrt(sum / data.length) * 5);
        smooth = smooth * 0.6 + level * 0.4;
        root.current?.style.setProperty("--amp", smooth.toFixed(3));
        raf.current = requestAnimationFrame(tick);
      };
      tick();
    } catch {
      /* visual only */
    }
  }

  function begin() {
    if (started.current) return;
    started.current = true;
    const audio = voice.current;
    let go = false;
    const startTimeline = () => {
      if (go) return;
      go = true;
      setPhase("play");
      timers.current.push(setTimeout(leave, T.exit * 1000));
    };
    react(audio);
    audio.addEventListener("playing", startTimeline, { once: true });
    audio.play().catch(startTimeline);
    // If the network is slow, do not hold the visitor on the gate.
    timers.current.push(setTimeout(startTimeline, 1200));
  }

  function leave() {
    if (done.current) return;
    done.current = true;
    timers.current.forEach(clearTimeout);
    const audio = voice.current;
    if (audio && !audio.paused && audio.duration - audio.currentTime > 0.5) {
      let level = 1;
      const fade = setInterval(() => {
        level = Math.max(0, level - 0.15);
        audio.volume = level;
        if (!level) {
          clearInterval(fade);
          audio.pause();
        }
      }, 40);
    }
    document.body.style.overflow = "";
    document.body.classList.remove("intro-on");
    setPhase("leave");
    timers.current = [setTimeout(onDone, EXIT_MS)];
  }

  return (
    <div
      ref={root}
      className={"intro is-" + phase}
      role={phase === "gate" ? "button" : "dialog"}
      tabIndex={phase === "gate" ? 0 : undefined}
      aria-label={phase === "gate" ? "Tap to meet Munshi, with sound" : "Munshi introduction"}
      onClick={(event) => {
        if (phase === "gate" && !event.target.closest(".intro-skip")) begin();
      }}
    >
      <div className="intro-light" style={d(T.light)} aria-hidden="true" />

      {phase === "gate" && (
        <div className="intro-gate">
          <div className="intro-gate-mark" aria-hidden="true">
            <span className="intro-wave" style={{ "--w": 0 }} />
            <span className="intro-wave" style={{ "--w": 1 }} />
            <span className="intro-wave" style={{ "--w": 2 }} />
            <img src="/brand/munshi.svg" alt="" />
          </div>
          <p className="intro-gate-hint">Tap anywhere to begin</p>
        </div>
      )}

      {phase !== "gate" && (
        <div className="intro-stage">
          <div className="intro-head" style={d(T.light)}>
            <div className="intro-avatar">
              <span className="halo" aria-hidden="true" />
              <img src="/brand/munshi.svg" alt="" className="intro-mascot" />
            </div>
            <div className="intro-word">
              <span className="intro-name" style={d(T.name)}>
                Munshi
              </span>
              <span className="intro-tag" style={d(T.tag)}>
                Aapki factory ka clerk, by voice.
              </span>
              <span className="intro-eq" aria-hidden="true">
                {Array.from({ length: 7 }, (_, i) => (
                  <i key={i} style={{ "--k": [0.5, 0.8, 1, 0.7, 0.95, 0.6, 0.4][i] }} />
                ))}
              </span>
            </div>
          </div>

          <ol className="intro-cards">
            <li style={d(T.card1)}>
              <span className="intro-icon mic">
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <rect x="9" y="3" width="6" height="11" rx="3" />
                  <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
                </svg>
              </span>
              <q>Kal 5 almari banwani hain.</q>
              <strong>Bolo, main sun lunga</strong>
              <p>One voice note. I check what material the job needs.</p>
              <div className="chips">
                <span style={d(T.chips)}>Steel coil · 2,000 kg</span>
                <span style={d(T.chips + 0.25)}>Nut-bolt</span>
              </div>
            </li>
            <li style={d(T.card2)}>
              <span className="intro-icon">
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M4 5h16v11H9l-5 4z" />
                  <path d="M8 9h8M8 12h5" />
                </svg>
              </span>
              <strong>Permission ke saath</strong>
              <p>I ask you first, then talk to suppliers. Every update in one chat.</p>
              <span className="approve" style={d(T.approve)}>
                ✓ Haan, poocho
              </span>
              <div className="mini-chat">
                <span style={d(T.chat1)}>
                  <b>Vikram</b> Nut aaj shaam bhejunga.
                </span>
                <span style={d(T.chat2)}>
                  <b>Munshi</b> Gupta ki coil aa gayi.
                </span>
              </div>
            </li>
            <li className="alert" style={d(T.card3)}>
              <span className="intro-icon">
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M6 3h12v18l-3-2-3 2-3-2-3 2z" />
                  <path d="M9 8h6M9 11h6M9 14h3" />
                </svg>
              </span>
              <strong>Bill check</strong>
              <p>Bill rate vs PO rate vs gate weight.</p>
              <div className="rates">
                <span>
                  PO <b>₹62/kg</b>
                </span>
                <span className="bad" style={d(T.mismatch)}>
                  Bill <b>₹68/kg</b>
                </span>
              </div>
              <span className="stamp" style={d(T.stamp)}>
                ₹12,000 zyada
              </span>
            </li>
          </ol>

          <p className="intro-go" style={d(T.go)}>
            Chaliye, shuru karein <span aria-hidden="true">→</span>
          </p>
        </div>
      )}

      <button
        className="intro-skip"
        type="button"
        onClick={(event) => {
          event.stopPropagation();
          leave();
        }}
      >
        Skip intro <span aria-hidden="true">→</span>
      </button>
      {phase === "play" && (
        <div
          className="intro-progress"
          style={{ animationDuration: T.exit + "s" }}
          aria-hidden="true"
        />
      )}
    </div>
  );
}
