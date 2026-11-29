# SunKe: status

Single status file for the solo build. The plan lives in [IMPLEMENTATION_PLAN.md](./IMPLEMENTATION_PLAN.md); task IDs below match it. Update this file in the same commit as the work it describes.

**Last updated:** 2026-11-29
**Current milestone:** M2 done; next is M3 (form reader). Wispr-dependent and browser-dependent items from M1 still open.

## Blockers and waiting on

| Item | Needed for | Status |
| --- | --- | --- |
| Wispr API key (goes in `.env` as `WISPR_API_KEY`) | M8 only | Not received. Everything else proceeds without it. |
| Real phone photo of a printed form | M3.4 photo preprocessing | Not needed until M3 |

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
- [~] M1.5 Browser capture: WAV encoder, resampler and end-of-speech detector done and unit-tested (23 tests); WAV cross-checked against the Python validator. `AnswerRecorder` (getUserMedia + AudioWorklet) is written and type-checked but **not yet run in a browser**; first run is the M6.8 E2E and the M7.2 phone test
- [x] M1.6 Language test harness and matrix (Sarvam done; Wispr column waits for key)
- [x] M1.7 Latency is recorded on every STT/TTS result (`latency_ms`); numbers below

### M2. Validators, normalizers, text services
- [x] M2.1 Validators (Aadhaar with Verhoeff, PAN, IFSC, mobile, PIN, email, date, number, account number) behind one `validate(field_type, ...)` entry point
- [x] M2.2 Spoken-value normalizers: digit words in all 11 languages plus English, native-script digits, "double/triple", dates (digits + native month names, verified against real STT output), spoken email, grouping digits in fours for read-back. Not done on purpose: number words inside dates ("fifteenth March"); STT already returns digits, and when a date cannot be read the parser reports which of day/month/year is missing so the agent asks for them one at a time
- [x] M2.3 Cross-field consistency: name match (titles, order, initials), age vs date of birth, PIN zone vs state (advisory, silent on unknown states)
- [x] M2.4 Transliterator and Translator (Sarvam), plus a checked transliteration that flags doubtful results; see findings below
- [x] M2.5 Redaction and logging formatter (exact values + number/PAN/email patterns; covers messages, arguments and tracebacks). The LLM-request guard `ensure_clean` exists; wiring it into the Claude adapter is part of M5

### M3. Form reader and library
- [ ] M3.1 `FormSchema` and `Field` models
- [ ] M3.2 AcroForm parser
- [ ] M3.3 Vision extractor
- [ ] M3.4 Photo preprocessing
- [ ] M3.5 Schema cache
- [ ] M3.6 Seeded form library
- [ ] M3.7 Routing
- [ ] M3.8 Extraction evaluation

### M4. PDF writer
- [ ] M4.1 Font bundle
- [ ] M4.2 Complex-script spike
- [ ] M4.3 AcroForm filling
- [ ] M4.4 Overlay writer
- [ ] M4.5 Output assembly
- [ ] M4.6 Visual verification

### M5. Conversation engine
- [ ] M5.1 Session store and wipe
- [ ] M5.2 State machine
- [ ] M5.3 Haiku-backed steps
- [ ] M5.4 Deterministic sensitive-field path
- [ ] M5.5 Documents-needed list
- [ ] M5.6 Read-back and voice corrections
- [ ] M5.7 Two-language model
- [ ] M5.8 Skipped-field narration

### M6. Web app
- [ ] M6.1 Language picker
- [ ] M6.2 Need screen
- [ ] M6.3 Conversation screen
- [ ] M6.4 Read-back screen
- [ ] M6.5 Result screen
- [ ] M6.6 PWA and accessibility
- [ ] M6.7 Generated API client
- [ ] M6.8 Playwright E2E

### M7. Demo hardening
- [ ] M7.1 Two-form two-language run, latency fixes
- [ ] M7.2 ngrok run-book and real-phone test
- [ ] M7.3 Failure paths
- [ ] M7.4 Honest-limits pitch content

### M8. Wispr activation (blocked on key)
- [ ] M8.1 Key in place, contract tests green
- [ ] M8.2 Language matrix for Wispr, launch list fixed
- [ ] M8.3 Wispr vs Sarvam comparison
- [ ] M8.4 Field-context benefit test
- [ ] M8.5 Optional WebSocket streaming
- [ ] M8.6 "Built with Wispr Flow" clips

### M9. Stretch
- [ ] M9.1 Check mode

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

### Findings that change how we build (2026-11-29, M2)

1. **Python's `\w` breaks Indic words.** Vowel signs (matras) are not "word characters", so `re.split(r"\W+", "कुमार")` cuts the word apart. A test caught it in the new digit parser; it had also silently made my first STT scores too lenient. Fixed with one shared tokenizer (`sunke/text.py`); the language matrix was re-run (table below is the corrected one).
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

- 2026-11-29 (M2): Built validators, spoken-value normalizers, consistency checks, Sarvam translate/transliterate with a doubt-flagging wrapper, and log/LLM redaction. 177 unit/integration tests and 22 live tests pass. The new tests found the Indic tokenizer bug (see findings) and the Sarvam name-transliteration problems. Re-ran the STT matrix with corrected scoring. Next: M3 form reader.
- 2026-11-29 (M1): Smoke test passed all 7 checks. Built adapters (`SarvamSTT`, `WisprSTT`, `SarvamTTS`, shared HTTP helper with retries and secret-free errors), WAV validation, scoring and the language matrix. 45 unit/integration tests + 9 live tests pass; Wispr contract test skips. Web: WAV encoder, resampler, end-of-speech detector (23 tests) and a not-yet-run recorder. Learned: YAML reads unquoted `yes`/`no` keys as booleans (caught by a test); Odia is `or` in our registry but `od-IN` for Sarvam; TTS latency scales with text length. Next: M2.
- 2026-11-29 (M0): Scaffolded `apps/api` (uv, Python 3.12, FastAPI, pytest, ruff, pyright strict) and `apps/web` (Next.js 16, Tailwind, Vitest, Playwright, Prettier); settings loader, language registry, `/health` and `/languages`; Makefile, CI, pre-commit hook, no-mocks check; 13 API tests + 3 web tests green. Sourced five official forms. Wrote the live smoke script but could not run it (no `.env`). Learned: Sarvam TTS request uses `language_code`, models are `bulbul:v3` and `bulbul:v4-flash`; none of the government PDFs found are fillable; the Tamil form's text layer is garbled so it needs the vision path. Next: Siddhant adds `.env`; run smoke script; then M1.
- 2026-11-29: Wrote the implementation plan and this tracker. Verified Wispr and Sarvam API facts from their docs (see plan section 2). Next: Siddhant reviews and answers Q1-Q8, then M0.
