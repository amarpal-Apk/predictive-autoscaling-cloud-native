"use strict";

const POLL_MS = 5000;
const HISTORY_MS = 10 * 60 * 1000;
const MAX_POINTS = 150;
const $ = id => document.getElementById(id);
const numeric = value => typeof value === "number" && Number.isFinite(value);
const number = (value, digits = 0) => numeric(value) ? value.toFixed(digits) : "—";
const label = value => typeof value === "string" ? value.replaceAll("_", " ") : "—";
const clock = new Intl.DateTimeFormat("en-GB", {
  hour: "2-digit", minute: "2-digit", second: "2-digit", timeZone: "UTC"
});
const time = value => Number.isFinite(Date.parse(value)) ? clock.format(Date.parse(value)) : "—";
const history = {actual: new Map(), predicted: new Map(), replicas: new Map()};
const colors = {actual: "#126b85", predicted: "#7045bf", ready: "#008162"};
let windowMinutes = 5;
let displayedHorizon = 0;

function remember(series, timestamp, value) {
  const at = Date.parse(timestamp);
  if (Number.isFinite(at)) series.set(at, value);
}

function trim(now) {
  for (const series of Object.values(history)) {
    const keys = Array.from(series.keys()).sort((a, b) => a - b);
    const excess = keys.length - MAX_POINTS;
    keys.forEach((key, index) => {
      if (key < now - HISTORY_MS || index < excess) series.delete(key);
    });
  }
}

function badge(id, text, tone = "") {
  const node = $(id);
  node.className = `badge ${tone}`;
  node.textContent = text;
}

function renderPods(pods) {
  const list = $("pods");
  list.replaceChildren();
  const available = Array.isArray(pods);
  $("pods-empty").hidden = available && pods.length > 0;
  $("pods-empty").textContent = available ? "No Order Service pods found" : "Pod telemetry unavailable";
  const running = available ? pods.filter(pod => pod.state === "running").length : 0;
  if (available && pods.length) {
    badge("order-health", running === pods.length ? "All pods ready"
      : running ? "Partially ready" : "No ready pods",
    running === pods.length ? "good" : running ? "pending" : "bad");
  } else {
    badge("order-health", available ? "No pods" : "Unavailable");
  }
  const states = {
    running: ["Running", "good"], starting: ["Starting", "pending"],
    unavailable: ["Unavailable", "bad"]
  };
  for (const pod of available ? pods : []) {
    const item = document.createElement("li");
    const name = document.createElement("code");
    name.textContent = pod.name;
    const state = document.createElement("span");
    const [text, tone] = states[pod.state] || states.unavailable;
    state.className = `badge ${tone}`;
    state.textContent = text;
    const detail = document.createElement("small");
    detail.textContent = pod.detail;
    item.dataset.podState = pod.state;
    item.append(name, state, detail);
    list.append(item);
  }
}

function transition(event) {
  return `${number(event.previous_replicas)} → ${number(event.desired_replicas)}`;
}

function renderEvents(scaling, dashboard) {
  const controller = (scaling.events || []).map(event => ({...event, source: "Predictor"}));
  const events = [...controller, ...(dashboard.hpa_events || [])].sort(
    (a, b) => Date.parse(b.timestamp) - Date.parse(a.timestamp)
  );
  // In reactive mode show the last observed HPA action ahead of the observer's
  // repeated "HPA active" decisions.
  const event = (scaling.operating_mode === "REACTIVE" && events.find(item => item.source === "HPA"))
    || events[0];
  $("decision-result").textContent = event ? `${transition(event)} · ${label(event.result)}` : "—";
  $("decision-time").textContent = event ? `${time(event.timestamp)} UTC` : "";
  $("decision-reason").textContent = event
    ? `${event.source} · ${label(event.reason)}`
    : numeric(scaling.current_replicas) ? label(scaling.reason) : "Scaling telemetry unavailable";

  const table = $("events");
  table.replaceChildren();
  for (const item of events.slice(0, 12)) {
    const row = table.insertRow();
    for (const value of [time(item.timestamp), transition(item), `${item.source} · ${label(item.reason)}`, label(item.result)]) {
      row.insertCell().textContent = value;
    }
  }
  if (!events.length) {
    const cell = table.insertRow().insertCell();
    cell.colSpan = 4;
    cell.textContent = "No scaling events reported";
  }
}

function renderStatus(status) {
  const scaling = status.scaling || {};
  const dashboard = status.dashboard || {};
  $("current-rate").textContent = number(status.current_request_rate_rps, 1);
  $("predicted-rate").textContent = number(status.predicted_request_rate_rps, 1);
  $("horizon").textContent = numeric(status.prediction_horizon_seconds)
    ? `${status.prediction_horizon_seconds}-second horizon` : "Forecast horizon —";
  $("latency").textContent = number(status.p95_latency_ms, 1);
  $("cpu").textContent = number(numeric(status.cpu_cores_used) ? status.cpu_cores_used * 100 : null, 1);
  $("memory").textContent = number(status.jvm_memory_mb, 1);
  for (const field of ["current", "ready", "desired"]) {
    $(`${field}-replicas`).textContent = number(scaling[`${field}_replicas`]);
  }
  badge("health", status.healthy === true ? "Healthy" : status.healthy === false ? "Degraded" : "Unavailable",
    status.healthy === true ? "good" : status.healthy === false ? "bad" : "");
  badge("model", status.model_version
    ? status.prediction_available ? "Available" : "Loaded · no forecast"
    : status.status === "invalid_model" ? "Model unavailable" : "Unavailable",
  status.prediction_available ? "good" : status.model_version ? "pending" : "");
  const age = status.metrics_age_seconds;
  badge("freshness", status.metrics_fresh === true ? (numeric(age) ? `Fresh · ${age.toFixed(1)} s` : "Fresh")
    : numeric(age) ? `Stale · ${age.toFixed(1)} s` : "Unavailable", status.metrics_fresh === true ? "good" : "");
  badge("mode", ["FIXED", "REACTIVE", "PREDICTIVE"].includes(scaling.operating_mode)
    ? scaling.operating_mode : "Unavailable", "mode");
  renderPods(dashboard.pods);
  renderEvents(scaling, dashboard);
}

function svgNode(tag, attrs, content) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  if (content !== undefined) node.textContent = content;
  return node;
}

function draw(id, series, now, maximum, step) {
  const svg = $(`${id}-chart`);
  const start = now - windowMinutes * 60_000;
  const end = now + (id === "workload" ? displayedHorizon * 1000 : 0);
  const width = Math.max(230, svg.clientWidth);
  const height = 218;
  const left = 33, right = width - 12, top = 10, bottom = height - 27;
  const x = at => left + (at - start) / Math.max(1, end - start) * (right - left);
  const y = value => bottom - value / maximum * (bottom - top);
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.replaceChildren();
  const ticks = id === "replica" ? Math.min(maximum, 4) : 4;
  for (let tick = 0; tick <= ticks; tick++) {
    const value = maximum * tick / ticks;
    const position = y(value);
    svg.append(svgNode("line", {x1: left, x2: right, y1: position, y2: position, stroke: "#e2e7f0"}),
      svgNode("text", {x: left - 5, y: position + 4, "text-anchor": "end"}, number(value)));
  }
  for (let tick = 0; tick <= 3; tick++) {
    const at = start + (end - start) * tick / 3;
    svg.append(svgNode("text", {
      x: x(at), y: height - 6, "text-anchor": ["start", "middle", "middle", "end"][tick]
    }, clock.format(at)));
  }
  if (id === "workload" && end > now) {
    svg.append(svgNode("line", {
      x1: x(now), x2: x(now), y1: top, y2: bottom, stroke: "#8694a9", "stroke-dasharray": "3 4"
    }));
  }
  let total = 0;
  for (const {points, color, key, dashed} of series) {
    delete svg.dataset[`${key}Count`];
    delete svg.dataset[`${key}Latest`];
    const values = Array.from(points.entries()).filter(([at]) => at >= start && at <= end)
      .sort(([a], [b]) => a - b);
    const path = [];
    let previous;
    const dots = [];
    for (const [at, value] of values) {
      if (!numeric(value)) { previous = undefined; continue; }
      const connect = previous && at - previous[0] <= (step ? 16_000 : 8_000);
      if (connect && step) path.push(`L${x(at)} ${y(previous[1])}`);
      path.push(`${connect ? "L" : "M"}${x(at)} ${y(value)}`);
      if (!connect) dots.push([at, value]);
      previous = [at, value];
      total++;
    }
    if (!path.length) continue;
    svg.append(svgNode("path", {
      d: path.join(" "), fill: "none", stroke: color, "stroke-width": 2.4,
      "stroke-linejoin": "round", "stroke-dasharray": dashed ? "6 4" : "none"
    }));
    for (const [at, value] of dots) {
      svg.append(svgNode("circle", {cx: x(at), cy: y(value), r: 2.5, fill: color}));
    }
    const measured = values.filter(([, value]) => numeric(value));
    svg.dataset[`${key}Count`] = measured.length;
    svg.dataset[`${key}Latest`] = measured.at(-1)?.[0] ?? "";
  }
  $(`${id}-empty`).hidden = total > 0;
}

function charts(now = Date.now()) {
  trim(now);
  const replicaField = field => new Map(Array.from(history.replicas, ([at, point]) => [at, point[field]]));
  const replicaSeries = [
    {key: "current", points: replicaField("current"), color: colors.actual},
    {key: "ready", points: replicaField("ready"), color: colors.ready},
    {key: "desired", points: replicaField("desired"), color: colors.predicted, dashed: true}
  ];
  const start = now - windowMinutes * 60_000;
  const recent = series => Array.from(series, ([at, value]) => at >= start && numeric(value) ? value : 0);
  const rpsMax = Math.max(4, ...recent(history.actual), ...recent(history.predicted));
  const tickSize = Math.max(1, Math.ceil(rpsMax / 4));
  draw("workload", [
    {key: "actual", points: history.actual, color: colors.actual},
    {key: "forecast", points: history.predicted, color: colors.predicted, dashed: true}
  ], now, tickSize * 4, false);
  draw("replica", replicaSeries, now, Math.max(2, ...replicaSeries.flatMap(line => recent(line.points))), true);
}

let chartRefresh;
const observer = new ResizeObserver(() => {
  cancelAnimationFrame(chartRefresh);
  chartRefresh = requestAnimationFrame(() => charts());
});
observer.observe($("workload-chart"));
observer.observe($("replica-chart"));

for (const button of document.querySelectorAll("[data-minutes]")) {
  button.addEventListener("click", () => {
    windowMinutes = Number(button.dataset.minutes);
    for (const option of document.querySelectorAll("[data-minutes]")) {
      option.setAttribute("aria-pressed", String(option === button));
    }
    charts();
  });
}

async function refresh() {
  const started = performance.now();
  try {
    const response = await fetch("/status", {cache: "no-store", signal: AbortSignal.timeout(3500)});
    if (!response.ok) throw new Error("Status unavailable");
    const status = await response.json();
    const scaling = status.scaling || {};
    renderStatus(status);
    displayedHorizon = Math.max(displayedHorizon, Number(status.prediction_horizon_seconds) || 0);
    if (status.metrics_fresh && numeric(status.current_request_rate_rps)) {
      remember(history.actual, status.sample_timestamp, status.current_request_rate_rps);
    }
    if (status.prediction_available && numeric(status.predicted_request_rate_rps)) {
      remember(history.predicted, status.target_forecast_timestamp, status.predicted_request_rate_rps);
    }
    remember(history.replicas, scaling.observed_at, {
      current: scaling.current_replicas, ready: scaling.ready_replicas, desired: scaling.desired_replicas
    });
    $("connection").className = "badge good";
    $("connection-text").textContent = "Connected";
    $("updated").textContent = `Status received ${clock.format(Date.now())} UTC`;
  } catch {
    renderStatus({});
    $("connection").className = "badge bad";
    $("connection-text").textContent = "Disconnected";
    $("updated").textContent = "Waiting to reconnect";
  } finally {
    charts();
    setTimeout(refresh, Math.max(0, POLL_MS - (performance.now() - started)));
  }
}

refresh();
