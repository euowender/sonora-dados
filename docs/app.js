"use strict";

/* sonora-dados — player de sonificação com piano-roll e síntese WebAudio */

const NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
const midiName = (m) => NOTE_NAMES[m % 12] + (Math.floor(m / 12) - 1);
const fmtTime = (s) => {
  s = Math.max(0, Math.floor(s));
  return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
};
const fmtVal = (v) => Number(v).toLocaleString("pt-BR", { maximumFractionDigits: 1 });

let DATA = null;
let points = [];
let total = 0;
let minMidi = 60, maxMidi = 84;

/* estado de reprodução */
let ctx = null, master = null;
let playing = false;
let speed = 1;
let startCtxTime = 0, startIndex = 0;
let nextToSchedule = 0;
let schedTimer = null, rafId = null;
let activeSources = [];
let currentIndex = -1;      // nota sob o cursor
let highlightAnomalies = true;
let finished = false;

const $ = (id) => document.getElementById(id);
const canvas = $("roll");
const g = canvas.getContext("2d");

const noteDur = () => DATA.meta.note_seconds / speed;
const totalSeconds = () => total * noteDur();

function ensureCtx() {
  if (ctx) { if (ctx.state === "suspended") ctx.resume(); return; }
  ctx = new (window.AudioContext || window.webkitAudioContext)();
  master = ctx.createGain();
  master.gain.value = 0.9;
  const comp = ctx.createDynamicsCompressor();
  master.connect(comp); comp.connect(ctx.destination);
}

function scheduleNote(index, when) {
  const p = points[index];
  const dur = noteDur();
  const osc = ctx.createOscillator();
  osc.type = "triangle";
  osc.frequency.value = p.freq;
  const gain = ctx.createGain();
  gain.gain.setValueAtTime(0.0001, when);
  gain.gain.exponentialRampToValueAtTime(0.26, when + 0.012);
  gain.gain.exponentialRampToValueAtTime(0.0001, when + dur * 0.98);
  osc.connect(gain); gain.connect(master);
  osc.start(when); osc.stop(when + dur);
  activeSources.push(osc);
  if (p.anomaly) {
    // segunda voz dissonante: trítono acima, mais suave
    const osc2 = ctx.createOscillator();
    osc2.type = "sine";
    osc2.frequency.value = p.freq * Math.pow(2, 6 / 12);
    const g2 = ctx.createGain();
    g2.gain.setValueAtTime(0.0001, when);
    g2.gain.exponentialRampToValueAtTime(0.11, when + 0.012);
    g2.gain.exponentialRampToValueAtTime(0.0001, when + dur * 0.98);
    osc2.connect(g2); g2.connect(master);
    osc2.start(when); osc2.stop(when + dur);
    activeSources.push(osc2);
  }
}

function scheduleAhead() {
  while (nextToSchedule < total) {
    const when = startCtxTime + (nextToSchedule - startIndex) * noteDur();
    if (when > ctx.currentTime + 0.35) break;
    scheduleNote(nextToSchedule, Math.max(when, ctx.currentTime + 0.01));
    nextToSchedule++;
  }
  activeSources = activeSources.filter((s) => {
    try { return s.playbackState !== 3; } catch (e) { return true; }
  });
}

function stopScheduled() {
  activeSources.forEach((s) => { try { s.stop(); } catch (e) {} });
  activeSources = [];
  if (schedTimer) { clearInterval(schedTimer); schedTimer = null; }
}

function playPosition() {
  if (!playing) return currentIndex < 0 ? 0 : currentIndex;
  return startIndex + (ctx.currentTime - startCtxTime) / noteDur();
}

function play(fromIndex) {
  ensureCtx();
  stopScheduled();
  startIndex = Math.max(0, Math.min(fromIndex, total - 1));
  startCtxTime = ctx.currentTime + 0.07;
  nextToSchedule = startIndex;
  playing = true;
  finished = false;
  schedTimer = setInterval(scheduleAhead, 80);
  scheduleAhead();
  updatePlayUI();
  cancelAnimationFrame(rafId);
  rafId = requestAnimationFrame(tick);
}

function pause() {
  currentIndex = Math.min(total - 1, Math.floor(playPosition()));
  playing = false;
  stopScheduled();
  updatePlayUI();
  draw();
  updateReadout(currentIndex);
}

function seek(index, autoplay) {
  index = Math.max(0, Math.min(index, total - 1));
  if (playing || autoplay) { play(index); return; }
  currentIndex = index;
  finished = false;
  draw();
  updateReadout(index);
  // prévia sonora da nota clicada (só se o contexto já existe — evita blip na carga)
  if (ctx) scheduleNote(index, ctx.currentTime + 0.03);
}

function tick() {
  if (!playing) return;
  const pos = playPosition();
  if (pos >= total) {
    playing = false;
    finished = true;
    stopScheduled();
    currentIndex = total - 1;
    updatePlayUI();
    draw();
    updateReadout(currentIndex);
    return;
  }
  const idx = Math.floor(pos);
  if (idx !== currentIndex) {
    currentIndex = idx;
    updateReadout(idx);
  }
  draw(pos);
  rafId = requestAnimationFrame(tick);
}

function updatePlayUI() {
  $("playIcon").toggleAttribute("hidden", playing);
  $("pauseIcon").toggleAttribute("hidden", !playing);
  $("playBtn").classList.toggle("playing", playing);
  $("liveBadge").toggleAttribute("hidden", !playing);
}

/* ---------------- piano-roll ---------------- */

function resizeCanvas() {
  const rect = canvas.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.round(rect.width * dpr);
  canvas.height = Math.round(rect.height * dpr);
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  draw();
}

const PAD_L = 44, PAD_R = 10, PAD_T = 10, PAD_B = 26;

function geometry() {
  const rect = canvas.getBoundingClientRect();
  const W = rect.width, H = rect.height;
  const rows = maxMidi - minMidi + 3; // margem de 1 semitom em cima/baixo
  return {
    W, H,
    plotW: W - PAD_L - PAD_R,
    plotH: H - PAD_T - PAD_B,
    rowH: (H - PAD_T - PAD_B) / rows,
    colW: (W - PAD_L - PAD_R) / total,
    topMidi: maxMidi + 1,
  };
}
const xFor = (geo, i) => PAD_L + i * geo.colW;
const yFor = (geo, midi) => PAD_T + (geo.topMidi - midi) * geo.rowH;

function roundRect(x, y, w, h, r) {
  r = Math.min(r, w / 2, h / 2);
  g.beginPath();
  g.moveTo(x + r, y);
  g.arcTo(x + w, y, x + w, y + h, r);
  g.arcTo(x + w, y + h, x, y + h, r);
  g.arcTo(x, y + h, x, y, r);
  g.arcTo(x, y, x + w, y, r);
  g.closePath();
}

function draw(posOverride) {
  if (!DATA) return;
  const geo = geometry();
  const pos = posOverride !== undefined ? posOverride : (playing ? playPosition() : currentIndex);
  g.clearRect(0, 0, geo.W, geo.H);

  // fundo das oitavas (C) alternado
  for (let m = minMidi - 1; m <= maxMidi + 1; m++) {
    const y = yFor(geo, m);
    if (m % 12 === 0) {
      g.fillStyle = "rgba(245,165,36,0.05)";
      g.fillRect(PAD_L, y, geo.plotW, geo.rowH);
      g.fillStyle = "#8a755a";
      g.font = "600 10px ui-monospace, monospace";
      g.textAlign = "right";
      g.fillText(midiName(m), PAD_L - 7, y + geo.rowH / 2 + 3);
    }
    g.strokeStyle = m % 12 === 0 ? "rgba(244,236,221,0.10)" : "rgba(244,236,221,0.045)";
    g.beginPath(); g.moveTo(PAD_L, y); g.lineTo(PAD_L + geo.plotW, y); g.stroke();
  }
  // linhas verticais a cada 30 dias + rótulos
  g.font = "10px ui-monospace, monospace";
  for (let d = 0; d <= total; d += 30) {
    const x = xFor(geo, d);
    g.strokeStyle = "rgba(244,236,221,0.07)";
    g.beginPath(); g.moveTo(x, PAD_T); g.lineTo(x, PAD_T + geo.plotH); g.stroke();
    g.fillStyle = "#7d6f5c";
    g.textAlign = "center";
    g.fillText("dia " + (d + 1), x + geo.colW * 15 > PAD_L + geo.plotW ? x - 12 : x + 14, geo.H - 8);
  }

  // notas
  const noteW = Math.max(2, geo.colW - 1);
  const noteH = Math.max(5, geo.rowH - 2);
  points.forEach((p, i) => {
    const x = xFor(geo, i);
    const y = yFor(geo, p.midi) + (geo.rowH - noteH) / 2;
    const played = pos >= 0 && i < Math.floor(pos);
    const isCurrent = i === Math.floor(pos) && pos >= 0;
    g.save();
    if (p.anomaly && highlightAnomalies) {
      g.shadowColor = "rgba(255,92,71,0.85)";
      g.shadowBlur = isCurrent ? 18 : 10;
      g.fillStyle = isCurrent ? "#ff7a63" : "#ff5c47";
    } else if (p.anomaly) {
      g.fillStyle = "#c96a4a";
    } else {
      g.fillStyle = isCurrent ? "#ffc65c" : "#f5a524";
    }
    g.globalAlpha = played ? 0.45 : 1;
    roundRect(x, y, noteW, noteH, 2.5);
    g.fill();
    g.restore();
    if (isCurrent) {
      g.strokeStyle = "#fff3d6";
      g.lineWidth = 1.6;
      roundRect(x - 1, y - 1.5, noteW + 2, noteH + 3, 3.5);
      g.stroke();
    }
  });

  // cursor (playhead)
  if (pos >= 0) {
    const cx = xFor(geo, Math.min(pos, total - 0.001)) + geo.colW / 2;
    g.strokeStyle = "rgba(255,243,214,0.9)";
    g.lineWidth = 1.6;
    g.beginPath(); g.moveTo(cx, PAD_T); g.lineTo(cx, PAD_T + geo.plotH); g.stroke();
    g.fillStyle = "#fff3d6";
    g.beginPath();
    g.moveTo(cx - 5, PAD_T); g.lineTo(cx + 5, PAD_T); g.lineTo(cx, PAD_T + 7);
    g.closePath(); g.fill();
  }

  // progresso
  const frac = total ? Math.max(0, Math.min(1, (pos + 1) / total)) : 0;
  $("progressFill").style.width = frac * 100 + "%";
  $("progressKnob").style.left = frac * 100 + "%";
  const day = pos >= 0 ? Math.floor(pos) + 1 : 0;
  $("dayLabel").textContent = "Dia " + day + " de " + total;
  $("timeLabel").textContent = fmtTime(Math.max(0, pos) * noteDur()) + " / " + fmtTime(totalSeconds());
}

/* ---------------- leitura / painéis ---------------- */

function updateReadout(i) {
  if (i < 0 || i >= total) return;
  const p = points[i];
  const noteEl = $("nowNote");
  noteEl.textContent = midiName(p.midi);
  noteEl.classList.toggle("anomaly", !!p.anomaly);
  $("nowDay").textContent = p.day;
  $("nowValue").textContent = fmtVal(p.value);
  $("nowFreq").textContent = fmtVal(p.freq) + " Hz";
  $("nowZ").textContent = (p.z >= 0 ? "+" : "") + Number(p.z).toFixed(2);
  const st = $("nowStatus");
  if (p.anomaly) {
    st.textContent = "⚠ anomalia detectada — segunda voz dissonante";
    st.classList.add("anomaly");
  } else {
    st.textContent = playing ? "tocando — nota dentro do padrão" : "nota dentro do padrão";
    st.classList.remove("anomaly");
  }
  document.querySelectorAll(".anomaly-item").forEach((el) => {
    el.classList.toggle("active", Number(el.dataset.index) === i);
  });
}

function buildPanels() {
  const s = DATA.stats;
  $("seriesTitle").textContent = DATA.meta.title;
  $("seriesSub").textContent =
    "escala " + DATA.meta.scale + " · base MIDI " + DATA.meta.base_midi +
    " · " + DATA.meta.note_seconds + "s por nota · " + total + " notas";
  $("statChips").innerHTML =
    '<span class="chip">Precisão <strong>' + Math.round(s.precision * 100) + '%</strong></span>' +
    '<span class="chip">Recall <strong>' + Math.round(s.recall * 100) + '%</strong></span>' +
    '<span class="chip warn">Anomalias <strong>' + s.anomalies_detected + '/' + s.anomalies_planted + '</strong></span>';

  const anomalies = points.map((p, i) => ({ p, i })).filter((a) => a.p.anomaly);
  $("anomalyCount").textContent = anomalies.length + " detectadas";
  $("anomalyList").innerHTML = anomalies.map(({ p, i }) =>
    '<button class="anomaly-item" data-index="' + i + '">' +
    '<span class="anomaly-day">dia ' + p.day + '</span>' +
    '<span class="anomaly-meta">valor ' + fmtVal(p.value) + ' · z ' + (p.z >= 0 ? "+" : "") + Number(p.z).toFixed(2) + '</span>' +
    '<span class="anomaly-note">' + midiName(p.midi) + '</span>' +
    '<span class="anomaly-play">▶ ouvir</span></button>'
  ).join("");
  document.querySelectorAll(".anomaly-item").forEach((el) => {
    el.addEventListener("click", () => seek(Number(el.dataset.index), true));
  });

  $("valPrecision").textContent = Math.round(s.precision * 100) + "%";
  $("valRecall").textContent = Math.round(s.recall * 100) + "%";
  $("valF1").textContent = Math.round(s.f1 * 100) + "%";
  requestAnimationFrame(() => {
    $("barPrecision").style.width = s.precision * 100 + "%";
    $("barRecall").style.width = s.recall * 100 + "%";
    $("barF1").style.width = s.f1 * 100 + "%";
  });
  $("statPlanted").textContent = s.anomalies_planted;
  $("statDetected").textContent = s.anomalies_detected;
  $("statRange").textContent = fmtVal(s.value_min) + " – " + fmtVal(s.value_max);
  $("statScale").textContent = DATA.meta.scale;
}

/* ---------------- eventos ---------------- */

$("playBtn").addEventListener("click", () => {
  if (playing) { pause(); return; }
  play(finished || currentIndex < 0 ? 0 : currentIndex);
});

document.querySelectorAll(".speed-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".speed-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    speed = Number(btn.dataset.speed);
    if (playing) play(Math.floor(playPosition()));
    else draw();
  });
});

$("highlightToggle").addEventListener("change", (e) => {
  highlightAnomalies = e.target.checked;
  draw();
});

canvas.addEventListener("click", (e) => {
  ensureCtx();
  const rect = canvas.getBoundingClientRect();
  const geo = geometry();
  const i = Math.floor((e.clientX - rect.left - PAD_L) / geo.colW);
  if (i >= 0 && i < total) seek(i, false);
});

$("progress").addEventListener("click", (e) => {
  const rect = e.currentTarget.getBoundingClientRect();
  const frac = (e.clientX - rect.left) / rect.width;
  seek(Math.floor(frac * total), false);
});

window.addEventListener("resize", resizeCanvas);

/* ---------------- carga ---------------- */

fetch("data/notes.json")
  .then((r) => r.json())
  .then((data) => {
    DATA = data;
    points = data.points;
    total = points.length;
    minMidi = Math.min(...points.map((p) => p.midi));
    maxMidi = Math.max(...points.map((p) => p.midi));
    buildPanels();
    resizeCanvas();
    currentIndex = 0;
    draw();
    updateReadout(0);
    $("nowStatus").textContent = "aguardando reprodução";
  })
  .catch(() => {
    $("seriesTitle").textContent = "Não foi possível carregar data/notes.json";
  });

// WAV opcional gerado pelo motor
fetch("data/sonora.wav", { method: "HEAD" })
  .then((r) => { if (r.ok) $("wavRow").hidden = false; })
  .catch(() => {});
