export const $ = (id) => document.getElementById(id);
export const esc = (s) =>
  String(s).replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
export function download(name, text, type = "text/plain") {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export function chart(
  lines,
  {
    min = 0,
    max = 1,
    xLabel = "",
    yLabel = "",
    xMin = 0,
    xMax = 1,
    xTicks = [],
  } = {},
) {
  const mobile = (globalThis.innerWidth || 1440) < 600;
  const left = mobile ? 65 : 55,
    right = mobile ? 390 : 855,
    top = 30,
    bottom = mobile ? 240 : 290;
  const width = mobile ? 410 : 890,
    height = mobile ? 280 : 340;
  let grid = "";
  for (let i = 0; i < 5; i++) {
    const y = top + (i * (bottom - top)) / 4;
    grid += `<line class="gridline" x1="${left}" y1="${y}" x2="${right}" y2="${y}"/><text x="3" y="${y + 5}">${(max - ((max - min) * i) / 4).toFixed(1)}</text>`;
  }
  for (const x of xTicks) {
    const pos = left + ((x - xMin) / (xMax - xMin)) * (right - left);
    grid += `<text x="${pos}" y="${bottom + 24}" text-anchor="middle">${x}</text>`;
  }
  const paths = lines
    .map(
      (l) =>
        `<polyline fill="none" stroke="${l.color}" stroke-width="${l.width || 2}" opacity="${l.opacity || 1}" points="${l.values.map((v, i) => `${left + (i * (right - left)) / Math.max(1, (l.total || l.values.length) - 1)},${bottom - ((v - min) / (max - min || 1)) * (bottom - top)}`).join(" ")}"/>`,
    )
    .join("");
  return `<div class="chart-caption">${esc(yLabel)}</div><svg class="chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="${esc(yLabel)} by ${esc(xLabel)}"><title>${esc(yLabel)} by ${esc(xLabel)}</title>${grid}${paths}</svg><div class="chart-caption">${esc(xLabel)}</div>`;
}
