const $ = (s) => document.querySelector(s),
  $$ = (s) => [...document.querySelectorAll(s)];
const esc = (x) =>
  String(x ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const fmt = (x) =>
  Number(x.toPrecision(4)).toLocaleString("en-US", {
    maximumSignificantDigits: 5,
  });
const icons = {
  samples: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  down: "m6 9 6 6 6-6",
  upload: "M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5",
  download: "M12 3v13m-5-5 5 5 5-5M4 16v5h16v-5",
  image: "M3 3h18v18H3zM3 17l5-5 4 4 4-5 5 6M9 8a1 1 0 1 1-2 0 1 1 0 0 1 2 0",
  expand: "M4 9V4h5m6 0h5v5m0 6v5h-5M9 20H4v-5",
  edit: "M4 16 16 4l4 4L8 20H4zM13 7l4 4",
  scan: "M3 8V3h5m8 0h5v5m0 8v5h-5M8 21H3v-5m3-4h12",
  close: "M5 5l14 14M5 19 19 5",
  alert: "M12 3 2 21h20L12 3Zm0 7v4m0 3v.3",
  ok: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM7 12l3 3 7-7",
  copy: "M8 8h12v13H8zM4 16H3V3h12v1",
  bars: "M4 20h16M6 16V9m6 7V4m6 12v-5",
};
const icon = (n, s = 17) =>
  `<svg aria-hidden="true" width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.85"><path d="${icons[n]}"/></svg>`;
$$("[data-i]").forEach((el) => (el.innerHTML = icon(el.dataset.i)));
const cases = {
  revenue: ["Monthly revenue", "One stretched column"],
  visitors: ["Library visits", "A shortened horizontal bar"],
  delivery: ["On-time deliveries", "A baseline above zero"],
  orders: ["Orders shipped", "A proportional chart"],
};
let source,
  data,
  view = "overlay",
  timer,
  ready = false;
const dialog = $("#modal");
function modal(title, html, large = false) {
  $("#mtitle").textContent = title;
  $("#content").innerHTML = html;
  dialog.classList.toggle("large", large);
  dialog.showModal();
  dialog.scrollTop = 0;
}
$("#close").onclick = () => dialog.close();
dialog.onclick = (e) => {
  const r = dialog.getBoundingClientRect();
  if (
    e.clientX < r.left ||
    e.clientX > r.right ||
    e.clientY < r.top ||
    e.clientY > r.bottom
  )
    dialog.close();
};
function notify(msg) {
  clearTimeout(timer);
  $("#toast").textContent = msg;
  $("#toast").hidden = false;
  timer = setTimeout(() => ($("#toast").hidden = true), 5200);
}
function page(id) {
  $$("main>section").forEach((el) => (el.hidden = el.id !== id));
  $$("nav button").forEach((el) =>
    el.classList.toggle("active", el.dataset.page === id),
  );
  window.scrollTo(0, 0);
}
$$("[data-page]").forEach((el) => (el.onclick = () => page(el.dataset.page)));
async function status() {
  ready = (await (await fetch("/status")).json()).ready;
  $("#connection span").textContent = ready ? "API key loaded" : "Local mode";
  $("#connection").classList.toggle("ready", ready);
}
$("#connection").onclick = async () => {
  await status();
  modal(
    "Nebius Token Factory",
    `<p>${ready ? "Key detected. Use “Read with Nemotron” to run live inference." : "Local mode uses supplied example labels or your own transcription. To enable live reading, set <code>NEBIUS_API_KEY</code> in the project’s <code>.env</code> file."}</p>
  <p>Live mode sends a normalized chart to <strong>nvidia/Nemotron-3.5-Super-VL</strong> directly through Nebius. Calls may use credits. Only upload material you can share.</p>
  <a href="https://docs.tokenfactory.nebius.com/quickstart" target="_blank" rel="noreferrer">Token Factory setup guide ↗</a>`,
  );
};
$("#samples").onclick = () => {
  modal(
    "Try a sample",
    Object.entries(cases)
      .map(
        ([id, [name, desc]]) =>
          `<button class="option" data-case="${id}">${icon("bars", 24)}<span>${name}<small>${desc}</small></span></button>`,
      )
      .join(""),
  );
  $$("[data-case]").forEach(
    (el) => (el.onclick = () => run("example", el.dataset.case)),
  );
};
async function run(mode, input = source, labels) {
  dialog.close();
  $("#busy span").textContent =
    mode === "live"
      ? "Reading chart with Nemotron on Nebius…"
      : "Measuring bars…";
  $("#busy").hidden = false;
  const form = new FormData();
  form.set("mode", mode);
  if (typeof input === "string") form.set("sample", input);
  else form.set("chart", input);
  if (labels) form.set("labels", JSON.stringify(labels));
  try {
    const res = await fetch("/audit", {
      method: "POST",
      body: form,
      headers: { "X-BarProof": "1" },
    });
    if (res.status === 413)
      throw Error("Image is too large. Use a file under 8 MB.");
    const result = await res.json();
    if (!res.ok) throw Error(result.error || "Could not read this chart.");
    if (mode === "measure" || result.review) {
      edit(input, result, result.review);
      return;
    }
    source = input;
    data = result;
    page("inspect");
    render();
  } catch (e) {
    notify(e.message);
  } finally {
    $("#busy").hidden = true;
  }
}
$("#upload").onclick = () => $("#file").click();
$("#file").onchange = (e) => {
  upload(e.target.files[0]);
  e.target.value = "";
};
document.addEventListener("paste", (e) => {
  if (!dialog.open && e.clipboardData.files.length)
    upload(e.clipboardData.files[0]);
});
window.ondragover = (e) => e.preventDefault();
window.ondrop = (e) => {
  e.preventDefault();
  if (!dialog.open) upload(e.dataTransfer.files[0]);
};
async function upload(file) {
  if (!file || !$("#busy").hidden) return;
  if (file.size > 8388608) return notify("Choose a file under 8 MB.");
  if (!["image/png", "image/jpeg", "image/webp"].includes(file.type))
    return notify("Choose a PNG, JPEG or WebP.");
  await status();
  modal(
    "Inspect this chart",
    `<p>${esc(file.name)}</p><p>Use one series of 3–20 solid bars with printed values and a linear axis.</p>
  <button id="send" class="primary">${icon("scan")} Read with Nemotron</button>
  <p>${ready ? "Sends the chart and isolated label crops to Nebius Token Factory in up to two calls. Uses credits." : "Requires a Nebius API key. Select to see setup."}</p>
  <button id="measure">${icon("edit")} Enter values locally</button><p>Keep this image on your computer. BarProof detects bar lengths and you supply the labels.</p>`,
  );
  $("#send").onclick = () =>
    ready ? run("live", file) : $("#connection").click();
  $("#measure").onclick = () => run("measure", file);
}
$("#live").onclick = async () => {
  await status();
  if (!ready) return $("#connection").click();
  modal(
    "Run a live reading?",
    `<p>Send the current image to Nemotron 3.5 Super VL on Nebius Token Factory. Up to two calls use API credits and replace the transcript on success.</p><button id="consent" class="primary">Read chart</button>`,
  );
  $("#consent").onclick = () => run("live");
};
function edit(input, d, reason = "") {
  const r = d.reading || { marks: [] };
  const horiz = d.layout === "horizontal";
  modal(
    "Review labels",
    `<img alt="Source chart" src="${d.image}"><p>${esc(reason)} Found ${d.boxes.length} bars. Enter printed labels ${horiz ? "top to bottom" : "left to right"} using one unit.</p>
  <form id="labels"><label>Title<input name="title" maxlength="160" value="${esc(r.title || "Untitled chart")}"></label>
  <div class="row"><label>Baseline<input required type="number" min="0" step="any" name="base" value="${r.baseline ?? ""}"></label>
  <label>Unit<input name="unit" maxlength="40" value="${esc(r.unit)}" placeholder="e.g. %"></label></div>
  ${d.boxes.map((box, i) => `<div class="row"><label>Category ${i + 1}<input required maxlength="64" name="k${i}" value="${esc(r.marks[i]?.name ?? "Bar " + (i + 1))}"></label><label>Value · ${box[horiz ? 2 : 3]} px<input name="v${i}" type="number" min="0.000000001" max="1e15" step="any" required value="${r.marks[i]?.value ?? ""}"></label></div>`).join("")}
  <button class="primary">Recalculate</button></form>`,
  );
  $("#labels").onsubmit = (e) => {
    e.preventDefault();
    const values = Object.fromEntries(new FormData(e.target));
    run("manual", input, {
      title: values.title,
      unit: values.unit,
      baseline: +values.base,
      layout: d.layout,
      marks: d.boxes.map((_, i) => ({
        name: values["k" + i],
        value: +values["v" + i],
      })),
    });
  };
}
$("#edit").onclick = () => edit(source, data);
function money(v) {
  const unit = data.reading.unit,
    n = fmt(v);
  if (unit.startsWith("$")) return "$" + n + unit.slice(1);
  return n + (unit.length > 1 ? " " : "") + unit;
}
function download(blob, name) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
$("#export").onclick = () => {
  const { image, sheet, ...report } = data;
  download(
    new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }),
    "barproof-audit.json",
  );
};
function rebuild() {
  const c = document.createElement("canvas"),
    ctx = c.getContext("2d");
  const rows = data.rows,
    max = Math.max(...rows.map((r) => r.value));
  c.width = 1440;
  c.height = 220 + rows.length * 88;
  ctx.fillStyle = "white";
  ctx.fillRect(0, 0, c.width, c.height);
  function label(x, y, t, size, bold = false, align = "left", width = 1200) {
    ctx.fillStyle = "#182842";
    ctx.font = (bold ? "700 " : "500 ") + size + "px DM, sans-serif";
    ctx.textAlign = align;
    ctx.fillText(t, x, y, width);
  }
  label(46, 64, data.reading.title || "Rebuilt chart", 40, true);
  label(46, 116, "Zero baseline   /   Rebuilt from printed values", 26);
  rows.forEach((r, i) => {
    const y = 150 + 88 * i,
      w = (910 * r.value) / max;
    label(245, y + 36, r.name, 28, true, "right", 220);
    ctx.fillStyle = "#4163ee";
    ctx.fillRect(270, y, w, 52);
    label(290 + w, y + 36, money(r.value), 27, true, "left", 230);
  });
  ctx.fillStyle = "#96a3b7";
  ctx.fillRect(268, 134, 2, c.height - 208);
  label(268, c.height - 32, "0", 25, false, "center");
  return c;
}
function overlay() {
  const { width, height, boxes, rows, layout } = data,
    hor = layout === "horizontal";
  const stroke = Math.max(2, width / 380);
  const shapes = boxes
    .map(([x, y, w, h], i) => {
      const r = rows[i];
      if (!r.flag) return "";
      const p = hor ? x + w : y,
        q = hor ? x + r.expected : y + h - r.expected;
      const a = Math.min(p, q),
        b = Math.abs(p - q);
      const coords = hor ? [a, y, b, h] : [x, a, w, b];
      const line = hor
        ? [q, y - 10, q, y + h + 10]
        : [x - 14, q, x + w + 14, q];
      return `<rect x="${coords[0]}" y="${coords[1]}" width="${coords[2]}" height="${coords[3]}" fill="url(#stripes)" stroke="#ec6548" stroke-width="${stroke / 1.6}"/>
    <line x1="${line[0]}" y1="${line[1]}" x2="${line[2]}" y2="${line[3]}" stroke="#aa2a18" stroke-width="${stroke}" stroke-dasharray="9 5"/>`;
    })
    .join("");
  return `<svg aria-hidden="true" viewBox="0 0 ${width} ${height}"><defs><pattern id="stripes" width="13" height="13" patternUnits="userSpaceOnUse" patternTransform="rotate(40)"><rect width="13" height="13" fill="#ffebe3" fill-opacity=".96"/><rect width="3" height="13" fill="#f36d53"/></pattern></defs>${shapes}</svg>`;
}
function stage(expand = false) {
  const rebuilt = view === "rebuilt" ? rebuild() : null;
  const ratio = rebuilt
    ? rebuilt.width / rebuilt.height
    : data.width / data.height;
  return `<div class="stage" style="width:min(100%,${ratio * (expand ? innerHeight * 0.72 : 420)}px)"><img alt="${esc(data.reading.title)} · ${view}" src="${rebuilt ? rebuilt.toDataURL() : data.image}">${view === "overlay" ? overlay() : ""}</div>`;
}
function show(v) {
  view = v;
  $$("[data-view]").forEach((el) => {
    el.classList.toggle("active", el.dataset.view === v);
    el.setAttribute("aria-pressed", el.dataset.view === v);
  });
  $("#chart").innerHTML = stage();
  const flags = data.rows.some((r) => r.flag);
  $("#legend").innerHTML =
    v === "rebuilt"
      ? "Zero baseline · assumes the printed values are correct"
      : v === "overlay" && flags
        ? '<span class="key hatch">Length mismatch</span><span class="key line">Expected end</span>'
        : v === "original"
          ? "Source image"
          : data.truncated
            ? "Truncated axis · compare with Rebuilt"
            : "All bars within tolerance";
}
$$("[data-view]").forEach((el) => (el.onclick = () => show(el.dataset.view)));
$("#expand").onclick = () =>
  modal($("#filename").textContent, stage(true), true);
function render() {
  $("#filename").textContent =
    typeof source === "string" ? source + ".png" : source.name;
  show("overlay");
  const { rows, scale, reading, trace, truncated } = data;
  const flags = rows
    .filter((r) => r.flag)
    .sort((a, b) => Math.abs(b.error) - Math.abs(a.error));
  const f = flags[0],
    good = !f && !truncated,
    hor = data.layout === "horizontal";
  const change = f
    ? fmt(Math.abs(f.error)) +
      "% too " +
      (f.error < 0 ? "short" : hor ? "long" : "tall")
    : "";
  const headline = f
    ? f.name + " is " + change
    : truncated
      ? "The axis starts at " + money(reading.baseline)
      : "The bars match";
  const summary = f
    ? `The label reads <strong>${esc(money(f.value))}</strong>, but the bar looks like <strong>${esc(money(f.implied))}</strong> at the scale of the other bars.`
    : truncated
      ? "The lengths fit the printed scale. Starting above zero exaggerates differences. Look at the rebuilt view to compare."
      : "Every measured length agrees with the printed values within tolerance. Check the underlying data before publishing.";
  const best = (k) =>
    rows.filter((r) => r[k] === Math.max(...rows.map((x) => x[k])));
  const drawn = best("px"),
    printed = best("value");
  const rank =
    f && drawn.length === 1 && printed.length === 1 && drawn[0] !== printed[0]
      ? drawn[0].name +
        " looks largest. " +
        printed[0].name +
        " has the highest label."
      : "";
  const metrics = f
    ? [
        ["Measured " + (hor ? "width" : "height"), f.px + " px"],
        ["Expected " + (hor ? "width" : "height"), fmt(f.expected) + " px"],
        [
          "Difference",
          (f.error > 0 ? "+" : "") + fmt(f.px - f.expected) + " px",
        ],
      ]
    : [
        ["Bars checked", rows.length],
        ["Scale", fmt(scale) + " px / unit"],
        ["Baseline", money(reading.baseline)],
      ];
  $("#findings").innerHTML =
    `<span class="badge ${good ? "good" : ""}">${icon(good ? "ok" : "alert", 16)} ${good ? "Proportional" : f ? flags.length + " mismatch" + (flags.length === 1 ? "" : "es") : "Truncated baseline"}</span>
    <h2>${esc(headline)}</h2><p>${summary}${f && truncated ? " The baseline is also nonzero." : ""}</p>
    <div class="summary">${metrics.map(([k, v], i) => `<div class="row ${i === 2 && !good ? "total" : ""}">${k}<strong>${esc(v)}</strong></div>`).join("")}</div>
    ${rank ? `<p class="rank">${icon("bars")}<span>${esc(rank)}</span></p>` : ""}<div class="bottom"><button class="primary" id="save">${icon("download")}Download rebuilt chart</button><button id="copy">${icon("copy")}Copy review note</button></div>`;
  $("#save").onclick = () =>
    rebuild().toBlob((b) => download(b, "barproof-rebuilt.png"));
  $("#copy").onclick = async () => {
    const note = [
      reading.title,
      headline,
      rank,
      ...flags.map(
        (r) =>
          r.name +
          " — printed " +
          money(r.value) +
          ", measured " +
          r.px +
          " px, expected " +
          fmt(r.expected) +
          " px.",
      ),
      "Baseline " +
        reading.baseline +
        ". Scale " +
        fmt(scale) +
        " px per unit. Labels from " +
        trace.source +
        ". Verify against source data.",
    ].join("\n");
    try {
      await navigator.clipboard.writeText(note);
      notify("Review note copied");
    } catch {
      modal("Review note", "<p>" + esc(note) + "</p>");
    }
  };
  $("#count").textContent = rows.length + " bars";
  $("#rows").innerHTML = rows
    .map(
      (r) =>
        `<tr class="${r.flag ? "warn" : ""}"><td>${esc(r.name)}</td><td>${esc(money(r.value))}</td><td>${r.px} px</td><td>${fmt(r.expected)} px</td><td>${r.error > 0 ? "+" : ""}${fmt(r.error)}%</td><td><span>${icon(r.flag ? "alert" : "ok", 16)}${r.flag ? "Mismatch" : "Match"}</span></td></tr>`,
    )
    .join("");
  $("#provenance").textContent =
    trace.source +
    (trace.model
      ? " · " + trace.model + " · " + trace.ms + " ms"
      : " · No API call") +
    "  /  " +
    fmt(scale) +
    " px per unit";
}
async function initialize() {
  await status();
  await run("example", "revenue");
  const b = await (await fetch("/benchmark")).json();
  $("#score").innerHTML =
    b.passed + " / " + b.cases + " <small>synthetic cases passed</small>";
  $("#scores").innerHTML = Object.entries(b.groups)
    .map(
      ([k, g]) =>
        `<tr><td>${esc(k)}</td><td>${g.clean} / ${g.total / 2}</td><td>${g.distorted} / ${g.total / 2}</td><td>${g.abstained}</td></tr>`,
    )
    .join("");
}
initialize().catch(() =>
  notify("Cannot load the local server. Reload after starting BarProof."),
);

$("#blind").onclick = () => {
  const trace = data.trace;
  modal(
    "Isolated labels",
    `<img src="${data.sheet}" alt="Equal-sized crops at the ends of each bar"><p>These crops hide relative bar lengths. In live mode a second, separate Nemotron request reads just the numbers. A disagreement stops the verdict for human review.</p>
  <p><strong>${trace.blind ? "Two model readings agree" : "Preview only · no second reading"}</strong></p>
  ${trace.blind ? "<p>" + trace.blind.transcript.values.map(fmt).join(" · ") + "</p>" : ""}
  <button id="inspect-live" class="primary">Read with Nemotron</button>`,
  );
  $("#inspect-live").onclick = () => {
    dialog.close();
    $("#live").click();
  };
};
