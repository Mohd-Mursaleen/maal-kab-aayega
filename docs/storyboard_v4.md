# Maal Kab Aayega v4: storyboard and contract (source of truth for chunks A, B, C)

Written 27 Nov 2026, 23:35 IST by iota (orchestrator). Every builder reads this whole file first. Where this file and any older doc disagree, this file wins. Where Mursaleen's decisions (plan_v4.md) and this file disagree, tell the orchestrator; do not guess.

## 0. One paragraph

Verma ji owns a small fastener factory in Pune and does his own buying. Twenty vendors, all on WhatsApp. Everyone says "kal". Nobody tracks which purchase order (PO) was sent, what was dispatched, what reached the gate, which bill came and whether the bill matches the order. v4 shows that pain from Verma ji's eyes, then gives him ONE chat, "Maal Kab Aayega", which he talks to with Wispr Flow (hold the Flow Bubble, speak, lift, polished text lands in the WhatsApp text box, he checks it, presses Send). The agent asks every vendor, reads their messy typed replies and photos, and sends him one clean summary. The hero moment: Gupta's bill G-118 charges Rs 68/kg where PO 451 said Rs 62/kg on 2,000 kg received by weight, Rs 12,000 extra before GST, flagged BEFORE payment. Second, shorter beat: Sharma's nuts will reach a day after the PO date; the agent warns Verma ji the same afternoon, early enough to act.

## 1. Hard rules (from Mursaleen, 27 Nov)

- Hero = Verma ji, FACTORY OWNER. Never say "purchase manager", "procurement", "buyer persona", "GRN" on screen or in audio. Simple words only.
- NO voice notes anywhere. No WhatsApp mic button in the composer (the real WhatsApp mic icon may exist in the UI chrome, but nobody uses it, no audio bubbles, no waveform bubbles, no vendor voice notes).
- Only Verma ji uses Wispr Flow (Android Flow Bubble). Vendors and the store keeper send messy TYPED text plus photos (challan, invoice, truck).
- Remove confirmation chatter: no "sahi hai?", "dhanyavaad", "itna bhej do", "haan sir sahi hai". The agent asks a question only when a field is genuinely ambiguous (none in this story).
- Terms allowed and explained once each, in plain Hinglish: PO (purchase order), dispatch, challan, bill (invoice). Digits on documents and screen; Hindi number words in every spoken line (existing normaliser backend/app/speech.py handles this).
- Honesty: everything the story shows the agent doing is real backend code with tests (rate check, delay check, PO tracking, dictated-text intake, vendor routing, summaries). Vendor replies and documents are labelled fixtures. No OCR claim (invoice fields come from a fixture JSON next to the photo, labelled as such). No real WhatsApp delivery, no accounting hold, no Wispr Flow bundled in Docker. The story mode is an animated replay of fixtures driven by the real backend.
- Rate-flip proof must work: edit backend/media/fixtures/invoices/G-118.json rate 68 -> 62, reset, replay: no alert, summary says bill matches PO. Back to 68: alert returns. Never hardcode the punchline.
- Look: Roblox-style blocky 3D world on the LEFT (about 60% width), realistic Android phone with a pixel-accurate WhatsApp Android clone (light theme) on the RIGHT. Yellow word-by-word captions bottom-left. SFX on every beat. Fluid motion, no jumps.
- A swappable 6 to 8 s slot for Mursaleen's real Wispr Flow clip (he records it 28 Nov). Until then the slot shows a labelled placeholder frame ("Built by voice. Real Wispr Flow clip goes here.") that the video pipeline can replace by file name.

## 2. Cast (consistent across all images)

Style block (paste verbatim into every image prompt): 3D render in a blocky toy-like style (Roblox-like): characters built from simple boxes and cylinders, square heads with flat painted faces (two dot/oval eyes, simple mouth), no fingers (mitt/block hands), smooth plastic materials, soft studio lighting with gentle shadows, slightly saturated warm colours, shallow depth of field. Clean, cheerful, like a stylised animated short. Landscape 16:9, cinematic framing, subject large in frame. Indian small-factory setting in Pune. NO text, letters, numbers, logos or brands anywhere unless the prompt asks for a sign. No real people. No watermark.

- VERMA JI (hero, factory owner, about 50): blocky, light-brown skin, short black hair with grey at the temples, neat black moustache, half-rim reading glasses pushed up on his head, light-blue half-sleeve shirt with a pen in the pocket, grey trousers, a phone always in his hand, a steel chai glass on his desk. Kind, tired, decisive.
- RAJU (worker): young, blocky, blue overalls, yellow helmet, pushes an EMPTY yellow trolley.
- SHANKAR (store keeper at the gate): older, blocky, khaki shirt, orange cap, holds a clipboard and a weigh slip, stands by the factory gate weighbridge.
- SHARMA JI (vendor, nuts and washers): older, grey hair, grey moustache, round belly, light-blue checked shirt, in a small nut-and-bolt shop.
- GUPTA JI (vendor, steel coil): middle-aged, bald, glasses, white kurta, gold watch, in a steel yard with coils.
- PATEL (vendor, cartons): young, blocky, green polo, in a carton godown with stacked boxes.
- AGENT: never drawn as a mascot or robot. The agent is only the chat on the phone. (A soft glowing WhatsApp-green dot on the factory map is allowed once, in the fan-out beat.)
- SETTING: small fastener factory: grey machines, racks of nuts and bolts, one EMPTY coil rack, a gate with a weighbridge, a small office with a wooden desk, wall clock, ceiling fan, a loud godown with a colourful Indian lorry (orange and green, no text).

## 3. Data: the fixtures that drive the story

Demo today = Friday 27 Nov 2026 (existing DEMO_TODAY). Chats (backend/app/db.py seed): rename kinds to match this story.

| chat_id | name | kind | who types |
|---|---|---|---|
| owner | Maal Kab Aayega | owner (Verma ji's single chat with the agent) | Verma ji via Flow Bubble |
| sharma | Sharma Fasteners | vendor | Sharma ji, messy text |
| gupta | Gupta Steel | vendor | Gupta ji, messy text + challan + invoice photos |
| patel | Patel Packaging | vendor | Patel, messy text |
| store | Gate (Shankar) | store | store keeper, text + weigh slip |

Keep the existing seeded POs. Add rate per line (the agreed PO rate, basic, before GST):

| PO | vendor | lines | rate | due |
|---|---|---|---|---|
| 448 | sharma | 5,000 nut 6x6 pcs; 2,000 washer M6 pcs | Rs 1.20/pc; Rs 0.40/pc | 2026-11-28 (Sat) |
| 451 | gupta | 2,000 kg CR coil (change unit from "2 ton" to 2000 kg) | Rs 62/kg | 2026-11-27 (today), needed for line 2 |
| 452 | gupta | 1,000 kg HR sheet | Rs 58/kg | 2026-12-01 |
| 455 | patel | 800 carton pcs | Rs 18/pc | 2026-11-29 |
| 456 | patel | 300 carton pcs | Rs 18/pc | 2026-12-02 |

Fixtures directory (new): backend/media/fixtures/
- vendor_replies.json: ordered list of vendor messages the story feeds in (chat_id, text, optional image file, optional doc ref). Each is labelled `"fixture": true` in the API response meta.
- invoices/G-118.json: `{"invoice_no":"G-118","vendor":"gupta","po_number":451,"item":"CR coil","qty":2000,"unit":"kg","rate":68,"gst_percent":18,"freight":1500,"date":"2026-11-27","image":"/img/docs/invoice-g118.webp","source":"fixture (no OCR)"}`. The judge edits `rate` here for the flip test.
- challans/G-118-challan.json: `{"challan_no":"GS/1142","po_number":451,"item":"CR coil","qty":2000,"unit":"kg","vehicle":"MH12 AB 4521","image":"/img/docs/challan-gupta.webp"}`.
- po_pdfs: rendered as HTML document views in the frontend from /api/pos (not images), so the PO 451 row can be highlighted.

## 4. The agent's real logic (chunk A builds and tests it)

1. Owner text intake: POST /api/chats/owner/text {text} (dictated or typed Hinglish). Parser (rules + optional LLM when GROQ_API_KEY set, same pattern as extractor.py) recognises:
   - ask_status: vendors named (Gupta, Sharma, Patel), items/POs mentioned ("coil", "nut", "451") -> the agent posts ONE outgoing message per vendor in that vendor's chat (sender 'agent'), e.g. to gupta: "451 wali coil nikli? Gaadi number bhejna." to sharma: "448 ke nut kab nikalenge?" Returns the list of routed messages so the UI can animate them.
   - request_revised_bill: "Gupta se revised bill mangao" -> agent to gupta: "451 ka rate 62 tha, bill G-118 mein 68 hai. Revised bill bhej do." (numbers from the DB and invoice, never literal).
   - urge_dispatch: "Sharma ko bolo aaj hi nikaalo" -> agent to sharma: "448 ke nut aaj hi nikaal do, kal line pe chahiye." (due date from DB).
   - question (existing): "Aaj kaunsa maal aana hai?" style answers remain.
2. Vendor text intake (existing extractor, now typed text): POST /api/chats/{vendor}/text parses messy Hinglish ("nikli sir MH12 AB 4521", "sir nut kal subah nikalenge", "challan ka photo bheja hai") -> dispatch status, vehicle, ETA; NO read-back confirmation question. Save directly; if a field is ambiguous (no PO, two open POs) ask once ("451 wali ya 452?").
3. Vendor document intake: POST /api/chats/{vendor}/document {kind: "challan"|"invoice", fixture: "G-118"} -> loads the fixture JSON, stores it (new tables `invoices`, `challans`), returns the stored record with `"source":"fixture (no OCR)"`.
4. Store receipt: POST /api/chats/store/text "451 ki coil aa gayi, tol mein 2000 kg" -> received_qty by weight on PO 451, status received, short_qty computed (0 here).
5. Rate check (the hero): runs whenever an invoice is stored or a receipt lands for a PO with an invoice. Compare invoice basic rate vs PO rate (before GST, freight excluded). qty = received qty if received else invoice qty. excess = (inv_rate - po_rate) * qty. If excess > 0: alert message in owner chat, kind 'alert': "Gupta 451 | Bill G-118: Rs 68/kg. PO Rs 62/kg. 2,000 kg pe Rs 12,000 zyada, GST se pehle. Payment se pehle rate check karo." and the PO summary row shows "rate under review". If excess == 0: a normal line "Bill G-118: rate PO ke barabar (Rs 62/kg)." If invoice qty > received qty: a second line about short supply (tested but not used in the story). Deterministic, unit-tested, rate-flip test included (fixture 62 -> no alert; 68 -> alert).
6. Delay check (second beat, existing logic adapted): when a vendor ETA lands after the PO due date, the agent posts an alert in the owner chat: "Sharma 448: nut kal subah niklenge, pahunchenge Sunday. Due kal (Sat 28). Ek din late." (dates computed from DEMO_TODAY and the parsed ETA; "kal subah nikalenge" = dispatch Sat 28, arrival next day Sun 29, due Sat 28 -> 1 day late). Hindi number words in speech_text.
7. Owner summary: after each vendor reply, the agent posts/updates ONE summary message in the owner chat, WhatsApp-formatted (bold with *asterisks*, one line per PO): "*Gupta 451* coil nikli, MH12 AB 4521, aaj. *Sharma 448* nut kal subah niklenge (1 din late). *Patel 455* 800 peti ready, pickup aapka." Generated from DB state by code.
8. Reset and replay: POST /api/demo/reset reseeds everything and reloads fixtures from disk (so the rate flip takes effect without restart). GET /api/story/manifest returns the ordered step list the frontend replays (ids, chat, kind, fixture refs), so the story is auditable.

Keep: /api/health, /api/pos, /api/state, /api/demo/simulate-tomorrow, the voice endpoint (keyed Whisper path stays as an alternative input; the story never uses it), Sarvam TTS adapter with cached clips for agent replies (the agent's lines still get Hindi audio clips for the video narration; chunk C generates them).

## 5. Timeline (target 2:40, base = review_astra.md section 5, adapted)

Every row: spoken line (Verma ji first person unless marked; Hindi number words), left scene (Codex image id, camera move), phone action, SFX. Captions are the spoken line, yellow, word by word, bottom-left. Camera and captions pause whenever the judge needs to read a document.

| # | Time | Spoken (Devanagari for TTS; Roman shown here) | Scene (image id) | Phone (WhatsApp clone) | SFX |
|---|---|---|---|---|---|
| 1 | 0:00-0:06 | RAJU: "Verma ji, coil aaj milegi? Doosra kaam lagaun?" | s01_raju_trolley: Raju with an empty trolley at the office door, Verma ji at desk, POV-ish. Slow push in. | Screen wakes: WhatsApp chat list, 17 unread across vendor chats | wheel squeak, screen wake pop |
| 2 | 0:06-0:14 | "Main hi khareed dekhta hoon. Jawaab mere phone mein hai. Bas kis chat mein?" | s02_verma_phone_pov: Verma ji's hands, phone, office. Slight handheld drift. | Search "kal": results from Sharma ("sir nut kal subah nikalenge"), Gupta ("kal pakka sir"), Patel ("kal bhej dunga") with three different dates. | three pings, tick |
| 3 | 0:14-0:22 | "Yeh raha mera order. Do hazaar kilo coil aaj chahiye thi." Term card: "PO = Purchase Order: kya, kitna, kis daam pe, kab tak." | s03_empty_coil_rack: empty coil rack beside a running line. Slow pan. | Open Gupta chat, tap the sent PO 451 document; document view: rows, the coil row highlighted: CR coil, 2,000 kg, Rs 62/kg, due 27 Nov. | paper flick, soft whoosh |
| 4 | 0:22-0:30 | "Order mil gaya. Gaadi nikli ya nahi, woh ab bhi nahi pata." Term cards: "Dispatch = maal vendor se nikal gaya, factory nahi pahuncha." "Challan = maal ke saath ki parchi: kya, kitna bheja." "Bill = vendor ka bill: itne paise dene hain." | s04_truck_leaving_vendor: colourful lorry leaving Gupta's steel yard gate (dispatch). Then s05_bills_pile: Verma ji's desk, a pile of paper bills and challans. | Scroll the Gupta chat past an old challan photo and an unrelated bill photo; Raju still waiting (small inset or caption). Pings cut dead. | pings cut, paper rustle |
| 5 | 0:30-0:38 | "Ab main alag alag chat nahi kholta. Ek jagah bolta hoon." | s06_verma_desk_calm: Verma ji at desk, phone up, calm. Push in to the phone; the phone grows to fill more of the frame. | Open the "Maal Kab Aayega" chat (pinned, green tick avatar). Tap the text box: keyboard slides up, the Flow Bubble appears at the right edge. | tap, keyboard slide |
| 6 | 0:38-0:54 | "Gupta se pooch coil nikli kya. Sharma ke nut bhi dekh lena." (spoken slightly rough, with a "haan" filler; the inserted text is clean) | Stay on phone (phone fills about 70% of frame, world blurred behind). | HOLD the Bubble (it enlarges, waveform pulses), speak, LIFT; bubble shows "transcribing" for about a second; text streams into the text box: "Gupta se pooch coil nikli kya. Sharma ke nut bhi dekh lena." Pause 1.5 s so the judge reads. Tap Send. Message appears with a tick. Caption under: "Wispr Flow: bola, text khud likh gaya." | hold thump, soft waveform hum, lift click, type-stream ticks, send swoosh |
| 7 | 0:54-1:07 | "Meri ek baat se dono ko apna sawaal gaya." | s07_vendor_signs: quick cut Gupta's steel yard, then Sharma's nut shop (two images, 2 s each). | Split: two small vendor thread cards slide in over the phone (labelled "simulated vendor thread"): Agent -> Gupta Steel: "451 wali coil nikli? Gaadi number bhejna." Agent -> Sharma Fasteners: "448 ke nut kab nikalenge?" | two soft pops |
| 8 | 1:07-1:20 | "Gupta ki gaadi nikli hai. Sharma kal bhejega. Dono ne alag baat boli, jawaab ek jagah aaya." | s08_truck_leaves_gupta: lorry leaving the steel yard; s09_nuts_on_pallet: nuts still on a pallet at Sharma's. | Vendor replies (fixtures, messy): Gupta: "nikli sir MH12 AB 4521", then "challan ka photo bheja hai" + challan photo. Sharma: "sir nut kal subah nikalenge". Then the agent's summary in the owner chat (bold vendor names, one line each). | engine start, two pops, summary pop |
| 9 | 1:20-1:32 | AGENT (read aloud by the agent voice): "Sharma chaar sau artaalis: nut kal subah niklenge, pahunchenge ravivaar. Due kal. Ek din late." VERMA: "Sharma ko bolo aaj hi nikaalo." | s10_verma_frown: Verma ji reading, frowning, clock behind. | Alert bubble (red label ALERT) in the owner chat. Verma ji holds the Bubble, speaks, lifts, text lands: "Sharma ko bolo aaj hi nikaalo.", Send. Agent -> Sharma: "448 ke nut aaj hi nikaal do, kal line pe chahiye." | alert tick, hold, lift, send swoosh, pop |
| 10 | 1:32-1:44 | SHANKAR (store keeper): "Chaar sau ikyaavan ki coil aa gayi. Tol mein do hazaar kilo." | s11_gate_coil_arrives: lorry at the factory gate, coil on the weighbridge, Shankar with clipboard. | Gate chat: Shankar types "451 ki coil aa gayi, tol me 2000 kg" + weigh slip photo. Owner chat: PO 451 "received 2,000 kg by weight". | truck air brake, scale beep, tick |
| 11 | 1:44-1:56 | "Ab maal mil gaya. Yeh Gupta ka bill hai. Paise dene se pehle daam dekho." | s12_coil_inside_gate: coil inside, on the rack that was empty. | Gupta chat: invoice photo G-118 arrives (fixture). Document view opens: PO 451 row and Bill G-118 row side by side, both legible: PO Rs 62/kg vs Bill Rs 68/kg, 2,000 kg. | paper rustle, soft whoosh |
| 12 | 1:56-2:12 | "Order mein baasath. Bill mein adsath. Kilo pe chhah rupaye. Do hazaar kilo pe... baarah hazaar zyada." | Hold on the document; world dimmed. | Highlight 62, then 68, then the delta line "Rs 6/kg x 2,000 kg = Rs 12,000". Then the agent's alert in the owner chat: "Gupta 451 | Bill G-118: Rs 68/kg. PO Rs 62/kg. 2,000 kg pe Rs 12,000 zyada, GST se pehle. Payment se pehle rate check karo." | silence, one tick, one deep thud on 12,000 |
| 13 | 2:12-2:22 | "Gupta se revised bill mangao." | s13_verma_decides: Verma ji, glasses down, firm. | Hold Bubble, speak, lift, text, Send. Agent -> Gupta: "451 ka rate 62 tha, bill G-118 mein 68 hai. Revised bill bhej do." Owner chat PO row: "bill under review". | hold, lift, send swoosh, pop |
| 14 | 2:22-2:30 | (no narration; on-screen: "Built by voice. This demo was built with Wispr Flow.") | SLOT: real clip placeholder, full frame, 8 s, file frontend/public/video/built-by-voice.mp4 if present, else the labelled placeholder card. | none | music only |
| 15 | 2:30-2:40 | "Chai thandi ho gayi. Par galat bill paas nahi hua." Title: "Maal Kab Aayega. Ek chat. Har vendor. Har bill checked." | s14_verma_chai: Verma ji with chai, Raju wheeling the coil past, warm light. Title card over it. Replay control. | Owner chat final state: summary + alert. | cup clink, music out |

Total about 2:40. Captions: the spoken Roman line, yellow (#FFD400) with a black outline, word by word, bottom-left over the world; never over the phone. Term cards: white card, dark text, bottom-left, 3 to 4 s, one at a time.

## 5b. Amendments after the critic pass (27 Nov 23:45; these override section 5 where they differ)

- Row 2 spoken line: "Factory meri hai. Khareed bhi main dekhta hoon. Ab kiski chat kholun?" Hold the three dated "kal" search hits on screen together.
- Row 4: NO term cards here (too many). Scene stays on Raju waiting with the empty trolley (s04 = Raju still at the door, Verma ji scrolling; do not show a truck leaving yet). Line unchanged: "Order mil gaya. Gaadi nikli ya nahi, woh ab bhi nahi pata."
- Term cards move to their first real action: "Dispatch = gaadi maal lekar nikal gayi, factory abhi nahi pahunchi" on row 8's truck; "Challan = maal ke saath ki parchi: kya, kitna bheja" on row 8's challan photo; "Bill = is maal ke itne paise dene hain" on row 11's invoice. "PO" card stays on row 3.
- Row 8: Gupta's fixture replies: "nikli sir MH12 AB 4521" then the challan photo alone (no "challan ka photo bheja hai" text). Sharma's fixture reply: "sir kal subah niklega, ravivaar ko pahunchega". Spoken line cut to: "Dono ke jawaab ek jagah." Owner summary wording: "*Gupta 451* gaadi nikli, MH12 AB 4521. Pahunchne ka time nahi bataya. *Sharma 448* nut kal subah niklenge, ravivaar ko pahunchenge." (Patel is not in this reply; a Patel line appears only if Patel replied.)
- Row 9: delay alert wording: "*Sharma 448*: nut ravivaar ko aayenge. Chahiye: Sat 28 Nov. Ek din late." Agent read-aloud (ritu): "Sharma chaar sau artaalis: nut ravivaar ko aayenge. Ek din late." Arrival comes from the vendor's own text ("ravivaar ko pahunchega"); the dispatch+1 rule is only a fallback when the vendor gives no arrival. Keep the PO number on screen during the alert.
- Row 10: owner-chat line: "Gupta 451: coil aa gayi. Tol ka parcha: 2,000 kg." (not "received by weight").
- Row 12: alert wording: "Gupta ke bill G-118 mein Rs 68/kg hai. PO 451 mein Rs 62/kg tha. 2,000 kg pe Rs 12,000 zyada, GST se pehle." (no "rate check karo"; Verma ji gives the next instruction himself).
- Row 13: PO status line after the request: "Gupta se naya bill maanga hai." Drop the status-row cutaway; keep the inspect pause before Send.
- Flow Bubble, every dictation (rows 6, 9, 13): focus composer (refocus after an incoming message), hold the edge Bubble, speak, lift, the Bubble shows a quiet pulsing state while transcribing (no branded spinner), then the polished text appears in the text box IN ONE GO (a 150 ms fade, no typewriter, no per-word ticks), a visible 1.5 s inspect pause, then Send is pressed. A tiny grey label "Flow Bubble (simulated)" sits under the phone during the first dictation only. Flow inserts text; the agent routes it only after Send.
- TTS spellings: 62 = बासठ, 68 = अड़सठ, 451 = चार सौ इक्यावन, 448 = चार सौ अड़तालीस, 12,000 = बारह हज़ार.
- No backup vendor and no short-supply beat in v4 (cut per the judge review; the rate catch and the delay warning are the two beats).

## 6. Phone and WhatsApp clone spec (chunk B)

- Device: a realistic modern Android phone frame (rounded 20:9 screen, punch-hole camera top centre, thin bezels, dark matte body, side buttons), about 400 x 860 CSS px at 1440x900 stage scale (scale the whole stage uniformly like the current Story.jsx does). Status bar: time 10:42, signal, Wi-Fi, battery; navigation gesture bar at the bottom.
- WhatsApp Android light theme, pixel-close: header #008069 with name, "online"/"typing…", video, call, menu icons; chat list with avatars, name, preview, time, unread badge #25D366; chat wallpaper #EFEAE2 with the doodle; outgoing bubble #D9FDD3 with tails, incoming #FFFFFF, ticks #53BDEB when read; timestamps 11px grey; image bubbles with rounded corners; document bubbles (PDF icon, name, size); the composer: emoji, text box "Message", attachment clip, camera, and the mic icon on the right (chrome only; it turns into a send button when text is present, exactly like WhatsApp). Date chips ("TODAY"). Reactions off.
- Fonts: Roboto (bundle locally, no CDN at runtime in docker; Roboto Regular/Medium woff2 under frontend/public/fonts/).
- Flow Bubble (Android): a small pill at the right screen edge, vertically near the keyboard's top, appears only when the text box is focused and the keyboard is up. Idle: translucent dark pill with the Flow mark (a simple white wave glyph, not a copied logo). Hold: it grows, shows a live waveform; lift: shows a small spinner "transcribing"; then the text streams into the text box; the Bubble returns to idle. Never a Mac UI, never a system overlay that looks like a Wispr screenshot. A short note in the README: "Flow is the user's own keyboard-level dictation; the app receives plain text."
- Keyboard: a Gboard-like Android keyboard (drawn in CSS), slides up on focus.
- Motion: framer-motion springs; messages slide in from the bottom with a 2 to 4 px overshoot; screen changes slide horizontally like Android; document views scale up from the bubble; no cuts without a transition. 60 fps at 1440x900 and 1920x1080.
- Left world: the Codex scene images (chunk C) with Ken Burns (slow scale 1.00 -> 1.06 or pan), cross-dissolve 400 ms between scenes, a subtle vignette, the phone casting a soft shadow on the world. Term cards and captions on the left.
- Captions: the spoken line, word by word synced to the audio clip's duration (uniform word timing is fine), yellow, bold, 34 px at stage scale, black outline, bottom-left.
- SFX: small audio files from chunk C under frontend/public/sfx/, played via an AudioContext unlocked by the Start click; a music pad loops quietly (-24 dB) under everything, ducks during speech.
- Controls: one "Start" button (unlocks audio), space pause/resume, right/left step, R restart; a thin progress bar; the whole story replays after reset. /play free mode stays reachable (single phone, text composer, Flow Bubble simulation on focus, no mic).
- The story runner calls the REAL API in order (section 4), animating what comes back; it never fakes a reply. Fixture vendor messages are fed through POST /api/chats/{vendor}/text and /document so the backend state is real.

## 7. Narration and media (chunk C)

- Voices (Sarvam bulbul:v3, Devanagari input through backend/app/speech.py to_speech so numbers become Hindi words): Verma ji = kabir (older male), Raju = rohan, Shankar = aditya, Gupta/Sharma vendors have no spoken lines in v4, agent read-aloud (row 9) = ritu. Verify each line with Whisper (Groq) and store the transcript next to the clip; fail if any digit remains in the speech text.
- One clip per timeline row, mp3, under frontend/public/audio/story/<row>_<id>.mp3, plus a manifest JSON with durations (ffprobe) that the frontend uses to time captions.
- SFX, self-generated (numpy/scipy or sox-free python synthesis, mp3/ogg, under 50 KB each): whoosh, click, tick, pop, send-swoosh, keyboard-slide, hold-thump, lift-click, type-tick, alert-tick, deep-thud, wheel-squeak, truck-air-brake, scale-beep, cup-clink, engine-start, three-pings. Music pad: a 60 s loopable warm synth pad in a major key, generated procedurally (no samples, no downloads), -24 dB.
- Images: 14 scene ids in section 5 (s01 to s14) plus document images: invoice-g118.webp (a GST invoice photo look, with the fields of the fixture printed clearly: Gupta Steel, Bill G-118, PO 451, CR coil, 2000 kg, Rs 68/kg; this is the one image that MAY contain text), challan-gupta.webp (handwritten-style challan GS/1142, 2000 kg, MH12 AB 4521), weigh-slip.webp (2000 kg). Avatars: owner, agent (green), sharma, gupta, patel, store, raju. WebP under 300 KB each, scene images 1536x1024 or wider.

## 8. Chunk split and interfaces

- A (backend, branch v4-backend, worktree ~/code/mka-v4-backend): sections 3 and 4. Deliver tests (pytest), scripts/smoke.sh updated for the new flow, README sections updated for the API. Must keep CI's no-key compose smoke working.
- B (frontend, branch v4-frontend, worktree ~/code/mka-v4-frontend): sections 5 and 6. Build against the API contract in section 4 (write a small mock in dev if A is not merged yet; the final integration run uses the real backend). Use placeholder solid-colour scene images and silent SFX stubs if chunk C's files are not there yet; load by the file names in section 7 so they drop in.
- C (media, branch v4-media, worktree ~/code/mka-v4-media): section 7. Writes only under frontend/public/{img/scenes,img/docs,audio/story,sfx,music} and a scripts/media/ folder. Needs SARVAM_API_KEY and GROQ_API_KEY from the repo's .env (never print).
- Integration (after merges): story runs end to end against the real backend; autoplay QA at 1440x900 and 1920x1080; rate-flip proof; preview mp4 with sound; highlight 60 s.
