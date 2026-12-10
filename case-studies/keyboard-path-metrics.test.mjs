import test from "node:test";
import assert from "node:assert/strict";
import {
  COLLAPSED_TABS,
  assessCollapsedTabs,
  assessM3Keyboard,
  walkTabPath,
} from "./keyboard-path-metrics.mjs";

const good = selector => ({
  selector, matches: true, focusVisible: true, outlined: true,
  inViewport: true, hasNameCandidate: true,
});
const sweep = () => COLLAPSED_TABS.map(row => good(row.selector));
const m3 = () => ({
  summaryFocus: good("#chapter-m3 > summary"),
  openBefore: false,
  openAfterEnter: true,
  tickFocus: { ...good("#m3-tick"), descriptionTarget: "m3-tick-readout" },
  before: { value: 60, max: 60, readout: "tick 59" },
  left: { value: 59, max: 60, readout: "tick 58" },
  restored: { value: 60, max: 60, readout: "tick 59" },
});

test("accepts ten observed collapsed-page Tab stops in exact order", () => {
  assert.equal(assessCollapsedTabs(sweep()).passed, true);
});
test("rejects missing last summary", () => {
  assert.equal(assessCollapsedTabs(sweep().slice(0, -1)).passed, false);
});
test("rejects reordered middle summaries", () => {
  const rows = sweep();
  [rows[6], rows[7]] = [rows[7], rows[6]];
  assert.equal(assessCollapsedTabs(rows).passed, false);
});
test("rejects missing visible outline", () => {
  const rows = sweep();
  rows[7].outlined = false;
  assert.match(assessCollapsedTabs(rows).problems.join(" "), /no-outline/);
});
test("rejects focus not visible in the physical CSS viewport", () => {
  const rows = sweep();
  rows[8].inViewport = false;
  assert.match(assessCollapsedTabs(rows).problems.join(" "), /outside-viewport/);
});
test("rejects elements without a DOM label candidate", () => {
  const rows = sweep();
  rows[3].hasNameCandidate = false;
  assert.match(assessCollapsedTabs(rows).problems.join(" "), /no-dom-label-candidate/);
});
test("accepts keyboard-opened M3 and restored native tick", () => {
  assert.equal(assessM3Keyboard(m3()).passed, true);
});
test("rejects a summary opened before Enter", () => {
  const run = m3(); run.openBefore = true;
  assert.match(assessM3Keyboard(run).problems.join(" "), /enter-did-not-open/);
});
test("rejects a missing range description relationship", () => {
  const run = m3(); run.tickFocus.descriptionTarget = null;
  assert.match(assessM3Keyboard(run).problems.join(" "), /description-not-linked/);
});
test("rejects a slider moved in the DOM without changed readout", () => {
  const run = m3(); run.left.readout = run.before.readout;
  assert.match(assessM3Keyboard(run).problems.join(" "), /no-rendered-change/);
});
test("rejects a right-arrow action that did not restore the original sample", () => {
  const run = m3(); run.restored.value = 59;
  assert.match(assessM3Keyboard(run).problems.join(" "), /did-not-restore/);
});

const route = ["#entrance", "#tick"];
const observed = (selector, overrides = {}) => ({
  matches: selector ? [selector] : [], actualTag: "BUTTON",
  actualId: selector || "play", focusVisible: true, ...overrides,
});
const advanceThrough = rows => {
  let index = 0;
  return async () => {
    assert.ok(index < rows.length, "walk must not consume unprovided stops");
    return rows[index++];
  };
};

test("pinned traversal retains exact order and stops at the expected tick", async () => {
  const result = await walkTabPath(route, advanceThrough(route.map(x => observed(x))));
  assert.equal(result.passed, true);
  assert.equal(result.trace.length, 2);
});

test("live traversal records an extra visible stop without substituting it for the tick", async () => {
  const rows = [observed(route[0]), observed(null), observed(route[1])];
  const result = await walkTabPath(route, advanceThrough(rows), { allowExtra: true });
  assert.equal(result.passed, true);
  assert.deepEqual(result.trace, rows);
  assert.equal(result.reached, 2);
  assert.equal((await walkTabPath(route, advanceThrough(rows))).problem, "unexpected-stop");
});

test("live traversal rejects reordered or repeated known stops", async () => {
  for (const rows of [[observed(route[1])], [observed(route[0]), observed(route[0])]]) {
    const result = await walkTabPath(route, advanceThrough(rows), { allowExtra: true });
    assert.equal(result.problem, "known-stop-out-of-order");
    assert.equal(result.passed, false);
  }
});

test("live traversal rejects unobservable extra focus instead of silently skipping it", async () => {
  for (const extra of [observed(null, { focusVisible: false }), observed(null, { actualTag: "BODY" })]) {
    const result = await walkTabPath(route, advanceThrough([extra]), { allowExtra: true });
    assert.equal(result.problem, "unexpected-stop-without-visible-focus");
  }
});

test("live traversal cannot pass when a required stop is missing or the budget runs out", async () => {
  const rows = [observed(route[0]), observed(null), observed(null)];
  const result = await walkTabPath(route, advanceThrough(rows), { allowExtra: true, maxExtra: 1 });
  assert.equal(result.passed, false);
  assert.equal(result.reached, 1);
  assert.equal(result.problem, "extra-stop-budget-exhausted");
  assert.equal(result.trace.length, 3);
});

test("320px route preserves all ten known stops and four reverse chapter stops", async () => {
  const selectors = COLLAPSED_TABS.map(step => step.selector);
  const forward = selectors.map(selector => observed(selector));
  forward.splice(2, 0, observed(null, { actualId: "spotlight-play" }));
  const result = await walkTabPath(selectors, advanceThrough(forward), { allowExtra: true });
  assert.equal(result.passed, true);
  assert.equal(result.trace.length, 11);
  const reverse = selectors.slice(5, 9).reverse();
  const back = reverse.map(selector => observed(selector));
  back.splice(1, 0, observed(null));
  assert.equal((await walkTabPath(reverse, advanceThrough(back), { allowExtra: true })).passed, true);
  assert.equal((await walkTabPath(reverse, advanceThrough(back))).passed, false);
});

test("partial entrance rejects a known chapter arriving before the tick", async () => {
  const selectors = COLLAPSED_TABS.map(step => step.selector);
  const rows = [observed(selectors[0]), observed(selectors[1]), observed(selectors[5])];
  const result = await walkTabPath(selectors.slice(0, 5), advanceThrough(rows), { allowExtra: true });
  assert.equal(result.problem, "known-stop-out-of-order");
  assert.equal(result.reached, 2);
});
