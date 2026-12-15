// Language catalogue parity and browser i18n helpers.
let pass = 0, fail = 0;
const check = (name, cond, detail = "") => {
  if (cond) { pass++; console.log(`OK   ${name}`); }
  else { fail++; console.log(`FAIL ${name}${detail ? "  — " + detail : ""}`); }
};

globalThis.window = { localStorage: {
  _data: {},
  getItem(k) { return k in this._data ? this._data[k] : null; },
  setItem(k, v) { this._data[k] = String(v); },
} };

const i18n = await import("../web/js/i18n.js");
const { TRANSLATIONS, t, setLanguage, getLanguage, normaliseLanguage,
        storedLanguage, saveLanguage, LANGUAGES } = i18n;

const en = Object.keys(TRANSLATIONS.en).sort();
const it = Object.keys(TRANSLATIONS.it).sort();
check("English and Italian catalogues have identical keys",
  JSON.stringify(en) === JSON.stringify(it),
  JSON.stringify(en.filter((k) => !it.includes(k))));
check("English is the default", getLanguage() === "en");
check("English and Italian are offered",
  JSON.stringify(LANGUAGES.map(([k]) => k)) === JSON.stringify(["en", "it"]));
check("localised status renders", t("status.to_move", { color: t("color.white") }) === "White to move");
setLanguage("it");
check("switching to Italian changes the status",
  t("status.to_move", { color: t("color.white") }) === "Muove il Bianco");
check("Italian singular and plural move counts",
  t("result.win_detail", { color: "Bianco", moves: 1, count: 1 })
    === "Vince il Bianco · 1 mossa"
  && t("result.win_detail", { color: "Bianco", moves: 2, count: 2 })
    === "Vince il Bianco · 2 mosse");
check("unknown locale falls back to English", normaliseLanguage("fr") === "en");
check("regional codes map to a supported language", normaliseLanguage("it-IT") === "it");
check("a missing choice defaults to English", storedLanguage() === "en");
saveLanguage("it");
check("the choice is remembered", storedLanguage() === "it");
check("the language is exposed as the document language",
  typeof document === "undefined" || document.documentElement.lang === "it");

console.log(`\n${pass} passed, ${fail} failed`);
process.exitCode = fail ? 1 : 0;
