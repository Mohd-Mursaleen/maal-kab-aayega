# Maal Kab Aayega: guided story recording script

Open http://localhost:3000/ at 1920 x 1080. Start with a fresh page. Click Start demo once. Auto is on by default: do not click Next during the recording. This click also unlocks the browser's audio. Prachi speaks only in the gaps; the character voice notes carry the details. A viewer can follow the English captions and Hinglish subtitles with sound off.

Target: the complete story, including the closing hold, within 2 minutes 45 seconds. Chapter boundaries follow the audio, not a presenter's clicks. Use the independently recorded browser audit for the final measured duration; do not promise a fixed duration before that check.

## Opening: the daily chaos
Screen: one WhatsApp phone. Supplier chats and groups collect unread messages. The purchase group fills with material photos, a challan, invoice, truck photo and voice notes. The manager asks, “Sharma ka maal kab aayega?” The product title appears.
Prachi: “A factory buyer gets every delivery update on WhatsApp. Photos, bills, voice notes. But the purchase-order sheet stays behind.”

## Step 1: supplier voice note
Screen: Sharma Fasteners' phone. A recording indicator becomes a playing voice bubble. The transcript appears.
Supplier clip: “Sir, PO 448 ka maal kal subah niklega, 6x6 ke 5000 nut, washer parso bhejunga.”
Prachi, before the clip: “Sharma ji sends the update the way he already works. He just speaks.”

## Step 2: read back, not silently save
Screen: the bot listens, reads the update back by Hindi voice, then shows the extracted PO, quantity and dates. The late washer is marked.
Prachi, after the reply: “It separates the nut and washer deliveries, and asks him to confirm before saving.”

## Step 3: confirm and save
Screen: Sharma says haan. The real PO board slides beside the phone. The nut is dispatched; the washer is delayed. Callouts identify the changed rows and manager notification.
Prachi: “One haan updates the purchase order. No typing. The late material is flagged.”

## Step 4: missing details
Screen: the bot's request for vehicle and bill details is followed by Sharma's voice answer. MH12 AB 4521 appears on the PO board. The truck photograph appears in the chat.
Prachi: “It also asks for the missing vehicle number and bill. Those details stay with the order.”

## Step 5: the store keeper asks
Screen: the godown phone replaces Sharma's phone. The store keeper asks what material is coming. A Hindi voice answer and a dated arrivals card appear.
Store keeper clip: “Aaj kaunsa maal aana hai?”
Prachi: “The store keeper can ask by voice too. Today's and upcoming arrivals are shown with dates.”

## Step 6: a delay reaches the manager
Screen: Gupta Steel reports that the coil cannot arrive before Monday. The bot reads it back and gets confirmation. The purchase manager's phone appears with the real line 2 risk alert and Hindi voice.
Prachi, after the alert: “A supplier delay now reaches the purchase manager before it becomes a surprise at the line.”
Do not say the line has already stopped. This is a risk alert, not a shutdown prediction.

## Step 7: daily hisaab and a short delivery
Screen: the pinned summary expands with due, late and bill-pending information. The store keeper reports 4,800 nut received. The PO board flags 200 short.
Prachi: “The day's hisaab stays together. And when 4,800 arrive against 5,000, it catches the 200 short.”
The bundled demo shows a live pinned summary. Do not claim an external morning scheduler exists.

## Closing: the whole picture
Screen: the complete five-PO board, impact line, technology line and replay/free-play links.
Prachi: “Zero typing. Supplier voice notes become confirmed purchase-order updates. This is a WhatsApp-style demo, powered by Whisper on Groq, structured extraction and Sarvam Hindi speech.”
Hold the final board for five seconds. End the recording. Keep the final video below three minutes.

## Recording readiness: v3 acceptance (Hindi spoken numbers), 27 November 2026, 23:00 IST

What changed since v2: every voice now says numbers the way people say them on a factory floor. The supplier says “PO chaar sau adtaalis ka maal… chhe baai chhe ke paanch hazaar nut”, the bot reads back “paanch hazaar nut… do hazaar washer… atthaais taareekh”, the vehicle is read as “em ech baarah, e bi, paintaalees ikkees”, and the store keeper answer opens with “Chaar item” (it lists four lines, so it says four). On-screen bubbles and subtitles keep digits (“PO 448”, “5000 nut”) so they stay readable. All 16 human sample notes and 37 bot clips were regenerated through this normaliser with the same Bulbul v3 speakers. Prachi's lines above do not change.

Measured: one-click autoplay in phone Chromium, 141.82 seconds at 1440 x 900 and 147.66 seconds at 1920 x 1080 including the final hold; nine chapters, seven real voice POSTs, fifteen of fifteen audio endings, at most two panels, zero errors or toasts at both sizes. Backend: 954 tests; nine real Whisper uploads of the regenerated notes pass strict intent and exact reply parity.

Preview WITH sound: story_preview_v3.mp4 in the round2 evidence directory (H264 + AAC, 1440 x 900, 142.47 seconds), built from the actual screencast frames with each clip mixed in at the moment the page played it. Voice sample: round2/voice_check/voice_sample_v3.mp3 (59.69 seconds: supplier note, bot read-back, store question and answer, Gupta delay and read-back, receipt and short). Roman vs Devanagari A/B clips are in round2/voice_check/ab/ with a README; Devanagari was chosen. Naturalness is still for Mursaleen's ears, not claimed here.

## Recording readiness: final v2 acceptance, 27 November 2026

The final story passed real one-click autoplay in phone Chromium at both recording sizes: 144.69 seconds at 1440 x 900 and 147.70 seconds at 1920 x 1080, including the final hold. Each run completed nine chapters, seven real voice POSTs and fifteen audio endings, with zero JavaScript errors, API errors or toasts. A continuous animation-frame check observed at most two panels, including the repaired store-keeper transition. Entry, settled and active-audio screenshots were inspected at both sizes; callouts stay clear of board rows and closing controls fit.

The final silent preview is story_preview_final.mp4 in the round2 evidence directory: H264, 1440 x 900, 143.84 seconds, encoded from 693 actual timestamped screencast frames. The encoded opening, middle and closing were inspected and the complete video decoded without errors. Video duration differs slightly from the wall-clock audit because the encoder follows actual screencast frame timestamps rather than the audit's polling and screenshot overhead. The old story_preview.mp4 remains preserved as a pre-final preview. Use the final preview, not earlier failed or pre-final captures.

Backend acceptance: 476 tests, production build, story runner/panel regressions, isolated no-key API story and native no-key smoke all pass. An independent real Whisper run passed nine uploaded fixtures with strict intent and exact reply parity. No speech or image regeneration was performed during final acceptance. The app uses bundled Bulbul v3 voices without keys.

Voice assignments are provisional until Mursaleen hears them. Recognition and playback checks do not establish subjective naturalness. Uploaded sample recordings do not prove physical microphone permission/capture. Prachi's narration with the complete story has not been timed.

## Presenter overrides and backup
Pause or resume with Space. Right/left arrows move forward/back. A toggles auto; R restarts. Back restores a previous view without sending a voice turn again. Leave Auto on for the main take.

Speak it yourself opens the live microphone alternative on input chapters. It needs GROQ_API_KEY and browser microphone permission. Without the key the screen says “key not set, using sample”; bundled voice notes still run the whole story. Do not demonstrate a fresh mic permission prompt during the main recording.

Try it yourself opens /play: one phone with a chat switcher. This is for questions after the story, not part of the timed video. No real WhatsApp account or messages are used. The repo remains private until Mursaleen explicitly changes it for submission.
