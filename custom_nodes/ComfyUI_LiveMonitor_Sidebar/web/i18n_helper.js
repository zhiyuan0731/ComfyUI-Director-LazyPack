const LANG_KEY = "comfy_livemonitor_lang";
const EVENT_NAME = "clm-lang-change";

export function getLang() {
  try {
    const saved = localStorage.getItem(LANG_KEY);
    if (saved === "en" || saved === "zh") return saved;
    const comfyLocale =
      localStorage.getItem("Comfy.Settings.Comfy.Locale") ||
      navigator.language ||
      "zh";
    return String(comfyLocale).toLowerCase().startsWith("en") ? "en" : "zh";
  } catch {
    return "zh";
  }
}

export function setLang(lang) {
  const next = lang === "en" ? "en" : "zh";
  try {
    localStorage.setItem(LANG_KEY, next);
  } catch {}
  window.dispatchEvent(new CustomEvent(EVENT_NAME, { detail: { lang: next } }));
  return next;
}

export function toggleLang() {
  return setLang(getLang() === "en" ? "zh" : "en");
}

export function tr(zh, en) {
  return getLang() === "en" ? en : zh;
}

export function langBtnLabel() {
  return getLang() === "en" ? "中文" : "EN";
}

export function langBtnTip() {
  return tr("切换为英文界面 (Switch to English)", "Switch to Chinese (切换为中文界面)");
}

export function onLangChange(handler) {
  const listener = (ev) => handler(ev?.detail?.lang || getLang());
  window.addEventListener(EVENT_NAME, listener);
  return () => window.removeEventListener(EVENT_NAME, listener);
}
