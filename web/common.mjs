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
  let grid = "";
  for (let i = 0; i < 5; i++) {
    let y = 30 + i * 65;
    grid += `<line class="gridline" x1="55" y1="${y}" x2="855" y2="${y}"/><text x="6" y="${y + 4}">${(max - ((max - min) * i) / 4).toFixed(1)}</text>`;
  }
  for (const x of xTicks) {
    const position = 55 + ((x - xMin) / (xMax - xMin)) * 800;
    grid += `<text x="${position}" y="308" text-anchor="middle">${x}</text>`;
  }
  const paths = lines
    .map(
      (l) =>
        `<polyline fill="none" stroke="${l.color}" stroke-width="${l.width || 2}" opacity="${l.opacity || 1}" points="${l.values.map((v, i) => `${55 + (i * 800) / Math.max(1, (l.total || l.values.length) - 1)},${290 - ((v - min) / (max - min || 1)) * 260}`).join(" ")}"/>`,
    )
    .join("");
  return `<svg class="chart" viewBox="0 0 890 340" role="img" aria-label="${esc(yLabel)} by ${esc(xLabel)}"><title>${esc(yLabel)} by ${esc(xLabel)}</title>${grid}${paths}<text x="55" y="326">${esc(xLabel)}</text><text x="55" y="15">${esc(yLabel)}</text></svg>`;
}
