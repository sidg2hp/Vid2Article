export const SAMPLE = `Reliable AI begins with a question: what would count as evidence that this system works? A single convincing answer cannot tell us how often the system fails. We need repeatable tests and examples that reflect the actual task.

Retrieval helps a model find relevant context, but finding a paragraph is not the same as supporting an answer. Each claim should connect to evidence a reader can inspect. When the evidence is missing, the system should say so.

Evaluation becomes more useful when we separate different kinds of failure. A retrieval failure needs a different fix from an incorrect citation or a tool that timed out. Traces let us follow the path from the input to the outcome.

Small, well-documented experiments can reveal more than a large score without context. Record the dataset, the split, the baseline and the cost. Keep the failures alongside the successes so that changes remain interpretable.

The interface matters too. People need to inspect sources, understand uncertainty and recover from errors. A good product makes that work easier rather than hiding it behind a polished answer.`;
const STOP = new Set(
  "the and that this with from have your into than when what each more same should can for are but not".split(
    " ",
  ),
);
export function draft(text, title, count = 5) {
  if (text.length > 60000)
    throw Error("Please keep the transcript below 60,000 characters.");
  if ((text.match(/\S+/g) || []).length < 30)
    throw Error("Add at least 30 words of transcript before shaping a draft.");
  const paragraphs = text
    .trim()
    .split(/\n\s*\n/)
    .map((s) => s.trim())
    .filter(Boolean);
  const freq = new Map();
  const words = (s) =>
    (s.toLowerCase().match(/[a-z]{3,}/g) || []).filter((w) => !STOP.has(w));
  for (const w of words(text)) freq.set(w, (freq.get(w) || 0) + 1);
  const candidates = paragraphs
    .flatMap((p, source) =>
      (p.match(/[^.!?]+[.!?]+|[^.!?]+$/g) || [p]).map((s, index) => ({
        text: s.trim(),
        source,
        index,
        score:
          words(s).reduce((sum, w) => sum + (freq.get(w) || 0), 0) /
          Math.sqrt(Math.max(1, words(s).length)),
      })),
    )
    .filter((x) => x.text.length >= 30);
  if (!candidates.length)
    throw Error("Add complete sentences with at least 30 characters.");
  const ranked = candidates.sort((a, b) => b.score - a.score);
  const chosen = [],
    seen = new Set();
  for (const x of ranked) {
    if (!seen.has(x.source)) {
      chosen.push(x);
      seen.add(x.source);
    }
    if (chosen.length >= count) break;
  }
  for (const x of ranked) {
    if (chosen.length >= count) break;
    if (!chosen.includes(x)) chosen.push(x);
  }
  const passages = chosen.sort(
    (a, b) => a.source - b.source || a.index - b.index,
  );
  const heading = title.trim() || "Notes from the transcript";
  const markdown =
    "# " +
    heading +
    "\n\nExtractive draft — selected exact excerpts. No LLM generation.\n\n" +
    passages
      .map((x) => "> " + x.text + " [" + (x.source + 1) + "]")
      .join("\n\n") +
    "\n\n## Source paragraphs\n\n" +
    paragraphs.map((p, i) => "[" + (i + 1) + "] " + p).join("\n\n");
  return { title: heading, paragraphs, passages, markdown };
}
