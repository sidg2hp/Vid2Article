import { $, esc, download } from "./common.mjs";
import { draft, SAMPLE } from "./model.mjs";
let result = null,
  opener = null;
$("transcript").value = SAMPLE;
function count() {
  $("count").textContent =
    ($("transcript").value.match(/\S+/g) || []).length + " words";
  if (result) {
    $("status").textContent = "Source changed · shape a fresh draft";
    $("export").disabled = true;
    $("copy").disabled = true;
  }
}
$("transcript").oninput = count;
$("title").oninput = () => {
  if (result) {
    $("status").textContent = "Title changed · shape a fresh draft";
    $("export").disabled = true;
    $("copy").disabled = true;
  }
};
$("length").onchange = () => {
  if (result) {
    $("status").textContent = "Length changed · shape a fresh draft";
    $("export").disabled = true;
    $("copy").disabled = true;
  }
};
$("sample").onclick = () => {
  $("transcript").value = SAMPLE;
  count();
};
$("generate").onclick = () => {
  try {
    result = draft($("transcript").value, $("title").value, +$("length").value);
    $("error").textContent = "";
    $("article").innerHTML =
      `<div class="eyebrow">SOURCE-LINKED / EXTRACTIVE DRAFT</div><h2 class="draft-title">${esc(result.title)}</h2><p class="draft-deck">Selected passages from your transcript, in their original order.</p>${result.passages.map((x) => `<p class="draft-block">“${esc(x.text)}”<button data-source="${x.source}" aria-label="Read source paragraph ${x.source + 1}">[${x.source + 1}]</button></p>`).join("")}<p class="draft-foot">${result.passages.length} selected passages · ${result.paragraphs.length} source paragraphs. Quotes are exact excerpts; this is not an LLM-generated article.</p>`;
    $("status").textContent = "Draft ready · review the source";
    $("export").disabled = false;
    $("copy").disabled = false;
    $("copy-status").textContent = "";
  } catch (e) {
    $("error").textContent = e.message;
  }
};
$("article").onclick = (e) => {
  const b = e.target.closest("[data-source]");
  if (!b || !result) return;
  opener = b;
  const i = +b.dataset.source;
  $("source-title").textContent = "Source paragraph " + (i + 1);
  $("source-text").textContent = result.paragraphs[i];
  $("source-reader").hidden = false;
  $("source-reader").tabIndex = -1;
  $("source-reader").focus();
  $("source-reader").scrollIntoView({
    behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
      ? "instant"
      : "smooth",
    block: "center",
  });
};
function close() {
  $("source-reader").hidden = true;
  opener?.focus();
}
$("close").onclick = close;
$("source-reader").onkeydown = (e) => {
  if (e.key === "Escape") close();
};
$("export").onclick = () => {
  if (result)
    download("vid2article-draft.md", result.markdown, "text/markdown");
};
$("copy").onclick = async () => {
  if (!result) return;
  try {
    await navigator.clipboard.writeText(result.markdown);
    $("copy-status").textContent = "Draft copied.";
  } catch {
    $("copy-status").textContent =
      "Clipboard unavailable. Use Export Markdown instead.";
  }
};
count();
