const map = L.map("persistent-map").setView([36.7, -119.5], 6);
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  attribution: "&copy; OpenStreetMap contributors", maxZoom: 18
}).addTo(map);

const bounds = [];
let reviewRows = [];
const metricColor = value => value == null ? "#68737d" : value >= 0 ? "#087f5b" : "#c92a2a";
const metricScale = value => value == null ? 5 : Math.min(16, 5 + Math.sqrt(Math.abs(value)));
const confidence = value => value == null ? "n/a" : `${Math.round(value * 100)}%`;
const safe = value => String(value ?? "—").replace(/[&<>"']/g, char => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;"
}[char]));

function popupFor(feature, endpoint) {
  return `<strong>${safe(endpoint.original)}</strong><br>
    Resolved: <span class="mono">${safe(endpoint.matched)}</span><br>
    Match: ${safe(endpoint.method)} · ${confidence(endpoint.confidence)}<br>
    Report: ${safe(feature.report_type)}<br>
    ${safe(feature.metric_name || "Metric")}: ${safe(feature.metric_value ?? "n/a")}<br>
    Interval: ${safe(feature.interval_start)}`;
}

function renderReview(filter = "all") {
  const rows = filter === "all" ? reviewRows : reviewRows.filter(row => row.status === filter);
  const target = document.getElementById("review-list");
  target.innerHTML = rows.length ? rows.slice(0, 500).map(row =>
    `<div class="review-row"><span class="mapping ${row.status === "ambiguous" ? "ambiguous-status" : "unmapped-status"}">${safe(row.status)}</span>
    <div><strong class="mono">${safe(row.identifier)}</strong><small>${safe(row.method)} · record ${safe(row.record_id)}</small></div></div>`
  ).join("") : `<p class="hint">No ${filter === "all" ? "unresolved" : filter} identifiers for these filters.</p>`;
}

fetch("/api/mapping-map?" + window.mapQuery).then(response => {
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}).then(data => {
  data.features.forEach(feature => {
    if (feature.kind === "path") {
      const points = [[feature.source_lat, feature.source_lon], [feature.sink_lat, feature.sink_lon]];
      const layer = L.polyline(points, {
        color: metricColor(feature.metric_value), weight: metricScale(feature.metric_value) / 2,
        opacity: .72
      });
      layer.bindPopup(`<strong>${safe(feature.source_node)} → ${safe(feature.sink_node)}</strong><hr>
        Source:<br>${popupFor(feature, {original:feature.source_node,matched:feature.source_matched,method:feature.source_method,confidence:feature.source_confidence})}<hr>
        Sink:<br>${popupFor(feature, {original:feature.sink_node,matched:feature.sink_matched,method:feature.sink_method,confidence:feature.sink_confidence})}`);
      layer.addTo(map);
      points.forEach(point => bounds.push(point));
    } else {
      const point = [feature.node_lat, feature.node_lon];
      L.circleMarker(point, {
        radius: metricScale(feature.metric_value), color: metricColor(feature.metric_value),
        weight: 2, fillOpacity: .66
      }).bindPopup(popupFor(feature, {
        original: feature.node_id, matched: feature.node_matched,
        method: feature.node_method, confidence: feature.node_confidence
      })).addTo(map);
      bounds.push(point);
    }
  });
  if (bounds.length) map.fitBounds(bounds, {padding:[24,24], maxZoom:11});
  document.getElementById("mapped-records").textContent = data.counts.mapped_records.toLocaleString();
  document.getElementById("ambiguous-records").textContent = data.counts.ambiguous_records.toLocaleString();
  document.getElementById("unmatched-records").textContent = data.counts.unmatched_records.toLocaleString();
  document.getElementById("scanned-records").textContent = `${data.scanned.toLocaleString()} filtered records scanned · match run #${data.run_id ?? "none"}`;
  reviewRows = data.review;
  renderReview();
}).catch(error => {
  document.getElementById("review-list").textContent = "Map data error: " + error.message;
});

document.querySelectorAll("[data-review]").forEach(button => button.addEventListener("click", () => {
  document.querySelectorAll("[data-review]").forEach(item => item.classList.remove("active"));
  button.classList.add("active");
  renderReview(button.dataset.review);
}));
