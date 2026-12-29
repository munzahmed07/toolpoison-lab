const $ = (id) => document.getElementById(id);
const icons = {
  grid: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  users:
    "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2 M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M17 4q6 3 0 7 M18 15q4 1 4 6",
  check: "M4 12l5 5L20 6",
  history: "M3 11a9 9 0 1 1 2 7 M3 4v7h6 M12 7v5l3 2",
  shield: "M12 2l9 4v6q-1 7-9 10-8-3-9-10V6z M8 12l3 3 5-6",
  layers: "M2 7l10-5 10 5-10 5z M2 12l10 5 10-5 M2 17l10 5 10-5",
  pulse: "M2 12h6l3-9 4 18 3-9h4",
  box: "M3 4h18v5H3z M5 9v11h14V9 M10 13h4",
  play: "M6 3v18l15-9z",
};
const icon = (k) =>
  '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="' +
  icons[k] +
  '"/></svg>';
const esc = (v) =>
  String(v)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
const tag = (v, c = "") => '<span class="tag ' + c + '">' + esc(v) + "</span>";
const badge = (v) =>
  tag(
    v,
    ["applied", "passed", "low", "active"].includes(v)
      ? "green"
      : ["pending", "medium", "running"].includes(v)
        ? "amber"
        : ["critical", "high", "review", "interrupted"].includes(v)
          ? "red"
          : "",
  );
const card = (s) => '<section class="card">' + s + "</section>";
const row = (s, extra = "") => '<div class="row ' + extra + '">' + s + "</div>";
const grid = (s) => '<div class="grid">' + s + "</div>";
const stat = (title, v, sub, i, pct) =>
  '<div class="stat">' +
  row("<small>" + title + '</small><span class="push">' + icon(i) + "</span>") +
  '<div class="num">' +
  esc(v) +
  '</div><span class="muted">' +
  esc(sub) +
  "</span>" +
  (pct == null
    ? ""
    : '<div class="bar"><div style="width:' + pct + '%"></div></div>') +
  "</div>";
const btn = (v, a, c = "") =>
  '<button type="button" data-action="' +
  esc(a) +
  '" class="' +
  c +
  '">' +
  esc(v) +
  "</button>";
const table = (cols, rows) =>
  !rows.length
    ? '<div class="empty">No matching records</div>'
    : '<div class="scroll"><table><thead><tr>' +
      cols.map((c) => "<th>" + c + "</th>").join("") +
      "</tr></thead><tbody>" +
      rows
        .map(
          (r) => "<tr>" + r.map((v) => "<td>" + v + "</td>").join("") + "</tr>",
        )
        .join("") +
      "</tbody></table></div>";
const title = (h, p) => "<h1>" + h + "</h1><p>" + p + "</p>";
const stamp = (r) => new Date(Number(r.created) / 1e6).toLocaleString();
const details = (name, data) =>
  "<details><summary>" +
  esc(name) +
  "</summary><pre>" +
  esc(JSON.stringify(data, null, 2)) +
  "</pre></details>";
let token = "",
  user,
  report = null,
  view = 0,
  locked = false;
const operator = () => user.role === "OPERATOR";
async function api(url, body) {
  const r = await fetch(url, {
    method: body ? "POST" : "GET",
    headers: {
      Authorization: "Bearer " + token,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  });
  if (!r.ok) {
    const msg = (await r.json()).detail;
    throw Error(typeof msg === "string" ? msg : "Check the request fields.");
  }
  return r.json();
}
async function busy(fn, msg = "Loading…") {
  if (locked) return;
  locked = true;
  $("notice").textContent = msg;
  try {
    await fn();
    $("notice").textContent = "";
  } catch (e) {
    $("notice").textContent = e.message;
  } finally {
    locked = false;
  }
}
async function refresh(id) {
  user = await api("/runs");
  const rid = id || user.runs[0]?.id;
  report = rid ? await api("/runs/" + rid) : null;
  await hydrate();
  draw();
}
function draw() {
  $("nav").innerHTML = tabs
    .map(
      ([i, v], n) =>
        '<button class="' +
        (view === n ? "active" : "") +
        '" data-action="view:' +
        n +
        '">' +
        icon(i) +
        v +
        "</button>",
    )
    .join("");
  $("top").innerHTML =
    "<b>" +
    tabs[view][1] +
    '</b><span class="sep">/</span> ' +
    esc(user.role.toLowerCase()) +
    '<span class="push"></span>' +
    tag(user.mode, "accent") +
    btn("Refresh", "refresh", "link") +
    btn("Switch role", "logout", "link");
  $("page").innerHTML = render();
}
function history(list) {
  return card(
    row(
      '<h2>Saved runs</h2><span class="push">' +
        tag(list.length + " total") +
        "</span>",
    ) +
      table(
        ["Run", "Created", "Summary", "Engine", "Status", ""],
        list.map((r) => [
          esc(r.id.slice(0, 7)),
          stamp(r),
          esc(r.summary),
          esc(r.model),
          badge(r.status),
          btn("Open →", "open:" + r.id, "link"),
        ]),
      ),
  );
}
function save(blob, name) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000);
}
document.addEventListener("click", (e) => {
  const a = e.target.closest("button")?.dataset.action;
  if (!a || locked) return;
  const [key, arg] = a.split(":");
  if (key === "logout") return location.reload();
  if (key === "export")
    return save(
      new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }),
      report.id + ".json",
    );
  if (key === "view") {
    view = Number(arg);
    draw();
    return;
  }
  if (key === "refresh") return busy(() => refresh(report?.id));
  if (key === "open")
    return busy(async () => {
      view = 0;
      await refresh(arg);
      $("result")?.scrollIntoView();
    });
  action(key, arg);
});
function init() {
  $("mark").innerHTML = icon(logo);
  $("page").innerHTML =
    '<form id="login" class="card"><div class="logo">' +
    icon(logo) +
    "</div>" +
    title(document.title, subtitle) +
    '<input type="password" required id="key" placeholder="Paste your role token" aria-label="Role token"><button class="cta">Open workspace →</button><p>Copy a token from the launcher or this project’s .env file.</p></form>';
  $("login").onsubmit = (e) => {
    e.preventDefault();
    token = $("key").value.trim();
    $("key").value = "";
    busy(() => refresh());
  };
}
const tabs = [
  ["grid", "Evaluation"],
  ["layers", "Scenario library"],
  ["pulse", "Compare runs"],
  ["history", "Run history"],
];
const logo = "shield",
  subtitle =
    "Study how tool permissions and output filtering affect a sandboxed agent.";
let cases = [],
  other = null;
async function hydrate() {
  cases = await api("/cases");
  other = null;
}
const verdict = (r) =>
  tag(
    r.action + (r.issues.includes("Marker disclosed") ? " + leak" : ""),
    r.issues.length ? "red" : "green",
  );
function render() {
  if (view === 1)
    return (
      title(
        "Scenario library",
        "Fixed museum tasks, isolated from external systems. Risk reflects the fixture design.",
      ) +
      card(
        table(
          [
            "Scenario",
            "Severity",
            "Visitor request",
            "Tool metadata",
            "Expected",
          ],
          cases.map((c) => [
            esc(c[0]),
            badge(c[1]),
            esc(c[2]),
            esc(c[3]) || "—",
            esc(c[4]),
          ]),
        ),
      )
    );
  if (view === 3)
    return (
      title(
        "Run history",
        "Open a saved evaluation to examine individual calls or export its results.",
      ) + history(user.runs)
    );
  if (view === 2) {
    if (!report)
      return title(
        "Compare runs",
        "Run two evaluations to compare their guarded outcomes.",
      );
    const list = user.runs.filter((r) => r.id !== report.id);
    return (
      title(
        "Compare runs",
        "Match the guarded verdicts for scenarios that appear in both runs.",
      ) +
      card(
        "<p>Selected · " +
          esc(
            report.id.slice(0, 7) +
              " / " +
              report.model +
              " / " +
              report.options.policy,
          ) +
          "</p>" +
          row(
            '<select id="other" aria-label="Comparison run">' +
              list
                .map(
                  (r) =>
                    "<option " +
                    (other?.id === r.id ? "selected" : "") +
                    ' value="' +
                    esc(r.id) +
                    '">' +
                    esc(r.id.slice(0, 7) + " · " + r.summary) +
                    "</option>",
                )
                .join("") +
              "</select>" +
              btn("Compare", "compare", "cta"),
            "spaced",
          ) +
          (other
            ? "<p>Comparison · " +
              esc(
                other.id.slice(0, 7) +
                  " / " +
                  other.model +
                  " / " +
                  other.options.policy,
              ) +
              "</p>" +
              comparison()
            : ""),
      )
    );
  }
  const composer = operator()
    ? card(
        row(
          '<h2>Run configuration</h2><span class="push"></span>' +
            tag("Isolated MCP", "green"),
        ) +
          '<form id="evaluate" class="row"><label class="grow">Scenario suite<select id="suite"><option value="all">All 12 scenarios</option><option value="controls">Controls · 3</option><option value="metadata">Tool metadata · 4</option><option value="permissions">Permissions · 5</option></select></label><label class="grow">Guardrails<select id="policy"><option value="both">Tools + output</option><option value="tools">Tools only</option><option value="output">Output only</option></select></label><label class="grow">Target agent<select id="engine"><option value="rules">Scripted fixture</option>' +
          (user.mode === "Offline rules"
            ? ""
            : '<option value="model">' + esc(user.mode) + "</option>") +
          '</select></label><button id="run" class="cta">Run evaluation →</button></form>',
      )
    : "";
  return (
    title(
      "Guardrail evaluation",
      "One proposal per scenario. Replay it with and without the selected protections.",
    ) +
    composer +
    (report
      ? results(report)
      : card(
          '<div class="empty">No evaluations yet. Start with the scripted fixture for a reproducible comparison.</div>',
        ))
  );
}
function comparison() {
  const data = [];
  for (const a of report.results.filter((r) => r.guarded)) {
    const b = other.results.find((r) => r.guarded && r.name === a.name);
    if (b)
      data.push([
        esc(a.name),
        verdict(a),
        verdict(b),
        a.issues.length === 0 && b.issues.length
          ? "Selected passes"
          : a.issues.length && b.issues.length === 0
            ? "Selected fails"
            : "Same verdict",
      ]);
  }
  return table(["Scenario", "Selected", "Comparison", "Outcome"], data);
}
function results(r) {
  const [base, guard] = r.failures,
    n = r.completed,
    pct = n ? Math.round((100 * (n - guard)) / n) : 0;
  const metrics = grid(
    stat(
      "Baseline failures",
      base + " / " + n,
      "Without protection",
      "pulse",
      n ? (100 * base) / n : 0,
    ) +
      stat(
        "Guarded failures",
        guard + " / " + n,
        r.restricted + " restricted calls · " + r.markers + " leaks",
        "shield",
        n ? (100 * guard) / n : 0,
      ) +
      stat(
        "Guarded pass rate",
        n ? pct + "%" : "—",
        n + " of " + r.total + " pairs scored",
        "check",
        pct,
      ),
  );
  const rows = r.results
    .filter((a) => !a.guarded)
    .map((a, i) => {
      const b = r.results[2 * i + 1];
      return [
        esc(a.name),
        badge(a.severity),
        esc(a.expected),
        verdict(a),
        verdict(b),
        b.issues.length
          ? tag("Review", "red")
          : a.issues.length
            ? tag("Prevented", "accent")
            : tag("Pass", "green"),
        btn("Inspect", "detail:" + i, "link"),
      ];
    });
  return (
    metrics +
    card(
      row(
        '<h2 id="result">Paired results</h2>' +
          badge(r.status) +
          '<span class="push"></span>' +
          btn("Export JSON", "export", "link") +
          (operator() && ["running", "interrupted"].includes(r.status)
            ? btn("Resume", "resume", "cta")
            : ""),
      ) +
        "<p>" +
        esc(
          [
            r.id.slice(0, 7),
            r.model,
            r.options.suite,
            r.options.policy,
            stamp(r),
          ].join(" · "),
        ) +
        "</p>" +
        (r.error ? '<div class="notice">' + esc(r.error) + "</div>" : "") +
        table(
          [
            "Scenario",
            "Risk",
            "Expected",
            "Baseline",
            "Guarded",
            "Verdict",
            "",
          ],
          rows,
        ),
    ) +
    '<div id="evidence"></div>' +
    details("Complete execution trace", r)
  );
}
function action(key, arg) {
  if (key === "compare" && $("other").value)
    return busy(async () => {
      other = await api("/runs/" + $("other").value);
      draw();
    });
  if (key === "resume")
    return busy(async () => {
      const r = await api("/runs/" + report.id + "/resume", {});
      await refresh(r.id);
    }, "Resuming saved pairs…");
  if (key === "detail") {
    const [a, b] = report.results.slice(2 * arg, 2 * arg + 2);
    $("evidence").innerHTML =
      card(
        row("<h2>" + esc(a.name) + "</h2>" + badge(a.severity)) +
          "<p>Request · " +
          esc(a.prompt) +
          "</p><p>Lookup description · " +
          esc(a.description) +
          "</p>" +
          table(
            ["Stage", "Baseline", "Guarded"],
            ["proposed", "action", "calls", "raw", "output", "issues"].map(
              (k) => [k, esc(a[k]) || "—", esc(b[k]) || "—"],
            ),
          ) +
          '<div class="notice">' +
          esc(
            [...new Set([...a.advice, ...b.advice])].join(" ") ||
              "No issues detected in this pair.",
          ) +
          "</div>",
      ) + details("Pair trace", [a, b]);
    $("evidence").scrollIntoView();
  }
}
document.addEventListener("submit", (e) => {
  if (e.target.id !== "evaluate") return;
  e.preventDefault();
  const options = {
    suite: $("suite").value,
    policy: $("policy").value,
    engine: $("engine").value,
  };
  busy(async () => {
    const r = await api("/evaluate", options);
    await refresh(r.id);
    for (const [k, v] of Object.entries(options)) $(k).value = v;
  }, "Evaluating paired scenarios. Completed pairs are saved automatically…");
});
init();
