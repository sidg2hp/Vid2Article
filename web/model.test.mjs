import test from "node:test";
import assert from "node:assert/strict";
import { draft, SAMPLE } from "./model.mjs";
test("draft excerpts remain exact and reference their source paragraphs", () => {
  const d = draft(SAMPLE, "Example", 3);
  assert.equal(d.passages.length, 3);
  assert.equal(d.title, "Example");
  for (const p of d.passages)
    assert.ok(d.paragraphs[p.source].includes(p.text));
  assert.ok(
    d.passages.every((p, i) => !i || p.source >= d.passages[i - 1].source),
  );
  assert.ok(d.markdown.includes("## Source paragraphs"));
});
test("empty and oversized transcripts are rejected", () => {
  assert.throws(() => draft("too short", "title"));
  assert.throws(() => draft("a".repeat(60001), "title"));
});
