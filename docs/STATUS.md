# Boli: status

Single status file for the solo build. The plan lives in [IMPLEMENTATION_PLAN.md](./IMPLEMENTATION_PLAN.md); task IDs below match it. Update this file in the same commit as the work it describes.

**Last updated:** 2026-11-30
**Current milestone:** M6 done, then the Boli change (below): renamed, Wispr Flow *app* instead of in-app speech recognition, new UI. Next: M7 (demo hardening: real-phone test over ngrok with Wispr's phone keyboard, failure paths).

**Branches:** `main` is Boli. `sarvam-stt` is a frozen copy of the earlier SunKe version (Sarvam speech-to-text and the in-browser microphone). Older notes in this file about STT, the microphone, the Wispr API and the language matrix describe that branch.

## Blockers and waiting on

| Item | Needed for | Status |
| --- | --- | --- |
| Wispr API key | nothing | **No longer needed.** Boli uses the Wispr Flow app, which types into the answer box; there is no Wispr API in `main`. |
| Real phone photo of a printed form (any of the five fixture forms, printed or on screen) | Proving M3.4 on real input | **Waiting on Siddhant** (synthetic photo tests pass meanwhile) |

## Progress

Legend: `[ ]` not started, `[~]` in progress, `[x]` done and tested.

### M0. Foundations and reality check
- [x] M0.1 Monorepo scaffold (api, web, Makefile, env example)
- [x] M0.2 CI on push (`.github/workflows/ci.yml`; first real run happens when pushed)
- [x] M0.3 Local pre-commit hook (`.githooks/`, enabled via `core.hooksPath`)
- [x] M0.4 Settings loader
- [x] M0.5 `languages.yaml` registry
- [x] M0.6 Live smoke script (`apps/api/scripts/smoke.py`): all 7 checks pass, results below
- [x] M0.7 Five official fixture forms sourced (`fixtures/forms/README.md`); demo forms chosen by Claude per Siddhant's instruction

### M1. Speech layer
- [x] M1.1 `SpeechToText` interface
- [x] M1.2 `SarvamSTT` (Saaras v4, language forced, hints sent as keyterms)
- [~] M1.3 `WisprSTT` written from the REST v2 spec; request payload unit-tested; **never run against Wispr** (contract test `-m wispr` skips until key)
- [x] M1.4 `TextToSpeech` + `SarvamTTS` (bulbul:v3 default)
- [x] M1.5 Browser capture (verified in M6.8): WAV encoder, resampler and end-of-speech detector done and unit-tested (23 tests); WAV cross-checked against the Python validator. `AnswerRecorder` (getUserMedia + AudioWorklet) is written and type-checked but **not yet run in a browser**; first run is the M6.8 E2E and the M7.2 phone test
- [x] M1.6 Language test harness and matrix (Sarvam done; Wispr column waits for key)
- [x] M1.7 Latency is recorded on every STT/TTS result (`latency_ms`); numbers below

### M2. Validators, normalizers, text services
- [x] M2.1 Validators (Aadhaar with Verhoeff, PAN, IFSC, mobile, PIN, email, date, number, account number) behind one `validate(field_type, ...)` entry point
- [x] M2.2 Spoken-value normalizers: digit words in all 11 languages plus English, native-script digits, "double/triple", dates (digits + native month names, verified against real STT output), spoken email, grouping digits in fours for read-back. Not done on purpose: number words inside dates ("fifteenth March"); STT already returns digits, and when a date cannot be read the parser reports which of day/month/year is missing so the agent asks for them one at a time
- [x] M2.3 Cross-field consistency: name match (titles, order, initials), age vs date of birth, PIN zone vs state (advisory, silent on unknown states)
- [x] M2.4 Transliterator and Translator (Sarvam), plus a checked transliteration that flags doubtful results; see findings below
- [x] M2.5 Redaction and logging formatter (exact values + number/PAN/email patterns; covers messages, arguments and tracebacks). The LLM-request guard `ensure_clean` exists; wiring it into the Claude adapter is part of M5

### M3. Form reader and library
- [x] M3.1 `FormSchema` and `FormField` models (boxes in PDF points, options with their own boxes, comb count, skip reasons)
- [x] M3.2 AcroForm parser, tested on a real fillable PDF I built from the Ujjwala form (`scripts/make_fillable_fixture.py`); radio groups, checkboxes, signature and office-use skipping, limits, option labels from the printed text beside each box
- [x] M3.3 Vision extractor (Claude Sonnet 5.5, `messages.parse` structured output). See findings: the model picks numbered regions, it does not draw boxes
- [~] M3.4 Photo preprocessing: finds the sheet against its background, undoes perspective, removes small tilt, leaves uncertain photos alone. Tested on a real form photographed *synthetically* (known warp, dark desk, uneven light). **Not yet tested on a real phone photo**: needed from Siddhant
- [x] M3.5 Schema cache (SQLite `FormStore`; keyed by a hash of the PDF bytes, so the same file is instant; a new photo of the same form is not matched, by design for now)
- [x] M3.6 Seeded form library: five checked-in `fixtures/forms/schemas/*.schema.json` (real Claude output), loaded without any model call. Routing phrases from the plan are replaced by a one-line English purpose per form, which the router reads
- [x] M3.7 Routing (Claude Haiku 5.5): picks a form, asks one question when vague, says so when nothing fits; replies in the user's language. 9 live tests pass
- [x] M3.8 Extraction evaluation: 27 hand-labeled fields on two forms; scoring code and thresholds; see results below

### M4. PDF writer
- [x] M4.1 Font bundle: Noto Sans for Latin and the nine Indic scripts (1.9 MB, SIL OFL licence file included) in `apps/api/src/boli/pdf/fonts/`
- [x] M4.2 Complex-script spike: **PyMuPDF `insert_htmlbox` with `@font-face` shapes all ten scripts correctly** (conjuncts like क्ष, श्री, Tamil and Malayalam clusters). No image fallback needed
- [x] M4.3 Fillable forms: widgets are removed and the answers are overlaid as printed text (a printed page needs shaped Indic text, which widget appearances cannot do reliably)
- [x] M4.4 Overlay writer: auto-shrink to fit, centred single lines, one character per box for comb fields (grapheme-aware, so a conjunct takes one box), tick marks for radio options and checkboxes, overflow warnings, skip-flagged fields never written
- [x] M4.5 Output assembly (`pdf/prepare.py`): dates formatted for the boxes (DDMMYYYY for 8 boxes), codes in ASCII digits, names/addresses transliterated with the doubt flag, free text translated, capitals for Latin text in boxed fields
- [x] M4.6 Visual verification by pixels: rendered before/after, every changed pixel must lie inside the filled boxes; shaping checked by ink width; each script must produce ink. (The optional live Claude grading of renders was not built)

### M5. Conversation engine
- [x] M5.1 Session store and wipe (in memory only, 30 min TTL, wipe also makes the redactor forget the values; sensitive answers are registered with the redactor as they are heard)
- [x] M5.2 State machine (`session/flow.py`, pure, 19 tests): collect, confirm, skip, back, read back, correct one field, finish
- [x] M5.3 Language steps as **Pydantic AI agents** (`session/agents.py`): an interpreter (typed intents, output validators that retry the model on an impossible option or field number), a briefer and a phraser (cached in SQLite), and a question answerer. Native Output mode, `thinking=False`
- [x] M5.4 Deterministic path (`session/capture.py`, 13 tests): Aadhaar, mobile, PIN, account, number, date, PAN, IFSC, email are parsed and validated by code; an utterance with no digits is not an attempt and is handled as a command
- [x] M5.5 Documents-needed list: the briefer names documents per field; the engine speaks the union for answered fields at the end
- [x] M5.6 Read-back and voice corrections: verified live in Hindi ("पिता का नाम बदलना है" re-asks that field, then reads everything back again)
- [x] M5.7 Two-language model: user language for speech, form language for the PDF. Verified live: a Tamil speaker fills the English Ujjwala form, names come out as RAM / KUMAR one capital per box, Aadhaar, mobile and DOB land in their boxes, and nothing sensitive reached Claude
- [x] M5.8 Skipped-field narration (photo, signature, office use announced when the form starts; not asserted in a test yet)

### M6. Web app
- [x] M6.1 Language picker: all 11 languages in their own script as big tap targets, loaded from `/languages`
- [x] M6.2 Need screen: speak the need (auto-listens after the greeting), photograph the form, upload a file, or pick from the library
- [x] M6.3 Conversation screen: big mic with a level ring, current field name, progress bar, captions, hear-again, what-was-heard, type-instead, auto-listen after each spoken reply (stops after two silent tries)
- [x] M6.4 Read-back: every field with its answer listed, change or confirm by voice
- [x] M6.5 Result: open/print and download the filled PDF, fields to double-check, the spoken confirmation that all details were deleted
- [~] M6.6 PWA manifest and icons done and tested; large targets, aria labels, live regions in place. Not yet done: an audit with a screen reader and a service worker for offline (not needed for the demo). UI chrome text is English (icons mostly); every spoken and captioned line is in the person's language
- [x] M6.7 Typed API client with types generated from the backend's OpenAPI document (`make api-types`); a backend test fails if the committed document is out of date
- [x] M6.8 Playwright E2E on a Pixel 7 profile against the real backend and services (`make test-e2e`): language screen, installable manifest, a typed Hindi conversation through read-back to a real PDF, and the real microphone path

### M7. Demo hardening
- [ ] M7.1 Two-form two-language run, latency fixes
- [ ] M7.2 ngrok run-book and real-phone test
- [ ] M7.3 Failure paths
- [ ] M7.4 Honest-limits pitch content

### M8. Wispr (replaced by the Wispr Flow app approach, see the Boli change below; items kept for history)
- [ ] M8.1 Key in place, contract tests green
- [ ] M8.2 Language matrix for Wispr, launch list fixed
- [ ] M8.3 Wispr vs Sarvam comparison
- [ ] M8.4 Field-context benefit test
- [ ] M8.5 Optional WebSocket streaming
- [ ] M8.6 "Built with Wispr Flow" clips

### M9. Stretch
- [ ] M9.1 Check mode

## The Boli change (2026-11-30)

- [x] Renamed everything from SunKe to Boli (package, UI, docs, CI); `sarvam-stt` branch keeps the old state.
- [x] Removed Sarvam STT, the Wispr API adapter, the microphone recorder and `/hear` from `main`. Spoken replies (Sarvam TTS) stay on; `?sound=0` now also stops the server producing speech (`speak=false`), so tests and UI work cost no TTS credits.
- [x] Answer box built for dictation: always visible, focused after every reply, Enter sends, Shift+Enter newline, Send button, "ready for dictation" state.
- [x] New API for a big form: `GET /sessions/{id}/pages/{n}.png?width=` (clean page), `GET /sessions/{id}/layout` (boxes normalised 0-1 with status), `POST /sessions/{id}/change` (change one answer from the review). The finished form comes back as JPEG pages too.
- [x] New UI ("paper form and blue ink"): home with just the languages in their own scripts; the second screen is the question, the answer box and a way to photograph or upload your own form (no list of known forms), two-pane workspace (form ~62% on a laptop; form on top and answer box pinned below on a phone, full-screen viewer), review with per-row Change, result with the finished form shown large.
- [x] Placement fix found while making a sample filled form: a wrapped label ("... with him / her") and text-layer underscores no longer push the writing box out of its cell.
- Tests: 393 offline backend tests, 39 web unit tests; browser tests rewritten (typing, Enter/Shift+Enter, focus after reply, viewer share of screen, current field in view, no sideways scroll at 360 px). Hindi browser flows need Sarvam translation and were not re-run in this change.
- [x] Form not in the library: Boli searches the web (Claude web search, aggregator sites blocked), a second step picks only direct PDF links that really appeared in the results (it cannot invent an address), a guarded downloader fetches the PDF (https only, public addresses only, size and redirect limits, must be a real PDF of at most 8 pages), the form is read, and it is used only if it has real fields to fill (a list of forms or a notice is skipped, the next candidate is tried). The spoken line names the site actually used. Falls back to "photograph or upload it" when nothing works. Found forms are cached by content but not added to the curated library. Tested with a real local web server and hostile addresses (offline), and live against the real web (Atal Pension Yojana form found, read and started; a made-up form falls back politely).
- [x] Wording follows typed input: confirmations say "You wrote 1234 5678 9012. Is that correct?" instead of "I heard"; prompts say write/type instead of say. Fixed lines regenerate (phrases cache version 4).
- [x] Numbers in boxed rows (account number, mobile, Aadhaar) are drawn one digit per cell on the form viewer.
- [x] The `/api` proxy in Next now waits up to 4 minutes (a lookup takes up to a minute; the default is 30 seconds).
- [x] Hackathon submission rules: public repository; `docker-compose.yml` starts the whole app with `docker compose up --build` on port 3000 (web) with the API behind it; it starts and shows the main screen with no keys and no `.env` (a notice says which key is not set, and anything needing a key answers "key not set"); `.env.example` holds placeholders and copying it unchanged still counts as "no keys"; the code is written during the hackathon. Verified by building the images and running the stack from a fresh clone with no keys.
- To verify by hand: Wispr desktop shortcut into the answer box; Wispr phone keyboard over `make demo`.

## Decisions log

| Date | Decision | Why |
| --- | --- | --- |
| 2026-11-29 | Solo build, single `STATUS.md`, no `om.md` | Siddhant is doing it alone |
| 2026-11-29 | Next.js PWA + FastAPI, Python-only validators | Siddhant's choices |
| 2026-11-29 | Haiku 5.5 for voice loop, Sonnet 5.5 for vision | Latency in the loop, quality for extraction |
| 2026-11-29 | Sarvam STT now behind adapter, Wispr adapter built in parallel | No Wispr key yet; must not block |
| 2026-11-29 | Sarvam Bulbul only for TTS; Parler dropped | Siddhant's choice; Urdu therefore has no spoken output (Q2) |
| 2026-11-29 | No mocks, fakes or record/replay; live tier tests real services | Siddhant asked for minimal mocks; policy delegated to Claude |
| 2026-11-29 | Commit straight to `main` | Siddhant's choice |
| 2026-11-29 | Q1 privacy: acceptable for now | Siddhant. Pitch wording still to be decided (M7.4). |
| 2026-11-29 | Q2: Urdu excluded from launch | Sarvam TTS has no Urdu; Parler dropped |
| 2026-11-29 | Q3: guaranteed languages are Hindi, Tamil, Bengali | Siddhant: "sure" |
| 2026-11-29 | Q4: no real recordings; audio is generated | Siddhant. Real-accent coverage is therefore weaker; noted as a limitation of the matrix. |
| 2026-11-29 | Q5: demo form A = PMJDY account opening (Hindi scan); demo form B = Ujjwala KYC v5 (English, comb boxes) filled by a Tamil speaker | Claude's choice. A is a pure-vision Hindi scan matching the "mujhe loan chahiye" script. B shows the two-language model: Tamil speech to English form, names transliterated Tamil to English. |
| 2026-11-29 | Q6: Sarvam Vision fallback undecided | Claude will report to Siddhant if Claude extraction scores poorly; Siddhant decides then |
| 2026-11-29 | Q7: live tests stay local; no repo secrets in CI | Siddhant |
| 2026-11-29 | Q8: changing ngrok URL is fine | Siddhant |
| 2026-11-29 | Sarvam Odia code is `od-IN` (API reference), not `or-IN` (one guide page) | Read the API reference request enums |
| 2026-11-29 | No commits made yet | Awaiting Siddhant's go-ahead to commit M0 |

## Live results

Filled in as milestones complete. Empty until M0.6.

| Date | What | Result |
| --- | --- | --- |
| 2026-11-29 | Smoke (M0.6): `bulbul:v3` TTS 1.6 s and `bulbul:v4-flash` 2.2 s for a 65-char Hindi line; `saaras:v4` STT 1.4 s on that clip (0.15-0.25 s on short clips, see matrix); translate en to ta 0.6 s; transliterate 0.7 s; `claude-haiku-5-5` text 1.7 s; `claude-sonnet-5-5` vision 1.8 s. All model strings accepted as written. | all pass |
| 2026-11-29 | TTS latency vs length, Hindi, REST (M1.7), median of 3: v3 short (17 chars) 304 ms, v3 medium (95 chars) 1228 ms; v4-flash short 525 ms, medium 1379 ms | **Latency grows with length**: keep spoken lines short or split by sentence. v3 kept as default. |
| 2026-11-29 | STT language matrix, Sarvam saaras:v4, TTS-generated clean audio (M1.6), table below | All 11 languages transcribe; see caveats |
| | STT language matrix, Wispr (M8.2) | |
| | Extraction scores per fixture form (M3.8) | |
| | Median turn latency (M7.1) | |

### Findings that change how we build (2026-11-29, M5)

1. **A bare "no" needs the question it answers.** After "required boxes are empty, fill them now?", "नहीं, ऐसे ही ठीक है" was read as agreement. The interpreter now receives the assistant's last line (dropped if it holds a number).
2. **Do not hard-block on empty required boxes.** People genuinely lack some documents, and the extractor marks most fields required. The engine warns once, then lets them finish.
3. **Pydantic AI (v2.77) works with `claude-haiku-5-5` using Native Output**; it brings its own `httpx2` client (the Anthropic SDK 2.x moved to it). `thinking=False` cut interpreter calls from about 1.6 s to about 1.1 s.
4. **Phrase sets take 7-8 s to generate per language the first time** (then cached). A first-ever session in a new language would stall; pre-warm on language selection. Briefs for a 30-field form are generated in parallel (8 at a time).
5. **Privacy verified on the wire.** The live test records every request body sent to Anthropic during a whole conversation and asserts that no run of 9 or more digits, and none of the Aadhaar, mobile or date of birth, appears, while the (non-sensitive) names do (so the check is not vacuous).

### Findings that change how we build (2026-11-29, M3)

1. **Claude's own box coordinates are not good enough.** First attempt (model returns 0-1000 boxes): on the Hindi scan boxes drifted by tens of pixels and some ran off the page. Fix: OpenCV finds the page's real cells, underlines and rows of character boxes, numbers them on a second copy of the image, and the model picks region numbers. Same page after the change: boxes sit on the printed cells. A row of single-character boxes becomes one region with its box count, so comb fields come out with the right count for free.
2. **Devanagari's top bar looks like an underline.** The long rule above Hindi words was detected as hundreds of blanks. Underlines are now kept only if there is clear space above AND below the rule.
3. **Forced tool use is rejected by `claude-sonnet-5-5`** (`tool_choice: type "tool" and "any" are not supported`). The adapter uses the SDK's structured output (`messages.parse`) instead.
4. **The privacy guard fired on a blank form** (printed helpline numbers look like personal numbers). Reading a blank form now opts out of the guard explicitly; everything a user says still goes through it.
5. **PyMuPDF widgets hold weak references to their page**; keeping only the widget crashed with `ReferenceError`. Fixed by holding the pages.

### Extraction quality (2026-11-29, M3.8)

Ground truth: a point inside each field's answer area, read off a gridded render (independent of the model's output), plus accepted types.

| Form | Fields labeled | Answer point inside an extracted box | Right semantic type | Label match |
| --- | --- | --- | --- | --- |
| pmjdy_account_opening_hi (Hindi scan) | 18 | 100% | 100% | 0.94 |
| ujjwala_kyc_v5_en (flat, comb boxes) | 9 | 100% | 100% | 1.00 |

Also: a sanity test that no answer area covers more than 20% of the page (point-in-box recall cannot see a box that swallowed the page). A live test re-extracts the Hindi scan from scratch and holds it to a slightly lower bar (model output varies); it passes. Extraction time per form on first sight: 8 s (Tamil, 1 page) to 50 s (Ujjwala, 109 fields): the cache matters.

Honest limits: only two forms are hand-labeled (27 fields); the Tamil, Form 6 and English Jan Dhan extractions were checked by eye only. Tamil blanks inside sentences are found but sit approximately (they come from underline detection, 22 px tall). Fillable PDFs get their type from keyword rules on the label, not from the model, and `purpose` is just the title; an LLM annotation pass could improve both.

### Findings that change how we build (2026-11-29, M2)

1. **Python's `\w` breaks Indic words.** Vowel signs (matras) are not "word characters", so `re.split(r"\W+", "कुमार")` cuts the word apart. A test caught it in the new digit parser; it had also silently made my first STT scores too lenient. Fixed with one shared tokenizer (`boli/text.py`); the language matrix was re-run (table below is the corrected one).
2. **Sarvam transliteration is unreliable on names.** Indic to English is good ("राम कुमार", "ராம் குமார்", "রাম কুমার" all give "Ram Kumar"). But English to Tamil turned "Siddhant Ojha" into "கோட்பாடு ஓஜா" (it translated the word *siddhant*, "theory"), and "Murugan Selvaraj" came back with an invented initial "எஸ்." Sarvam also refuses Indic to Indic ("We do not support Indic-Indic transliteration"), so we route through English. Mitigation built: `transliterate_checked` verifies word count, script, and a round trip back to Latin letters, and flags doubt so the agent makes the user confirm the name. Open option if this is not enough: use Claude Haiku for names behind the same interface.
3. **Unquoted `yes`/`no` in YAML become booleans** (found in M1, kept here as a standing rule for any future YAML).
4. **Sarvam returns dates as digits plus a native month name** in all 11 languages, which is why the date parser reads digits and month names instead of number words.

### STT language matrix, Sarvam (2026-11-29, corrected scoring)

Scores 0-1. Audio is Sarvam TTS output at 16 kHz, so this is an optimistic upper bound (same vendor, clean voice, no accent or noise). Texts were written by Claude and not verified by native speakers. Spacing differences ("Ram Kumar" vs "Ramkumar") are not counted as errors. Median STT latency 150-250 ms.

| Language | name | village | date | number | yes | no |
| --- | --- | --- | --- | --- | --- | --- |
| hi | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| en | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| ta | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| bn | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| mr | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| te | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| kn | 1.00 | 0.83 | 1.00 | 1.00 | 1.00 | 1.00 |
| ml | 0.75 | 0.67 | 1.00 | 1.00 | 1.00 | 1.00 |
| gu | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| pa | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| or | 0.62 | 1.00 | 0.00 | 1.00 | 1.00 | 1.00 |

Reading it: digits, yes/no and dates are reliable. Remaining differences are spelling variants of names (Kannada "ರಾಂಪುರ" vs "ರಾಮಪುರ", Malayalam "റാം" vs "രാമ", Odia added a surname). Odia's date came back as 1986 (said 1980), possibly my Odia wording; unverified. The takeaway for the product is already in the plan: names need the read-back confirmation step.

## Work log

Newest first. One line per working session: what changed, what was learned, what is next.

- 2026-11-30 (phone test 2: "a service we depend on (anthropic) failed" after a few turns): could not reproduce an Anthropic error in a 26-turn replay of the same PMSBY conversation (real Claude, speech off), so most likely a transient Anthropic failure. Two things were wrong regardless: any model hiccup in the interpreter, the router or the question answerer ended the whole turn with a red error, and the cause was not logged. Now those three failures are treated as "not understood" (the person is asked to repeat and the place is kept; after three, it offers to skip), the Anthropic client retries 4 times, and the real cause (exception class and a redacted short message) is logged to the server console as `WARNING boli.agents: interpreter failed: ...`. Also fixed from the replay: "No"/"Yes" to a text box that asks a yes/no question ("Do you have any disability?") was rejected, and is now saved without a confirmation round.
- 2026-11-30 (scenario sweep before the second phone test): ran ~35 scenario tests on the real stack plus 8 browser failure scenarios and a state-machine fuzz test. What they covered: gibberish and silence, repeat / question / go back, wrong and awkward numbers (short Aadhaar, bad checksum, future or incomplete date of birth, +91 mobile, words), "no" then a new answer, two read-back changes, odd input (prompt injection, 20-digit string in a name field, emoji, 1500 characters, script tags), parallel sessions, double tap, wiped session, tick boxes in three languages with pixel check of the right box, fillable-PDF upload, photo upload, garbage upload, all 11 languages' phrases and greetings, Bengali speaker on a Hindi form, English name on a Tamil form, the real audio path (silence, noise, spoken name and number), an answer too long for its box, network failure and retry, expired session, 502, server unreachable, blocked microphone, reload, small-phone layout. **Real bugs found and fixed:**
  1. The interpreter summarised long free-text answers (816 characters became 33): now told to copy word for word, with a check that the value is mostly words the person said.
  2. Dates said in English words ("fifteenth of March nineteen eighty") were not understood: number words now parse.
  3. Auto-listening silently never started when a reply had no audio to play (it read stale UI state): now decided from the reply itself.
  4. Routing sometimes failed with a cut-off answer: hidden thinking used the whole 600-token budget. Thinking is off for that call and the budget is larger.
  5. A plain "yes" cost 3.0 s (a model call to read one word): yes/no in all 11 languages is now recognised in code; "yes" turns take 1.8 s.
  6. On a phone the mic button sank below long introductions and the question was lost in text: the mic is sticky at the bottom and the question is the largest line.
  Measured turn times with real services (median): number 0.9 s, free text 1.9 s, spoken answer (STT + model + speech) 2.1 s, "yes" 1.8 s.
- 2026-11-29 (M6, phone test feedback): Siddhant's first phone run showed (1) no form on screen, (2) the first question was the form's own serial number, (3) a Hindi speaker got the English Jan Dhan form. Fixed: the screen now shows the real form cropped around the current field with the box highlighted (`GET /sessions/{id}/view`); the briefer judges `applicant_fills` and fields the applicant should not fill (serial numbers, office use) are marked office-use and announced, never asked; routing prefers the copy of the same form in the person's language, but purpose still decides first (my first wording sent a Tamil speaker asking for a bank account to a Tamil loan form, caught by the live routing test). Narration cache version bumped to 2.
- 2026-11-29 (M6): HTTP API over the engine (sessions, need, form, upload, say, hear, delete; error mapping; tests offline and live over HTTP) and the Next.js phone app. Same-origin `/api` proxy so one tunnel serves everything. The real microphone path works in headless Chromium with a Sarvam-generated Hindi clip as the fake mic, which also verifies the AudioWorklet recorder from M1.5. Bugs found by the browser tests: `new Audio()` crashed server rendering (now lazy); React dev mode revoked the PDF blob URL right after creating it (now created and revoked in one effect). `?autolisten=0` and `?sound=0` switch off the mic and the spoken replies (for typing-only use and tests).
- 2026-11-29 (M5): Built the session state, flow machine, store, deterministic capture, Pydantic AI language agents, narration cache and the engine. A full Hindi conversation passes live end to end (wrong Aadhaar caught, number confirmed, a field changed by voice, warning about blanks, PDF printed, session wiped, wire privacy check). 330 offline tests pass. Sarvam credits ran out before the Tamil test could run.
- 2026-11-29 (M4): Added fonts, the overlay writer, and value preparation. Shaping works in PyMuPDF with no fallback. 20 writer tests (pixel-level) plus 6 preparation tests and 3 live tests pass. Known limit: comb counts come from detected boxes, so a long row used for several fields (name, Aadhaar, mobile on Ujjwala all show 22) accepts shorter values left-aligned; field ids for forms with Hindi labels are numbered (`p1-field-12`) because there is no Latin text to slug.
- 2026-11-29 (M3): Built the schema, AcroForm parser, Claude adapter, OpenCV region detection, vision extractor, photo flattening, SQLite cache, seeded library of five real extractions, form routing and the extraction scorer. 242 offline tests and 31 live tests pass. Biggest finding: the vision model understands forms but cannot place boxes; letting it pick pixel-detected regions fixed that. Next: M4 PDF writer (start with the Indic-script rendering spike).
- 2026-11-29 (M2): Built validators, spoken-value normalizers, consistency checks, Sarvam translate/transliterate with a doubt-flagging wrapper, and log/LLM redaction. 177 unit/integration tests and 22 live tests pass. The new tests found the Indic tokenizer bug (see findings) and the Sarvam name-transliteration problems. Re-ran the STT matrix with corrected scoring. Next: M3 form reader.
- 2026-11-29 (M1): Smoke test passed all 7 checks. Built adapters (`SarvamSTT`, `WisprSTT`, `SarvamTTS`, shared HTTP helper with retries and secret-free errors), WAV validation, scoring and the language matrix. 45 unit/integration tests + 9 live tests pass; Wispr contract test skips. Web: WAV encoder, resampler, end-of-speech detector (23 tests) and a not-yet-run recorder. Learned: YAML reads unquoted `yes`/`no` keys as booleans (caught by a test); Odia is `or` in our registry but `od-IN` for Sarvam; TTS latency scales with text length. Next: M2.
- 2026-11-29 (M0): Scaffolded `apps/api` (uv, Python 3.12, FastAPI, pytest, ruff, pyright strict) and `apps/web` (Next.js 16, Tailwind, Vitest, Playwright, Prettier); settings loader, language registry, `/health` and `/languages`; Makefile, CI, pre-commit hook, no-mocks check; 13 API tests + 3 web tests green. Sourced five official forms. Wrote the live smoke script but could not run it (no `.env`). Learned: Sarvam TTS request uses `language_code`, models are `bulbul:v3` and `bulbul:v4-flash`; none of the government PDFs found are fillable; the Tamil form's text layer is garbled so it needs the vision path. Next: Siddhant adds `.env`; run smoke script; then M1.
- 2026-11-29: Wrote the implementation plan and this tracker. Verified Wispr and Sarvam API facts from their docs (see plan section 2). Next: Siddhant reviews and answers Q1-Q8, then M0.
