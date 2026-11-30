import { useEffect, useRef, useState } from "react";
import {
  materialStatus,
  money,
  newRequestId,
  workshopLabels,
  workshopRequest,
} from "./workshopApi.js";
import "./workshop.css";

const mascot = "/brand/munshi.svg";
const initialGoal = "Kal 5 almari banwani hain.";
const filmUrl = "https://youtu.be/VQKsCqQ5A4g";
const filmThumb = "https://i.ytimg.com/vi/VQKsCqQ5A4g/hqdefault.jpg";
const isTestDom = () =>
  typeof navigator !== "undefined" && /jsdom/i.test(navigator.userAgent || "");
function sfx(name, volume = 0.5) {
  if (typeof window === "undefined" || !window.Audio || isTestDom()) return;
  try {
    const audio = new window.Audio("/chat-sfx/" + name + ".mp3");
    audio.volume = volume;
    audio.play()?.catch?.(() => {});
  } catch {
    /* sound is decoration only */
  }
}
const dateLabel = (value) =>
  new Date(value + "T12:00:00").toLocaleDateString("en-IN", {
    day: "numeric",
    month: "short",
  });

function Mark({ large = false }) {
  return (
    <img
      className={large ? "mascot mascot-large" : "mascot"}
      src={mascot}
      alt="Munshi, the folded-paper factory clerk"
    />
  );
}

export default function Workshop() {
  const [state, setState] = useState(null);
  const [mode, setMode] = useState("home");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [draft, setDraft] = useState("");
  const [guide, setGuide] = useState([]);
  const [step, setStep] = useState(0);
  const [recording, setRecording] = useState(false);
  const [voiceNote, setVoiceNote] = useState("");
  const [simulationActor, setSimulationActor] = useState("gupta");
  const [simulationText, setSimulationText] = useState(
    "PO 451 ki coil kal bhejunga. Aaj nahi aayegi.",
  );
  const [rate, setRate] = useState("68");
  const [qty, setQty] = useState("2000");
  const [sound, setSound] = useState(false);
  const [effects, setEffects] = useState(true);
  const heard = useRef(0),
    effectTimers = useRef([]);
  const locked = useRef(false),
    retryAction = useRef(null),
    recorder = useRef(null),
    clip = useRef(null),
    bottom = useRef(null),
    recordingTimer = useRef(null),
    mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    workshopRequest("guide")
      .then(setGuide)
      .catch(() => {});
    return () => {
      mounted.current = false;
      clearTimeout(recordingTimer.current);
      if (recorder.current) {
        recorder.current.cancelled = true;
        recorder.current.stream.getTracks().forEach((t) => t.stop());
        if (recorder.current.state === "recording") recorder.current.stop();
      }
      clip.current?.pause();
    };
  }, []);
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "auto", block: "nearest" });
  }, [state?.messages?.length]);
  useEffect(() => {
    const messages = state?.messages || [];
    const fresh = messages.slice(heard.current);
    const first = heard.current === 0;
    heard.current = messages.length;
    if (first || !effects || !fresh.length) return;
    effectTimers.current.forEach(clearTimeout);
    effectTimers.current = [];
    let delay = 0;
    fresh.slice(0, 4).forEach((message) => {
      const sound =
        message.sender === "user"
          ? message.chat_id === "owner"
            ? ["send", 0.45]
            : ["pop", 0.5]
          : message.kind === "alert"
            ? ["alert-tick", 0.6]
            : ["notification-ping", 0.4];
      effectTimers.current.push(setTimeout(() => sfx(...sound), delay));
      delay += message.sender === "user" ? 420 : 520;
    });
  }, [state?.messages?.length, effects]);
  useEffect(() => () => effectTimers.current.forEach(clearTimeout), []);

  async function run(action) {
    if (locked.current) return;
    locked.current = true;
    setBusy(true);
    setError("");
    retryAction.current = action;
    try {
      await action();
      retryAction.current = null;
    } catch (err) {
      setError(err.message || "Connection unavailable. Please retry.");
    } finally {
      locked.current = false;
      setBusy(false);
    }
  }
  function playCue(cue) {
    clip.current?.pause();
    if (sound && cue) {
      clip.current = new Audio("/brand/voices/" + cue + ".mp3");
      clip.current
        .play()
        .catch(() =>
          setVoiceNote(
            "Audio playback was blocked. The transcript is still visible.",
          ),
        );
    }
  }
  function start(nextMode) {
    run(async () => {
      const saved = await workshopRequest("session", {});
      let current = saved;
      if (nextMode === "guide" && saved.messages.length > 1) {
        if (
          !window.confirm(
            "Restart only your workshop history for the guided demo? Other visitors are not affected.",
          )
        )
          return;
        current = await workshopRequest("reset", {});
      }
      const steps = guide.length ? guide : await workshopRequest("guide");
      setGuide(steps);
      setState(current);
      setMode(nextMode);
      setStep(0);
      setVoiceNote("");
      if (nextMode === "guide") setDraft("");
    });
  }
  function request(path, body, onSuccess) {
    const payload = { ...body, request_id: newRequestId() };
    run(async () => {
      const next = await workshopRequest(path, payload);
      setState(next);
      onSuccess?.(next);
    });
  }
  function send(text = draft) {
    if (!text.trim()) return;
    request("turn", { actor: "owner", text }, () => {
      setDraft((current) => (current === text ? "" : current));
      setVoiceNote("");
    });
  }
  function nextStep() {
    const next = guide[step];
    if (!next) return;
    const path = next.action || "turn";
    const payload =
      path === "invoice"
        ? { rate: next.rate, qty: next.qty }
        : path === "later"
          ? {}
          : { actor: next.actor, text: next.text };
    request(path, payload, () => {
      setStep(step + 1);
      playCue(next.cue);
    });
  }
  function reset() {
    if (!window.confirm("Reset only your workshop chat and records?")) return;
    run(async () => {
      setState(await workshopRequest("reset", {}));
      setStep(0);
      setDraft("");
      setVoiceNote("");
      clip.current?.pause();
    });
  }
  async function microphone() {
    if (recording) {
      if (recorder.current?.state === "recording") recorder.current.stop();
      return;
    }
    if (!state.live_voice) {
      setVoiceNote(
        "Live transcription is off on this server. Type your message, use Wispr Flow on your keyboard, or run the guided demo.",
      );
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setVoiceNote(
        "Microphone recording needs HTTPS or localhost and a supported browser. You can still type.",
      );
      return;
    }
    if (locked.current) return;
    locked.current = true;
    setBusy(true);
    setError("");
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!mounted.current) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }
      const take = new window.MediaRecorder(stream),
        chunks = [];
      recorder.current = take;
      take.ondataavailable = (event) => {
        if (event.data.size) chunks.push(event.data);
      };
      take.onerror = () => {
        take.cancelled = true;
        clearTimeout(recordingTimer.current);
        stream.getTracks().forEach((track) => track.stop());
        if (take.state === "recording") take.stop();
        locked.current = false;
        if (mounted.current) {
          setRecording(false);
          setBusy(false);
          setVoiceNote(
            "Recording failed. Your message was not sent; please type or try again.",
          );
        }
        recorder.current = null;
      };
      take.onstop = async () => {
        clearTimeout(recordingTimer.current);
        stream.getTracks().forEach((track) => track.stop());
        setRecording(false);
        if (take.cancelled) return;
        setVoiceNote("Transcribing your recording. Nothing has been sent yet.");
        try {
          const form = new FormData();
          form.append(
            "audio",
            new Blob(chunks, { type: take.mimeType }),
            take.mimeType.includes("mp4") ? "voice.mp4" : "voice.webm",
          );
          const result = await workshopRequest("voice", form);
          if (!mounted.current) return;
          if (result.confidence < 0.45)
            setVoiceNote(
              "That recording was unclear. Please record again or type it. Nothing was sent.",
            );
          else {
            setDraft(result.text);
            setVoiceNote(
              "Check the recognised words, then press Send. No supplier has been contacted.",
            );
          }
        } catch (err) {
          setVoiceNote(err.message);
        } finally {
          locked.current = false;
          setBusy(false);
          recorder.current = null;
        }
      };
      take.start();
      setRecording(true);
      setVoiceNote("Recording. Tap Stop when finished, up to one minute.");
      recordingTimer.current = setTimeout(() => {
        if (take.state === "recording") take.stop();
      }, 60000);
    } catch (err) {
      stream?.getTracks().forEach((track) => track.stop());
      locked.current = false;
      setBusy(false);
      setVoiceNote(
        err.name === "NotAllowedError"
          ? "Microphone permission was denied. Allow it in your browser or type your message."
          : "The microphone could not start. You can still type your message.",
      );
    }
  }

  const ownerMessages =
    state?.messages.filter((message) => message.chat_id === "owner") || [];
  const suppliers =
    state?.messages.filter((message) =>
      ["gupta", "sharma", "vikram"].includes(message.chat_id),
    ) || [];
  const activeSupplier =
    mode === "guide" && step === 2 ? "gupta" : suppliers.at(-1)?.chat_id;
  const activeMessages = suppliers
    .filter((message) => message.chat_id === activeSupplier)
    .slice(-5);
  const materials =
    state?.pos.flatMap((po) =>
      po.lines
        .filter(
          (line) =>
            (po.po_number === 451 && line.item === "CR coil") ||
            (po.po_number === 448 && line.item === "nut 6x6"),
        )
        .map((line) => ({ ...line, supplier: po.supplier })),
    ) || [];
  const invoice = state?.invoices.at(-1);
  const coil = materials.find((line) => line.item === "CR coil");
  const alerts =
    state?.messages.filter((message) => message.kind === "alert") || [];
  const next = guide[step];

  return (
    <div className="workshop-shell">
      <a href="#main" className="skip-link">
        Skip to workshop
      </a>
      <div className="sim-banner" role="note">
        <strong>Simulation</strong>
        <span>
          This is a prototype demo, not a live product. Suppliers, WhatsApp
          chats and bills are simulated. No real messages are sent to anyone.
        </span>
      </div>
      <header className="topbar">
        <a
          href="#main"
          className="brand"
          onClick={(event) => {
            event.preventDefault();
            if (!busy) {
              clip.current?.pause();
              setError("");
              retryAction.current = null;
              setMode("home");
            }
          }}
        >
          <Mark />
          <span>
            Munshi<small>aapka factory clerk</small>
          </span>
        </a>
        <span className="top-note">Your factory clerk, by voice.</span>
        {mode !== "home" && (
          <button className="quiet" disabled={busy} onClick={reset}>
            Reset my demo
          </button>
        )}
        {mode === "home" && (
          <span className="contest-note">HackOS × Wispr Flow</span>
        )}
        <button
          className="quiet sound-toggle"
          aria-pressed={effects}
          title={effects ? "Mute chat sounds" : "Turn on chat sounds"}
          onClick={() => {
            const next = !effects;
            setEffects(next);
            if (next) sfx("pop", 0.4);
          }}
        >
          <span aria-hidden="true">{effects ? "🔊" : "🔇"}</span>
          <span className="sr-only">Chat sounds {effects ? "on" : "off"}</span>
        </button>
      </header>
      {mode === "home" ? (
        <main id="main" className="home" data-enter>
          <section className="welcome">
            <div className="welcome-copy">
              <p className="eyebrow">
                <span className="live-dot" aria-hidden="true" />
                Live prototype · Verma ji's cupboard workshop, Bihar
              </p>
              <h1>
                A voice-first clerk
                <br />
                for your <em>factory</em>.
              </h1>
              <p className="lead">
                The owner says one line in Hinglish. Munshi asks before messaging
                suppliers, keeps every update in one chat, and catches a bill
                that doesn't match the agreed rate.
              </p>
              <div className="welcome-actions">
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() => start("guide")}
                >
                  Watch guided demo <span aria-hidden="true">→</span>
                </button>
                <button disabled={busy} onClick={() => start("free")}>
                  Try it yourself
                </button>
              </div>
              <a
                className="film-link"
                href={filmUrl}
                target="_blank"
                rel="noopener noreferrer"
              >
                <span className="play" aria-hidden="true">▶</span>
                <span>
                  Watch the demo on YouTube
                  <small>2 min film</small>
                </span>
              </a>
              <p className="boundary">
                Working web prototype. Supplier conversations are simulated
                locally. No real WhatsApp messages are sent.
              </p>
              {busy && <p role="status">Opening your own workshop…</p>}
            </div>
            <div
              className="welcome-art"
              aria-label="A sample Munshi chat in Hinglish"
              role="img"
            >
              <img src="/brand/cupboard.svg" alt="" className="cupboard" />
              <div className="chat-card" aria-hidden="true">
                <div className="chat-card-head">
                  <img src={mascot} alt="" />
                  <span>
                    Munshi<small>online</small>
                  </span>
                </div>
                <p className="bubble owner" style={{ "--d": "0.4s" }}>
                  <span className="wave" />
                  Kal 5 almari banwani hain.
                </p>
                <p className="bubble munshi" style={{ "--d": "1.1s" }}>
                  Ji. Gupta aur Sharma se current order ka status poochun?
                </p>
                <p className="bubble owner" style={{ "--d": "1.8s" }}>
                  Haan, poocho.
                </p>
                <p className="bubble munshi alert" style={{ "--d": "2.5s" }}>
                  Gupta ke bill mein ₹68/kg hai, PO mein ₹62 tay tha. 2,000 kg par
                  <strong> ₹12,000 zyada.</strong>
                </p>
              </div>
              <div className="large-mark">
                <Mark large />
              </div>
              <span className="paper-label">Bolo. Main hisaab rakhta hoon.</span>
            </div>
          </section>
          <section className="how" aria-labelledby="how-heading">
            <h2 id="how-heading">How Munshi works</h2>
            <ol>
              <li>
                <span className="num">01</span>
                <strong>Bolo</strong>
                <p>Say tomorrow's plan in one voice note. Munshi checks the material list and open orders.</p>
              </li>
              <li>
                <span className="num">02</span>
                <strong>Permission first</strong>
                <p>Munshi asks before contacting any supplier, then brings their replies into one chat.</p>
              </li>
              <li>
                <span className="num">03</span>
                <strong>Bill check</strong>
                <p>Bill rate vs PO rate vs gate weight. A mismatch gets flagged and a corrected bill requested.</p>
              </li>
            </ol>
          </section>
          <section className="film" aria-labelledby="film-heading">
            <a
              className="film-card"
              href={filmUrl}
              target="_blank"
              rel="noopener noreferrer"
            >
              <img src={filmThumb} alt="Munshi demo film on YouTube" loading="lazy" />
              <span className="film-play" aria-hidden="true">▶</span>
            </a>
            <div>
              <p className="eyebrow">The 2-minute film</p>
              <h2 id="film-heading">See Verma ji's day with Munshi.</h2>
              <p className="lead">
                From one spoken plan to a delayed truck, a backup supplier and an
                overcharged bill, in one chat.
              </p>
              <a className="text-link" href={filmUrl} target="_blank" rel="noopener noreferrer">
                Watch on YouTube ↗
              </a>
            </div>
          </section>
          <footer className="home-foot">
            <span>Built by Mursaleen + Prachi</span>
            <span>HackOS × Wispr Flow · Round 2</span>
          </footer>
        </main>
      ) : (
        <main id="main" className="workshop-main">
          <div className="workshop-title">
            <div>
              <p className="eyebrow">Verma ji's workshop</p>
              <h1>
                {mode === "guide"
                  ? "From tomorrow’s plan to the bill."
                  : "Talk to your factory clerk."}
              </h1>
            </div>
            <div className="day">
              <span>Demo day</span>
              <strong>{state && dateLabel(state.demo_today)}</strong>
            </div>
          </div>
          <div className="workspace">
            <section className="chat-panel" aria-labelledby="chat-heading">
              <div className="chat-heading">
                <Mark />
                <div>
                  <h2 id="chat-heading">Munshi</h2>
                  <p>One owner chat · local prototype</p>
                </div>
                <span className="status-dot" aria-label="Workshop active" />
              </div>
              <div
                className="chat-log"
                role="log"
                aria-label="Owner and Munshi conversation"
                aria-live="polite"
              >
                <div className="chat-date">
                  {state && dateLabel(state.demo_today)} · Demo conversation
                </div>
                {ownerMessages.map((message) => (
                  <article
                    key={message.id}
                    className={
                      "bubble " +
                      (message.sender === "user" ? "outgoing" : "") +
                      (message.kind === "alert" ? " alert" : "")
                    }
                    lang="hi"
                  >
                    <span className="speaker">
                      {message.sender === "user"
                        ? "Verma ji"
                        : message.kind === "alert"
                          ? "Munshi · needs attention"
                          : "Munshi"}
                    </span>
                    <p>{message.text}</p>
                  </article>
                ))}
                <div ref={bottom} />
              </div>
              {state?.approval && mode === "free" && (
                <div className="approval">
                  <p>Nothing new goes to suppliers until you approve.</p>
                  <div>
                    <button
                      className="primary"
                      disabled={busy}
                      onClick={() => send("Haan, poocho.")}
                    >
                      Yes, ask them
                    </button>
                    <button disabled={busy} onClick={() => send("Nahi")}>
                      Don’t send
                    </button>
                  </div>
                </div>
              )}
              {mode === "guide" ? (
                <div className="guide-controls">
                  <div className="guide-meta">
                    <span>
                      Guided demo · {Math.min(step + 1, guide.length)} /{" "}
                      {guide.length}
                    </span>
                    <label>
                      <input
                        type="checkbox"
                        checked={sound}
                        onChange={(event) => {
                          setSound(event.target.checked);
                          clip.current?.pause();
                        }}
                      />{" "}
                      Demo voice clips
                    </label>
                  </div>
                  <progress value={step} max={guide.length} />
                  {next ? (
                    <>
                      <p>
                        {next.action === "later"
                          ? "A few days later. The clock advances, not the delivery status."
                          : next.action === "invoice"
                            ? "Structured bill fields enter the real rate check, no photo OCR."
                            : next.actor === "owner"
                              ? "Owner input → Munshi → permission or answer."
                              : "Simulated supplier / gate input → saved record → owner update."}
                      </p>
                      <button
                        className="primary next-step"
                        disabled={busy}
                        onClick={nextStep}
                      >
                        {busy ? "Updating workshop…" : next.label}{" "}
                        <span aria-hidden="true">→</span>
                      </button>
                    </>
                  ) : (
                    <div className="demo-finished">
                      <strong>
                        Bill discrepancy flagged. Correction requested.
                      </strong>
                      <p>
                        No refund or corrected invoice is assumed. The nuts have
                        not been marked received.
                      </p>
                      <button
                        className="primary"
                        onClick={() => setMode("free")}
                      >
                        Try this workshop yourself
                      </button>
                    </div>
                  )}
                  <button
                    className="text-button"
                    disabled={busy}
                    onClick={() => setMode("free")}
                  >
                    Leave the guide and type freely
                  </button>
                </div>
              ) : (
                <form
                  className="composer"
                  onSubmit={(event) => {
                    event.preventDefault();
                    send();
                  }}
                >
                  <label htmlFor="owner-draft">Your message to Munshi</label>
                  <div className="compose-row">
                    <textarea
                      id="owner-draft"
                      rows="2"
                      maxLength="2000"
                      value={draft}
                      onChange={(event) => setDraft(event.target.value)}
                      placeholder="Kal 5 almari banwani hain."
                      disabled={busy}
                    />
                    <button
                      type="button"
                      className={recording ? "recording" : ""}
                      onClick={microphone}
                      disabled={busy && !recording}
                      aria-label={recording ? "Stop recording" : "Record voice"}
                    >
                      {recording ? "Stop" : "Mic"}
                    </button>
                    <button
                      className="primary"
                      disabled={busy || !draft.trim()}
                    >
                      Send
                    </button>
                  </div>
                  {!state?.goal && (
                    <button
                      className="text-button"
                      type="button"
                      disabled={busy}
                      onClick={() => setDraft(initialGoal)}
                    >
                      Use the five-cupboard starting message
                    </button>
                  )}
                  <p className="input-help">
                    Speak with the mic when enabled, or dictate using Wispr Flow
                    on your keyboard. Always review before sending.
                  </p>
                </form>
              )}
              {voiceNote && (
                <p className="voice-note" role="status">
                  {voiceNote}
                </p>
              )}
            </section>
            <aside
              className="workshop-record"
              aria-label="Material records and supplier activity"
            >
              <section className="record-section">
                <h2>What changed at the factory</h2>
                {state?.goal ? (
                  <p className="goal">
                    5 steel cupboards · needed{" "}
                    {dateLabel(state.goal.needed_date)}
                  </p>
                ) : (
                  <p>
                    Start with what needs making. Munshi will check the
                    workshop’s prepared material list.
                  </p>
                )}
                <div className="materials">
                  {materials.map((line) => (
                    <div className="material-row" key={line.id}>
                      <div className="material-name">
                        <img
                          src={
                            line.item === "CR coil"
                              ? "/brand/coil.svg"
                              : "/brand/nuts.svg"
                          }
                          alt=""
                        />
                        <div>
                          <h3>
                            {line.item === "CR coil"
                              ? "Steel coil"
                              : "Nuts for cupboards"}
                          </h3>
                          <span>
                            {line.supplier} · existing order {line.po_number}
                          </span>
                        </div>
                      </div>
                      <p>
                        {materialStatus(
                          line,
                          line.item === "nut 6x6"
                            ? state.dispatch_requests?.[0]
                            : null,
                        )}
                      </p>
                    </div>
                  ))}
                </div>
                <p className="fine-print">
                  Prepared workshop checklist, not automatic product design. The
                  2,000 kg coil order is factory stock, not the amount needed
                  for five cupboards.
                </p>
              </section>
              <section className="record-section supplier-activity">
                <div className="section-label">
                  <h2>Supplier activity</h2>
                  <span>Simulated</span>
                </div>
                {activeSupplier ? (
                  <>
                    <h3>{workshopLabels[activeSupplier]}</h3>
                    {activeMessages.map((message) => (
                      <div
                        key={message.id}
                        className={
                          "supplier-message " +
                          (message.sender === "agent" ? "request" : "reply")
                        }
                      >
                        <span>
                          {message.sender === "agent"
                            ? "Munshi → supplier"
                            : message.sender === "user"
                              ? "Supplier → Munshi"
                              : "Munshi records"}
                        </span>
                        <p lang="hi">{message.text}</p>
                      </div>
                    ))}
                  </>
                ) : (
                  <p>
                    No supplier has been contacted. The owner’s permission comes
                    first.
                  </p>
                )}
              </section>
              {invoice && (
                <section
                  className={
                    "record-section bill-section " +
                    (coil?.invoice_status === "under_review"
                      ? "bill-alert"
                      : "")
                  }
                >
                  <h2>Bill G-118</h2>
                  <dl>
                    <div>
                      <dt>Agreed</dt>
                      <dd>₹62 / kg</dd>
                    </div>
                    <div>
                      <dt>Billed</dt>
                      <dd>₹{money(invoice.rate)} / kg</dd>
                    </div>
                    <div>
                      <dt>
                        {coil?.status === "received"
                          ? "Weighed at gate"
                          : "Invoice quantity"}
                      </dt>
                      <dd>
                        {money(
                          coil?.status === "received"
                            ? coil.received_qty
                            : invoice.qty,
                        )}{" "}
                        kg
                      </dd>
                    </div>
                  </dl>
                  <strong>
                    {coil?.invoice_status === "under_review"
                      ? `₹${money((invoice.rate - 62) * (coil.status === "received" ? coil.received_qty : invoice.qty))} extra before GST`
                      : coil?.invoice_status === "matched"
                        ? "Rate now matches the order"
                        : "Rate below the agreed price"}
                  </strong>
                  <p>
                    Rate comparison only. Freight and tax are separate. A flag
                    is not recovered savings.
                  </p>
                </section>
              )}
              {mode === "free" && (
                <details className="simulation-tools">
                  <summary>Try supplier replies and bills</summary>
                  <p>
                    These controls simulate factory inputs, not real supplier
                    messages. Each one uses the same backend as the guide.
                  </p>
                  <label htmlFor="sim-actor">Who is speaking?</label>
                  <select
                    id="sim-actor"
                    value={simulationActor}
                    disabled={busy}
                    onChange={(event) => setSimulationActor(event.target.value)}
                  >
                    {["gupta", "sharma", "vikram", "store"].map((actor) => (
                      <option key={actor} value={actor}>
                        {workshopLabels[actor]}
                      </option>
                    ))}
                  </select>
                  <label htmlFor="sim-text">Supplier or gate transcript</label>
                  <textarea
                    id="sim-text"
                    rows="3"
                    maxLength="2000"
                    disabled={busy}
                    value={simulationText}
                    onChange={(event) => setSimulationText(event.target.value)}
                  />
                  <button
                    disabled={busy || !simulationText.trim()}
                    onClick={() =>
                      request("turn", {
                        actor: simulationActor,
                        text: simulationText,
                      })
                    }
                  >
                    Send simulated input
                  </button>
                  <button disabled={busy} onClick={() => request("later", {})}>
                    Move demo ahead two days
                  </button>
                  <form
                    onSubmit={(event) => {
                      event.preventDefault();
                      request("invoice", {
                        rate: Number(rate),
                        qty: Number(qty),
                      });
                    }}
                  >
                    <h3>Supply invoice fields</h3>
                    <label htmlFor="invoice-rate">Bill rate, ₹ per kg</label>
                    <input
                      id="invoice-rate"
                      type="number"
                      min="0.01"
                      max="10000"
                      step="0.01"
                      required
                      value={rate}
                      disabled={busy}
                      onChange={(event) => setRate(event.target.value)}
                    />
                    <label htmlFor="invoice-qty">Bill weight, kg</label>
                    <input
                      id="invoice-qty"
                      type="number"
                      min="0.01"
                      max="100000"
                      step="0.01"
                      required
                      value={qty}
                      disabled={busy}
                      onChange={(event) => setQty(event.target.value)}
                    />
                    <button disabled={busy}>Check supplied bill</button>
                  </form>
                </details>
              )}
              <details className="prototype-notes">
                <summary>What this prototype does</summary>
                <p>
                  Hindi, Hinglish and English use bounded extraction rules for
                  this workshop. Live speech needs a configured Groq key and
                  server permission. Demo voice clips are prerecorded
                  performances. WhatsApp delivery, general material planning and
                  invoice-photo OCR are not connected.
                </p>
                <p>
                  Your session is separate from other visitors. Reset only
                  affects your history. Don’t enter personal or customer data.
                </p>
              </details>
            </aside>
          </div>
          <div className="workshop-footer">
            Speak → save the order update → check the bill.{" "}
            <span>
              {alerts.length} current {alerts.length === 1 ? "alert" : "alerts"}{" "}
              · no real WhatsApp sends
            </span>
          </div>
        </main>
      )}
      {error && (
        <div className="error-banner" role="alert">
          <p>{error}</p>
          <button
            disabled={busy}
            onClick={() => retryAction.current && run(retryAction.current)}
          >
            Retry that action
          </button>
        </div>
      )}
    </div>
  );
}
