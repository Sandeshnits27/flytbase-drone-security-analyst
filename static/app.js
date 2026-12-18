let dashboardData = null;

async function loadDashboard() {
  const response = await fetch("/api/dashboard");
  dashboardData = await response.json();
  renderDashboard(dashboardData);
}

function renderDashboard(data) {
  document.getElementById("summaryText").textContent = data.summary;
  document.getElementById("frameCount").textContent = data.frames.length;
  const objects = new Set(data.frames.flatMap(f => f.objects.split(",").filter(Boolean)));
  document.getElementById("objectCount").textContent = objects.size;
  document.getElementById("alertCount").textContent = data.alerts.filter(a => !a.acknowledged).length;
  document.getElementById("locationCount").textContent = new Set(data.frames.map(f => f.location)).size;
  const critical = data.alerts.some(a => a.severity === "critical" && !a.acknowledged);
  document.getElementById("alertSeverity").textContent = critical ? "Critical safety alert" : "No critical alerts";

  document.getElementById("eventList").innerHTML = data.events
    .filter(e => e.event_type === "vehicle" || e.event_type === "observation")
    .slice(-7).reverse().map(e =>
      `<div class="event"><time>${e.timestamp}</time><div><strong>${e.location}</strong><p>${e.summary}</p></div></div>`
    ).join("");

  document.getElementById("alertList").innerHTML = data.alerts.length
    ? data.alerts.slice().reverse().map(alertTemplate).join("")
    : `<div class="alert-item info"><strong>No active alerts</strong><p>The monitored property is clear.</p></div>`;
  document.getElementById("allAlertList").innerHTML = data.alerts.length
    ? data.alerts.slice().reverse().map(alertTemplate).join("")
    : `<div class="alert-item info"><strong>No alerts</strong><p>No rule was triggered.</p></div>`;

  document.getElementById("frameTable").innerHTML = data.frames.map(frame =>
    `<tr><td>#${frame.frame}</td><td>${frame.timestamp}</td><td>${frame.location}</td><td>${frame.description}</td>
     <td>${frame.objects.split(",").filter(Boolean).map(o => `<span class="object-chip">${o}</span>`).join("")}</td></tr>`
  ).join("");
}

function alertTemplate(alert) {
  return `<div class="alert-item ${alert.severity}">
    <strong>${alert.message}</strong><p>${alert.timestamp} · ${alert.location} · ${alert.severity} severity</p>
    ${alert.acknowledged ? "<span class=\"ack\">Acknowledged</span>" : `<button class="ack" onclick="acknowledge(${alert.id})">Acknowledge</button>`}
  </div>`;
}

async function acknowledge(id) {
  await fetch(`/api/alerts/${id}/acknowledge`, { method: "POST" });
  await loadDashboard();
}

document.querySelectorAll(".nav-item").forEach(button => button.addEventListener("click", () => {
  document.querySelectorAll(".nav-item").forEach(b => b.classList.remove("active"));
  document.querySelectorAll(".tab").forEach(t => t.classList.remove("active"));
  button.classList.add("active");
  document.getElementById(button.dataset.tab).classList.add("active");
}));

document.getElementById("resetBtn").addEventListener("click", async () => {
  await fetch("/api/analyze", { method: "POST", headers: {"Content-Type":"application/json"}, body:"{}" });
  await loadDashboard();
});

document.getElementById("searchBtn").addEventListener("click", searchFrames);
document.getElementById("searchInput").addEventListener("keydown", e => { if (e.key === "Enter") searchFrames(); });

async function searchFrames() {
  const q = document.getElementById("searchInput").value;
  const start = document.getElementById("startTime").value;
  const end = document.getElementById("endTime").value;
  const params = new URLSearchParams({ q, ...(start && {start}), ...(end && {end}) });
  const response = await fetch("/api/query?" + params);
  const data = await response.json();
  document.getElementById("frameTable").innerHTML = data.frames.length
    ? data.frames.map(frame =>
      `<tr><td>#${frame.frame}</td><td>${frame.timestamp}</td><td>${frame.location}</td><td>${frame.description}</td>
       <td>${frame.objects.split(",").filter(Boolean).map(o => `<span class="object-chip">${o}</span>`).join("")}</td></tr>`
    ).join("")
    : `<tr><td colspan="5">No frames match this query.</td></tr>`;
}

async function askAgent(question) {
  const messages = document.getElementById("chatMessages");
  const user = document.createElement("div");
  user.className = "message user"; user.textContent = question; messages.appendChild(user);
  const response = await fetch("/api/ask", { method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify({question}) });
  const data = await response.json();
  const agent = document.createElement("div");
  agent.className = "message agent"; agent.textContent = data.answer; messages.appendChild(agent);
  messages.scrollTop = messages.scrollHeight;
}

document.getElementById("chatForm").addEventListener("submit", event => {
  event.preventDefault();
  const input = document.getElementById("chatInput");
  if (input.value.trim()) { askAgent(input.value.trim()); input.value = ""; }
});
document.querySelectorAll("[data-question]").forEach(button => button.addEventListener("click", () => askAgent(button.dataset.question)));

document.getElementById("speakSummary").addEventListener("click", () => {
  if ("speechSynthesis" in window) {
    speechSynthesis.cancel();
    speechSynthesis.speak(new SpeechSynthesisUtterance(document.getElementById("summaryText").textContent));
  }
});

loadDashboard();
