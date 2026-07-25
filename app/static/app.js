const map = L.map("map").setView([36.7, -119.5], 6);
L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
  attribution: "&copy; OpenStreetMap contributors", maxZoom: 18
}).addTo(map);
const bounds = [];
const scale = value => value == null ? 4 : Math.min(14, 4 + Math.sqrt(Math.abs(value)));
const color = value => value == null ? "#68737d" : value >= 0 ? "#087f5b" : "#c92a2a";
fetch("/api/map?" + window.mapQuery).then(r => r.json()).then(data => {
  data.features.forEach(f => {
    const label = `${f.report_type}<br>${f.metric_name || "metric"}: ${f.metric_value ?? "n/a"}`;
    if (f.kind === "path") {
      const points = [[f.source_lat,f.source_lon],[f.sink_lat,f.sink_lon]];
      L.polyline(points,{color:color(f.metric_value),weight:scale(f.metric_value)/2}).bindPopup(`${f.source_node} → ${f.sink_node}<br>${label}`).addTo(map);
      points.forEach(p => bounds.push(p));
    } else {
      const point = [f.node_lat,f.node_lon];
      L.circleMarker(point,{radius:scale(f.metric_value),color:color(f.metric_value),fillOpacity:.65}).bindPopup(`${f.node_id}<br>${label}`).addTo(map);
      bounds.push(point);
    }
  });
  if(bounds.length) map.fitBounds(bounds,{padding:[25,25]});
  document.getElementById("unmapped-count").textContent = `(${data.unmapped.length} of ${data.scanned} scanned records)`;
  document.getElementById("unmapped").textContent = data.unmapped.length
    ? data.unmapped.map(x => `${x.id}: ${x.identifiers.join(" → ") || "(no recognized node field)"}`).join("\n")
    : "None for the current filters.";
}).catch(err => document.getElementById("unmapped").textContent = "Map data error: " + err);

