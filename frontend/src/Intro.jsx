import { useEffect, useRef, useState } from "react";
import "./intro.css";

// Opening intro: dark green stage, Munshi arrives, light wipes in,
// he says what he can do, then the curtain lifts to reveal the site.
const TOTAL_MS = 11400;
const VOICE = "/intro/munshi-intro.mp3";
// Card entrances land on the matching spoken phrase in the voice line.
const CARD_DELAYS = ["4s", "6.2s", "8.6s"];
const EXIT_MS = 700;

const cards = [
  {
    icon: (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <rect x="9" y="3" width="6" height="11" rx="3" />
        <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
      </svg>
    ),
    say: "“Kal 5 almari banwani hain.”",
    title: "Bolo, main sun lunga",
    text: "Tell me tomorrow's plan in one voice note.",
  },
  {
    icon: (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M4 5h16v11H9l-5 4z" />
        <path d="M8 9h8M8 12h5" />
      </svg>
    ),
    say: "“Gupta aur Sharma se poochun?”",
    title: "Permission ke saath",
    text: "I ask before messaging any supplier, then track every reply.",
  },
  {
    icon: (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M6 3h12v18l-3-2-3 2-3-2-3 2z" />
        <path d="M9 8h6M9 11h6M9 14h3" />
      </svg>
    ),
    say: "“₹12,000 zyada.”",
    title: "Bill check",
    text: "Bill rate vs PO rate vs gate weight. Mismatch? I flag it.",
    alert: true,
  },
];

export const shouldPlayIntro = () => {
  if (typeof window === "undefined") return false;
  if (/jsdom/i.test(window.navigator?.userAgent || "")) return false;
  if (new URLSearchParams(window.location.search).has("nointro")) return false;
  return true;
};

export default function Intro({ onDone }) {
  const [leaving, setLeaving] = useState(false);
  const [take, setTake] = useState(0);
  const [needsTap, setNeedsTap] = useState(false);
  const finished = useRef(false);
  const timers = useRef([]);
  const voice = useRef(null);

  function playVoice() {
    const audio = voice.current;
    if (!audio) return Promise.reject();
    audio.currentTime = 0;
    return audio.play();
  }
  function withSound() {
    // Restart the whole intro from the top so speech and cards stay in sync.
    setNeedsTap(false);
    playVoice().catch(() => {});
    setTake((value) => value + 1);
  }

  function finish() {
    if (finished.current) return;
    finished.current = true;
    timers.current.forEach(clearTimeout);
    setLeaving(true);
    const audio = voice.current;
    if (audio && !audio.paused && audio.currentTime < audio.duration - 0.4) {
      let level = audio.volume;
      const fade = setInterval(() => {
        level = Math.max(0, level - 0.15);
        audio.volume = level;
        if (!level) {
          clearInterval(fade);
          audio.pause();
        }
      }, 50);
    }
    timers.current = [setTimeout(onDone, EXIT_MS)];
  }

  useEffect(() => {
    voice.current = new window.Audio(VOICE);
    voice.current.preload = "auto";
    playVoice().catch(() => setNeedsTap(true));
    return () => voice.current?.pause();
  }, []);

  useEffect(() => {
    if (finished.current) return;
    timers.current.forEach(clearTimeout);
    const reduced = window.matchMedia?.(
      "(prefers-reduced-motion: reduce)",
    )?.matches;
    timers.current = [setTimeout(finish, reduced ? 3500 : TOTAL_MS)];
    const key = (event) => {
      if (event.key === "Escape" || event.key === "Enter" || event.key === " ")
        finish();
    };
    window.addEventListener("keydown", key);
    document.body.style.overflow = "hidden";
    document.body.classList.add("intro-on");
    return () => {
      timers.current.forEach(clearTimeout);
      window.removeEventListener("keydown", key);
      document.body.style.overflow = "";
      document.body.classList.remove("intro-on");
    };
  }, [take]);

  useEffect(() => {
    if (leaving) {
      document.body.style.overflow = "";
      document.body.classList.remove("intro-on");
    }
  }, [leaving]);

  return (
    <div
      className={"intro" + (leaving ? " intro-leave" : "")}
      role="dialog"
      aria-label="Munshi introduction"
      onPointerDown={(event) => {
        if (needsTap && !event.target.closest(".intro-skip")) withSound();
      }}
    >
      <div className="intro-light" aria-hidden="true" key={"l" + take} />
      <div className="intro-stage" key={"s" + take}>
        <div className="intro-head">
          <img src="/brand/munshi.svg" alt="" className="intro-mascot" />
          <div className="intro-word">
            <span className="intro-name">Munshi</span>
            <span className="intro-tag">Aapki factory ka clerk, by voice.</span>
          </div>
        </div>
        <p className="intro-lead">
          Main yeh kar sakta hoon <span>· here's what I do</span>
        </p>
        <ol className="intro-cards">
          {cards.map((card, index) => (
            <li
              key={card.title}
              className={card.alert ? "alert" : ""}
              style={{ "--d": CARD_DELAYS[index] }}
            >
              <span className="intro-icon">{card.icon}</span>
              <q>{card.say}</q>
              <strong>{card.title}</strong>
              <p>{card.text}</p>
            </li>
          ))}
        </ol>
      </div>
      <button className="intro-skip" onClick={finish}>
        Skip intro <span aria-hidden="true">→</span>
      </button>
      {needsTap && !leaving && (
        <button className="intro-sound" type="button">
          <span aria-hidden="true">🔊</span> Tap to hear Munshi
        </button>
      )}
      <div className="intro-progress" aria-hidden="true" key={"p" + take} />
    </div>
  );
}
