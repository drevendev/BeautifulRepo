/** Distinguish the immutable loopback fixture from the mutable public site. */
export const PINNED_URL = "http://127.0.0.1:8765/";
export const LIVE_URL = "https://drevendev.github.io/trade_simulation/";

export function selectBrowserTarget({ mode = "live", url } = {}) {
  if (mode === "pinned") {
    if (url !== PINNED_URL) throw new Error("Pinned target must be the exact loopback fixture URL");
    return { mode, url };
  }
  if (mode !== "live") throw new Error("TARGET_MODE must be pinned or live");
  const parsed = new URL(url || LIVE_URL);
  if (parsed.protocol !== "https:" || parsed.username || parsed.password) {
    throw new Error("Live TARGET_URL must be HTTPS without credentials");
  }
  return { mode, url: parsed.toString() };
}
