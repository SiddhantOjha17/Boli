import {
  Newsreader,
  Noto_Sans,
  Noto_Sans_Bengali,
  Noto_Sans_Devanagari,
  Noto_Sans_Gujarati,
  Noto_Sans_Gurmukhi,
  Noto_Sans_Kannada,
  Noto_Sans_Malayalam,
  Noto_Sans_Oriya,
  Noto_Sans_Tamil,
  Noto_Sans_Telugu,
  Noto_Serif_Bengali,
  Noto_Serif_Devanagari,
  Noto_Serif_Gujarati,
  Noto_Serif_Gurmukhi,
  Noto_Serif_Kannada,
  Noto_Serif_Malayalam,
  Noto_Serif_Oriya,
  Noto_Serif_Tamil,
  Noto_Serif_Telugu,
} from "next/font/google";

/**
 * One serif (questions, headings) and one sans (everything else) per script. Each Indic family
 * is downloaded only when a page actually shows that script, and none is preloaded. `globals.css`
 * chains them, so the browser picks, character by character, the first family with the glyph.
 * (next/font reads these calls statically: each must be its own const with literal options.)
 */
const serif = Newsreader({
  subsets: ["latin"],
  display: "swap",
  variable: "--f-serif",
  style: ["normal", "italic"],
});
const sans = Noto_Sans({ subsets: ["latin"], display: "swap", variable: "--f-sans" });

const serif_hi = Noto_Serif_Devanagari({
  subsets: ["devanagari"],
  display: "swap",
  preload: false,
  variable: "--f-serif-hi",
});
const serif_ta = Noto_Serif_Tamil({
  subsets: ["tamil"],
  display: "swap",
  preload: false,
  variable: "--f-serif-ta",
});
const serif_bn = Noto_Serif_Bengali({
  subsets: ["bengali"],
  display: "swap",
  preload: false,
  variable: "--f-serif-bn",
});
const serif_te = Noto_Serif_Telugu({
  subsets: ["telugu"],
  display: "swap",
  preload: false,
  variable: "--f-serif-te",
});
const serif_kn = Noto_Serif_Kannada({
  subsets: ["kannada"],
  display: "swap",
  preload: false,
  variable: "--f-serif-kn",
});
const serif_ml = Noto_Serif_Malayalam({
  subsets: ["malayalam"],
  display: "swap",
  preload: false,
  variable: "--f-serif-ml",
});
const serif_gu = Noto_Serif_Gujarati({
  subsets: ["gujarati"],
  display: "swap",
  preload: false,
  variable: "--f-serif-gu",
});
const serif_pa = Noto_Serif_Gurmukhi({
  subsets: ["gurmukhi"],
  display: "swap",
  preload: false,
  variable: "--f-serif-pa",
});
const serif_or = Noto_Serif_Oriya({
  subsets: ["oriya"],
  display: "swap",
  preload: false,
  variable: "--f-serif-or",
});
const sans_hi = Noto_Sans_Devanagari({
  subsets: ["devanagari"],
  display: "swap",
  preload: false,
  variable: "--f-sans-hi",
});
const sans_ta = Noto_Sans_Tamil({
  subsets: ["tamil"],
  display: "swap",
  preload: false,
  variable: "--f-sans-ta",
});
const sans_bn = Noto_Sans_Bengali({
  subsets: ["bengali"],
  display: "swap",
  preload: false,
  variable: "--f-sans-bn",
});
const sans_te = Noto_Sans_Telugu({
  subsets: ["telugu"],
  display: "swap",
  preload: false,
  variable: "--f-sans-te",
});
const sans_kn = Noto_Sans_Kannada({
  subsets: ["kannada"],
  display: "swap",
  preload: false,
  variable: "--f-sans-kn",
});
const sans_ml = Noto_Sans_Malayalam({
  subsets: ["malayalam"],
  display: "swap",
  preload: false,
  variable: "--f-sans-ml",
});
const sans_gu = Noto_Sans_Gujarati({
  subsets: ["gujarati"],
  display: "swap",
  preload: false,
  variable: "--f-sans-gu",
});
const sans_pa = Noto_Sans_Gurmukhi({
  subsets: ["gurmukhi"],
  display: "swap",
  preload: false,
  variable: "--f-sans-pa",
});
const sans_or = Noto_Sans_Oriya({
  subsets: ["oriya"],
  display: "swap",
  preload: false,
  variable: "--f-sans-or",
});

/** Class names that define every font variable; put them on <html>. */
export const fontVariables = [
  serif.variable,
  sans.variable,
  serif_hi.variable,
  serif_ta.variable,
  serif_bn.variable,
  serif_te.variable,
  serif_kn.variable,
  serif_ml.variable,
  serif_gu.variable,
  serif_pa.variable,
  serif_or.variable,
  sans_hi.variable,
  sans_ta.variable,
  sans_bn.variable,
  sans_te.variable,
  sans_kn.variable,
  sans_ml.variable,
  sans_gu.variable,
  sans_pa.variable,
  sans_or.variable,
].join(" ");
