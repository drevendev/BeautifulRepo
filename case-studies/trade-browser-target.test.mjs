import assert from "node:assert/strict";
import test from "node:test";
import { LIVE_URL, PINNED_URL, selectBrowserTarget } from "./trade-browser-target.mjs";

test("default remains the mutable public site", () => {
  assert.deepEqual(selectBrowserTarget(), { mode: "live", url: LIVE_URL });
});
test("pinned mode requires the exact loopback URL", () => {
  assert.deepEqual(selectBrowserTarget({ mode: "pinned", url: PINNED_URL }),
    { mode: "pinned", url: PINNED_URL });
  for (const url of [undefined, LIVE_URL, "http://localhost:8765/", "http://127.0.0.1:8765/other"]) {
    assert.throws(() => selectBrowserTarget({ mode: "pinned", url }), /exact loopback/);
  }
});
test("live mode cannot silently become the HTTP fixture", () => {
  for (const url of [PINNED_URL, "https://user:pass@example.org/"]) {
    assert.throws(() => selectBrowserTarget({ mode: "live", url }), /HTTPS without credentials/);
  }
  assert.throws(() => selectBrowserTarget({ mode: "typo" }), /TARGET_MODE/);
});
