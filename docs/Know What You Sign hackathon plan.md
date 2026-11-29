# Know What You Sign: hackathon plan

Nov 28, 2026&#32;

A voice assistant that fills **any** government form through a conversation in your own Indian language, then reads it back so you can check it before you sign. It works with any form (picked from a library, or photographed on the spot) and any language the speech stack supports, with nothing hardcoded per form or per language. Built for the Scaler x Wispr Flow "India Runs on Voice" hackathon, civic services track.

## Problem

People who cannot read a form end up signing what someone else wrote for them, without being able to check it. Many central forms exist only in Hindi and English, and the problem shows up at the bank branch, the panchayat office and the Common Service Centre (CSC).

| Stat | Year | Source | Note |
| --- | --- | --- | --- |
| About **19%** of Indians aged 7+ cannot read and write | 2023-24 | PLFS | Use this as the single literacy headline |
| Rural women's literacy is **70.3%**, so about 3 in 10 cannot read | 2025 | PLFS | "Literate" is a lower bar than filling a form |
| Only **10.6%** speak English at any level; **at least 32%** speak neither Hindi nor English | 2011 | Census | The 32% is our calculation (100 minus 57.11 minus 10.62) |
| **81%** of e-Shram registrations went through CSCs and Seva Kendras; **59%** still assisted in Sep 2024 | 2021, 2024 | e-Shram data | Shows how many need help every time |
| **38%** of Indians (579 million) are not active internet users; **18%** of users go online on someone else's phone | 2025 | IAMAI-Kantar | Shared phones are the real channel |
| **26.9%** paid for form-filling help (median Rs 300, about a day's wage) | 2025 | Indus Action | One anonymised state |
| Only **3%** of welfare grievances were form errors; **72%** involved applications or documents | 2022 | Dvara Research | Why the agent checks, not just fills |

**Forms in Hindi and English only:** Jan Dhan account opening (58.90 crore beneficiaries, Aug 2026), National Scholarship Portal, PMAY-G portal, MGNREGA job card Form 1 (states may differ), Ujjwala LPG KYC. The Aadhaar enrolment form we found was English-only.

**Do not use on slides:** Form 6 (has state-language versions), the Ayushman app and myScheme claims (outdated), and the 2017 Google "60% rural" figure until its source is found.

## Product

One engine handles every form and every language. Each form is turned into a field schema once, and every spoken line is generated in the user's language at runtime, so adding a form or a language needs no new code.

1. **Pick language.** First screen lists every supported language in its own script, tap-able by icon for non-readers. The choice is sent to Wispr on every request.
2. **Get the form.** Two ways:
   - The user says what they need ("Mujhe loan chahiye") and the agent finds the matching form in the library, asking one clarifying question if needed.
   - The user photographs or uploads the form they were handed (PDF or photo).
3. **Understand the form.** Fillable PDFs are read directly. Otherwise a vision LLM extracts every field: original label, type, options, required or not, position on the page, section. It skips office-use, signature and photo boxes and tells the user. The schema is cached, so the next person with the same form starts instantly.
4. **Field by field.** The agent explains each field in plain language in the user's language, asks, and repeats the answer back for a yes or no. Each Wispr request carries that field's context (label, type, example values).
5. **Check.**
   - Type-based validators: dates, numbers, and known IDs (Aadhaar check digit, PAN, IFSC, 10-digit mobile, 6-digit PIN, email).
   - Numbers are read back in groups of four and kept out of the LLM and logs.
   - Consistency across fields (same name everywhere, age matches date of birth).
   - Any documents the form asks for are listed as they come up.
6. **Read back.** Every field is read aloud in the user's language, even when the form is in another language. The user corrects any field by voice.
7. **Output.** Answers are written onto the original form in the form's own language and script (names transliterated, free text translated), as a PDF the user prints. The session is then wiped.

**Works on a shared phone.** A family member or CSC operator can hold the device; the user still hears every field in their own language.

## Languages

We support every Indic language that Wispr can transcribe and Sarvam or AI4Bharat can speak. Wispr's speech-to-text is the limit, so the launch set depends on a first-hour test.

| Language | Wispr (ears) | Voice output | Status |
| --- | --- | --- | --- |
| Hindi | Auto-detected | Sarvam | Confirmed |
| Hinglish | Select explicitly | Sarvam | Confirmed |
| Tamil | Select explicitly | Sarvam | Confirmed |
| Bengali | Select explicitly | Sarvam | Confirmed |
| Urdu | Select explicitly | AI4Bharat Parler | Confirmed |
| Marathi, Telugu, Kannada, Malayalam, Gujarati, Punjabi, Odia | Not listed by Wispr, test it | Sarvam | Add if it passes |
| Assamese, Nepali and others | Not listed by Wispr, test it | AI4Bharat Parler | Add if it passes |

Source: [Wispr language docs](https://docs.wisprflow.ai/articles/3191899797-use-flow-with-multiple-languages).

**Design rules from Wispr's behaviour:**

- Flow picks one language per dictation, not per word, so the user picks a language once and we send it every time.
- Two hard-to-identify languages selected together can be transcribed wrong, so we never send more than one.
- Flow cleans up speech automatically, which can alter names and numbers, so the read-back step confirms them.

**If a language fails the test:** leave it out for the demo and say "Wispr-supported languages" in the pitch, to keep Wispr central. The plan to expand is Sarvam's Saaras v3 speech-to-text, which covers 23 languages, for those languages only.

**Two languages per session, both detected or chosen, never hardcoded:** the user's language (for the conversation and read-back) and the form's language (Hindi, English or a state language, detected from the form). Answers are written onto the form in the form's language, so a Tamil speaker can fill a Hindi form and a Hindi speaker can fill a Kannada one.

## Stack

Wispr is used at three levels: to build the product, as the product's ears, and for operators typing into real portals.

| Layer | Tool | Job |
| --- | --- | --- |
| Form reader | Fillable-PDF parser + vision LLM | Turns any PDF or photo into a field schema (label, type, options, required, position), cached per form |
| Ears | [Wispr Flow API](https://api-docs.wisprflow.ai/) (REST or WebSocket) | Speech to text, with the user's language and the current field's context sent on every answer |
| Brain | Form-agnostic LLM agent | Routes the need, explains each field, asks follow-ups, and generates every spoken line in the user's language |
| Validators | Type-based rules library | Dates, numbers and known IDs (Aadhaar, PAN, IFSC, mobile, PIN, email), run on the device |
| Names and text | AI4Bharat IndicXlit + translation | Transliterates names and translates free-text answers into the form's language and script |
| Voice | Sarvam Bulbul (fallback: AI4Bharat Indic Parler-TTS) | Speaks questions, explanations and the read-back |
| Output | PDF overlay writer (pdf-lib) | Writes answers onto the original form at each field's position; session wiped after |
| Operators | Wispr Flow app (Android floating bubble, desktop) | A CSC operator or Bank Mitra dictates the prepared answers into the real portal |
| Build | Wispr Flow desktop | Every prompt, edit and fix dictated; short clips recorded as proof |

### Speech output: why Sarvam first

| Option | Coverage | Pros | Cons |
| --- | --- | --- | --- |
| **[Sarvam Bulbul](https://www.sarvam.ai/apis/text-to-speech.md)** (pick) | 11: Hindi, Bengali, Tamil, Telugu, Kannada, Malayalam, Marathi, Gujarati, Punjabi, Odia, English | Most preferred for naturalness in a blind study; reads numbers and dates correctly; V4 Flash under 250 ms to first audio | Paid (about Rs 20-30 per 10,000 characters) |
| **[AI4Bharat Indic Parler-TTS](https://huggingface.co/ai4bharat/indic-parler-tts)** (fallback) | 21, incl. Urdu, Assamese, Nepali, Maithili | Free, open source | Self-hosted on a GPU, slower |
| **Bhashini** | Voice in 22 languages | Free, government-backed, good story for scale | Access and quality testing may not fit one weekend |

**Form schema** (the agent's intelligence, generated automatically): for each field, its original label, type, options, required flag, page position and section. The library starts with common forms (Jan Dhan, scholarship, pension, ration card, income certificate) and grows every time someone photographs a new one. Plain-language explanations are generated at runtime in whichever language the user picked.

## Demo and scope

**Demo: two forms, two languages, no form-specific code.** Showing a second, unseen form is what proves the engine is general.

**Demo script (about 2 minutes):**

1. User A picks Hindi and says "Main kisaan hoon, mujhe loan chahiye." The agent explains a bank account comes first and opens the Jan Dhan form from the library.
2. The agent walks through a few fields, explaining terms like "nominee" in plain words. One wrong Aadhaar digit is caught and re-asked.
3. Read-back, one correction by voice, filled PDF.
4. User B picks Tamil and photographs a different form they were handed (for example a state income certificate application). The app reads its fields in seconds and starts asking in Tamil.
5. The second form comes out filled in its own language, with the name transliterated correctly.

**Stretch goal: check mode.** The user photographs a form someone else filled, and the assistant reads it back in their language and flags blanks or odd entries. Build only if the core is solid.

**Out of scope (say it in the pitch):**

- Submitting to government portals (no API, CAPTCHA, Aadhaar OTP). The user prints the form.
- Guaranteeing eligibility.
- Storing any personal data. Everything is wiped after the session, in line with the DPDP Act.
- Cases no form can fix (no land record, no ancestral caste document), which get pointed to grievance or legal-aid channels.

## Build plan and open questions

The order puts the riskiest piece (Wispr language coverage) first.

- [ ] Get a Wispr API key and confirm limits
- [ ] Test Wispr on each untested language with five real answers: a name, a village, a date, a number, a yes/no
- [ ] Fix the launch language list from the test results
- [ ] Build the form reader: fillable-PDF parsing plus vision extraction into the field schema
- [ ] Test the form reader on 5 different real forms (central and state, Hindi, English, one state language)
- [ ] Build the form-agnostic voice loop: Wispr in, agent, Sarvam out
- [ ] Build the type-based validators and name transliteration
- [ ] Build the overlay writer that fills the original form PDF
- [ ] Build the read-back and voice corrections
- [ ] Seed the form library with 5 common forms and their routing phrases
- [ ] Record build clips dictated through Wispr Flow
- [ ] Rehearse the 2-minute demo
- [ ] Stretch: check mode

**Open questions**

- Do we have Wispr API access, or does the hackathon provide it?
- Does the Round 2 problem statement (released 27 Nov, due 29 Nov) change the scope?
- Product name: "Know What You Sign" is a working title.
- Find the source for the 2017 Google "60% rural" figure, or drop it.
