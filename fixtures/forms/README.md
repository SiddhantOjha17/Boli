# Fixture forms

Real, official, publicly downloadable government forms used as test inputs (no synthetic stand-ins).
Downloaded 2026-11-29. Expected schemas (hand-labeled) will live next to each form as
`<name>.expected.json` in M3.8.

| File | Language | Kind | Source | Role |
| --- | --- | --- | --- | --- |
| `pmjdy_account_opening_hi.pdf` | Hindi | Scanned image, no text layer, 1 page | https://pmjdy.gov.in/files/Forms/account-opening/Hindi.pdf | **Demo form A** (Hindi speaker). Pure vision path. |
| `pmjdy_account_opening_en.pdf` | English | Scanned image, nearly no text layer, 1 page | https://pmjdy.gov.in/files/Forms/account-opening/English.pdf | Same form in English: cross-language output test |
| `ujjwala_kyc_v5_en.pdf` | English | Flat PDF with text layer, comb boxes (DD/MM/YYYY), 2 pages | https://PMUY.GOV.IN/documents/KYC.pdf | **Demo form B** (Tamil speaker, English form: name transliteration Tamil to English) |
| `tn_tabcedco_loan_application_ta.pdf` | Tamil | Flat PDF, free-text blanks inside sentences; text layer is garbled | https://tabcedco.tn.gov.in/APPLICATION.pdf | State-language form; blanks-in-prose extraction test |
| `pmsby_enrolment_en.pdf` | English | Flat PDF with text layer, 1 page, about 13 applicant fields | https://sbi.co.in/documents/14463/22726/consent+cum+declaration+PMSBY.pdf | **Short demo form** (accident insurance, Rs 12/20 a year): name, address, DOB, email, mobile, Aadhaar, disability, nominee, account number in boxes |
| `voter_form6_telangana_en.pdf` | English | Flat PDF with text layer, 2 pages | https://ceotelangana.nic.in/Forms/Newforms_01_08_2022/Form-6_English.pdf | Dense multi-section form; central form (state-language versions exist) |

## Known gaps

- **No fillable (AcroForm) government PDF found.** All five are flat. M3.2 (AcroForm parser) needs
  one; the proposal is a derived fixture: a real form with real widgets added by PyMuPDF.
- **No real phone photo yet.** M3.4 (photo preprocessing) needs one. Proposal: a photo of a
  printed copy of a form above, taken by Siddhant.
- Forms from the product plan not sourced yet (no stable official PDF found): NSP scholarship,
  MGNREGA job card Form 1, PMAY-G, passport. They are optional; the set above covers every
  extraction path (scan, flat-with-text, garbled-text, Hindi, Tamil, English).
