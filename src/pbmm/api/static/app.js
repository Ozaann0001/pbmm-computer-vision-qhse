// Ruang pantau QHSE. Zona di kamera dan alert mengikuti dokumentasi Ultralytics (Region Counting, TrackZone, Security Alarm).
import { $, act, age, api, ask, can, day, el, fmt, oldest, pct, picture, router, state, svg, time, toast } from "./ui.js";

const PAGES = { pantau: ["Pantau", watch], pekerjaan: ["Peluang per pekerjaan", jobs], rekap: ["Rekap shift", recap], riwayat: ["Riwayat", log], kamera: ["Kamera", cameras], alert: ["Alert Foreman", alerts] };
const ITEMS = { helmet: "Safety helmet", gloves: "Sarung tangan", boots: "Safety shoes", goggle: "Goggle", vest: "Rompi" };
let setup, queue = [], current;

router(PAGES, async (page, arg) => {
  setup = await api("qhse/setup");
  $("#nav").replaceChildren(...Object.entries(PAGES).map(([id, [name]]) => el("a", { href: `#${id}`, "aria-current": id === page ? "page" : null }, name)));
  $("#who").textContent = `${state.me.name} (${state.me.role})`;
  $("#mode").className = setup.mode;
  $("#mode").textContent = setup.mode === "live" ? "Mode live, alert dikirim ke Foreman" : "Mode shadow, alert tidak dikirim";
  current = null;
  const nodes = (await PAGES[page][1](arg)).flat(3).filter(Boolean);
  $("#main").replaceChildren(page === "pantau" ? nodes[0] : el("div", { class: "page" }, nodes));
  if (page === "pantau") $(".queue [aria-current=true]")?.scrollIntoView({ block: "nearest", inline: "nearest" });
});

const cam = (id) => setup.cameras.find((c) => c.id === id)?.name || id;
const high = (e) => e.weight != null && e.weight >= setup.matrix.alert_threshold;
const verdict = (e) => (e.correct == null ? "Belum dicek" : e.correct ? "Benar" : "Salah deteksi");
const thumb = async (e, big) => (e.has_snapshot ? picture("hazard", e.id, `${e.advice.label}, ${cam(e.camera)}`) : el("p", { class: "muted", style: `padding:${big ? 60 : 12}px` }, "Gambar sudah dihapus sesuai masa simpan."));

// Pantau: antrean, gambar, keputusan

async function watch(arg) {
  queue = await api("qhse/events?pending=true&limit=30");
  let e = queue.find((x) => String(x.id) === arg) || (!arg && queue[0]);
  if (!e && arg) e = (await api("qhse/events?limit=500")).find((x) => String(x.id) === arg);
  if (!e) return [el("div", { class: "page" }, el("h2", {}, "Tidak ada hazard yang menunggu"), el("p", { class: "empty" }, setup.cameras.some((c) => !c.problem) ? "Hazard baru dari kamera akan muncul di sini." : "Belum ada kamera yang boleh merekam. Lihat halaman Kamera untuk izin yang masih kurang."))];
  current = e;
  const thumbs = await Promise.all(queue.map(async (x) => el("a", { href: `#pantau/${x.id}`, class: high(x) && "high", "aria-current": String(x.id === e.id) }, await thumb(x), el("span", {}, x.advice.label), el("span", { class: "muted" }, time(x.at)))));
  return [el("div", { class: "watch" },
    el("div", { class: "queue", "aria-label": "Antrean hazard" }, thumbs.length ? thumbs : el("p", { class: "muted" }, "Antrean kosong.")),
    el("section", { class: "stage" }, await thumb(e, true), el("h2", {}, e.advice.label), el("p", { class: "muted" }, `${cam(e.camera)}, ${time(e.at)}, shift ${e.shift || "-"}. Confidence ${fmt(e.confidence, 2)}.`)),
    el("aside", { class: "side" }, decision(e), risk(e), advice(e)))];
}

const verify = (correct) => act(async () => {
  const e = current;
  if (!e || !can("qhse", "foreman")) return;
  await api(`qhse/events/${e.id}/verify`, { method: "POST", json: { correct, note: $("#note")?.value || "" } });
  const next = queue[(queue.findIndex((x) => x.id === e.id) + 1) % queue.length];
  if (next && next.id !== e.id) location.hash = `pantau/${next.id}`;
  else { location.hash = "pantau"; await state.show(); }
  toast(correct ? "Dicatat sebagai hazard yang benar." : "Dicatat sebagai salah deteksi. Tidak masuk hitungan risiko.");
});

function decision(e) {
  const may = can("qhse", "foreman");
  return el("section", { class: "panel" }, el("h3", {}, e.correct == null ? "Apakah hazard ini benar?" : `Sudah dicek ${e.verified_by}: ${verdict(e).toLowerCase()}`),
    may ? el("div", { class: "decide" }, el("button", { class: "yes", onclick: verify(true) }, "Benar", el("kbd", {}, "B")), el("button", { onclick: verify(false) }, "Salah deteksi", el("kbd", {}, "S")), el("label", {}, "Catatan, jika perlu", el("input", { id: "note", maxlength: 500 })))
      : el("p", { class: "muted", style: "margin:0" }, "Hanya QHSE atau Foreman yang bisa memutuskan."));
}

// Matriks likelihood x severity, dengan posisi hazard ini
function risk(e) {
  if (e.weight == null) return el("section", { class: "panel" }, el("h3", {}, "Bobot risiko"), el("p", { class: "muted", style: "margin:0" }, "Severity untuk hazard ini belum ditetapkan HSE."));
  const t = setup.matrix.alert_threshold;
  const cells = [5, 4, 3, 2, 1].flatMap((s) => [el("span", { class: "axis" }, s), ...[1, 2, 3, 4, 5].map((l) => el("span", { class: `${l * s >= t ? "over" : ""}${l === e.likelihood && s === e.severity ? " here" : ""}` }, l * s))]);
  return el("section", { class: "panel" }, el("h3", {}, `Bobot risiko ${e.weight}`),
    el("div", { class: "matrix", role: "img", "aria-label": `Likelihood ${e.likelihood}, severity ${e.severity}, bobot ${e.weight}, ambang ${t}` }, cells, el("span", { class: "axis" }), [1, 2, 3, 4, 5].map((l) => el("span", { class: "axis" }, l))),
    el("p", { class: "muted", style: "margin:8px 0 0" }, `Mendatar likelihood ${e.likelihood}, tegak severity ${e.severity}. Merah berarti ${t} atau lebih, yaitu ambang alert.`, !setup.matrix.approved_by && " Nilai matriks masih contoh dan belum disetujui HSE."));
}

const advice = ({ advice: a }) => el("section", { class: "panel" }, el("h3", {}, "Tindakan"), el("p", {}, a.immediate),
  a.escalate ? el("p", { class: "bad" }, `Belum ada dokumen rujukan. ${a.escalate}.`) : el("ol", { class: "steps" }, a.actions.map((x) => el("li", {}, x.text, x.refs.map((r) => el("small", {}, r))))),
  a.video && el("p", { class: "muted", style: "margin:8px 0 0" }, `Video induksi: ${a.video}`));

addEventListener("keydown", (ev) => {
  if (!current || ev.ctrlKey || ev.metaKey || ev.altKey || ev.target.closest("input, select, dialog")) return;
  const key = ev.key.toLowerCase();
  const step = { arrowdown: 1, arrowup: -1 }[key];
  if (key === "b") verify(true)();
  else if (key === "s") verify(false)();
  else if (step && queue.length) {
    ev.preventDefault();
    location.hash = `pantau/${queue[(queue.findIndex((x) => x.id === current.id) + step + queue.length) % queue.length].id}`;
  }
});

// Peluang hazard per pekerjaan: kamera digabung dengan register insiden

async function jobs() {
  const r = await api("qhse/job-risk"), top = Math.max(0.05, ...r.jobs.map((j) => j.unsafe?.high || 0));
  const span = (c) => `${pct(c.mid)} (${pct(c.low)} sampai ${pct(c.high)})`;
  const row = (j) => el("section", { class: "panel" }, el("h3", {}, j.job),
    j.ready ? [el("div", { class: "odds" }, el("span", {}, "Ada kondisi tidak aman"), el("i", {}, el("b", { style: `left:${(j.unsafe.low / top) * 100}%;width:${((j.unsafe.high - j.unsafe.low) / top) * 100}%` }), el("u", { style: `left:${(j.unsafe.mid / top) * 100}%` })), el("span", {}, span(j.unsafe))),
      j.hazards.map((h) => el("p", { class: "muted", style: "margin:0" }, `${h.label}: ${span(h)}, ${h.hit} dari ${h.n} pekerjaan`)),
      el("p", { style: "margin:8px 0 0" }, j.incident == null ? "Peluang insiden belum dihitung, karena belum ada data insiden atau kondisi tidak aman untuk digabung." : `Perkiraan peluang insiden atau near miss ${pct(j.incident)} per pekerjaan.`)]
      : el("p", { class: "muted", style: "margin:0" }, `Belum dihitung. ${j.counted} dari minimal ${r.min_jobs} pekerjaan sudah lengkap.`),
    (j.unchecked > 0 || j.no_camera > 0) && el("p", { class: "muted", style: "margin:8px 0 0" }, `Tidak ikut dihitung: ${j.unchecked} menunggu hazardnya dicek, ${j.no_camera} saat kamera tidak aktif.`));
  const form = (title, button, fields, send) => {
    const f = el("form", { class: "panel" }, el("h3", {}, title), el("div", { class: "fields" }, fields), el("button", { class: "primary" }, button));
    f.addEventListener("submit", act(async () => { await send(new FormData(f)); await state.show(); toast(`${title} tersimpan.`); }));
    return f;
  };
  const choice = (name, label, items) => el("label", {}, label, el("select", { name }, items.map(([v, t]) => el("option", { value: v }, t))));
  const input = (name, label, type) => el("label", {}, label, el("input", { name, type, required: true, maxlength: type === "text" ? 64 : null }));
  const names = () => choice("job", "Pekerjaan", setup.jobs.map((j) => [j, j]));
  return [
    el("h2", {}, "Peluang hazard per pekerjaan"), el("p", { class: "muted" }, `Dihitung per satu kali pekerjaan, dengan rentang 80%. ${r.incidents} insiden dan near miss sudah tercatat.`, r.follow && ` Kondisi tidak aman diikuti insiden pada ${r.follow.hit} dari ${r.follow.n} pekerjaan.`),
    r.jobs.map(row),
    can("qhse", "foreman") && form("Pekerjaan di depan kamera", "Simpan pekerjaan", [names(), choice("camera", "Kamera", setup.cameras.map((c) => [c.id, c.name])), input("started", "Mulai (jam setempat)", "datetime-local"), input("ended", "Selesai (jam setempat)", "datetime-local")], (f) => api("qhse/jobs", { method: "POST", json: Object.fromEntries(f) })),
    can("qhse") && form("Insiden atau near miss", "Simpan laporan", [names(), choice("kind", "Jenis", [["near_miss", "Near miss"], ["insiden", "Insiden"]]), input("number", "Nomor laporan HSE", "text"), input("day", "Tanggal", "date")], (f) => api("qhse/incidents", { method: "POST", json: Object.fromEntries(f) })),
  ];
}

// Rekap per shift, tanpa nama pekerja

async function recap() {
  const days = Number(sessionStorage.getItem("days")) || 30;
  const r = await api(`qhse/summary?days=${days}`);
  const names = setup.shifts.map((s) => s.name);
  const labels = [...new Set(r.hazards.map((h) => h.label))];
  return [
    el("div", { class: "bar" }, el("div", {}, el("h2", {}, "Rekap shift"), el("p", { class: "muted", style: "margin:0" }, `${r.events} hazard dalam ${days} hari, ${r.checked} sudah dicek, ${r.false_alarms} salah deteksi. Data dihitung per shift, bukan per orang.`)),
      el("div", { class: "seg", role: "group", "aria-label": "Rentang" }, [7, 30, 90].map((d) => el("button", { "aria-pressed": String(d === days), onclick: () => { sessionStorage.setItem("days", d); state.show(); } }, `${d} hari`)))),
    setup.shifts.map((s) => {
      const rows = r.ppe.filter((p) => p.shift === s.name);
      return el("section", { class: "panel" }, el("h3", {}, `Kepatuhan APD, shift ${s.name} (${s.start} sampai ${s.end})`), rows.length
        ? rows.map((p) => el("div", { class: "meter" }, el("span", {}, ITEMS[p.item] || p.item), el("i", { style: `background-size:${p.rate * 100}% 100%` }), el("span", {}, `${pct(p.rate)}, ${fmt(p.worn)} dari ${fmt(p.worn + p.missing)}`)))
        : el("p", { class: "muted", style: "margin:0" }, "Belum ada data APD untuk shift ini."));
    }),
    el("section", { class: "panel" }, el("h3", {}, "Hazard per shift, tanpa salah deteksi"), labels.length
      ? el("div", { class: "scroll", tabindex: 0 }, el("table", {}, el("thead", {}, el("tr", {}, el("th", {}, "Hazard"), names.map((n) => el("th", { class: "num" }, n)))), el("tbody", {}, labels.map((l) => el("tr", {}, el("td", {}, l), names.map((n) => el("td", { class: "num" }, r.hazards.find((h) => h.label === l && h.shift === n)?.count || 0)))))))
      : el("p", { class: "muted", style: "margin:0" }, "Belum ada hazard yang tercatat.")),
  ];
}

// Riwayat

async function log() {
  const all = await api("qhse/events?limit=500");
  const pick = sessionStorage.getItem("log") || "semua";
  const test = { semua: () => true, tunggu: (e) => e.correct == null, benar: (e) => e.correct === true, salah: (e) => e.correct === false };
  const rows = all.filter(test[pick]);
  return [
    el("div", { class: "bar" }, el("div", {}, el("h2", {}, "Riwayat hazard"), el("p", { class: "muted", style: "margin:0" }, `Gambar dihapus otomatis setelah ${setup.retention_days} hari.`)),
      el("div", { class: "seg", role: "group", "aria-label": "Saring" }, [["semua", "Semua"], ["tunggu", "Belum dicek"], ["benar", "Benar"], ["salah", "Salah deteksi"]].map(([v, t]) => el("button", { "aria-pressed": String(v === pick), onclick: () => { sessionStorage.setItem("log", v); state.show(); } }, t)))),
    rows.length ? el("div", { class: "scroll panel", tabindex: 0 }, el("table", {}, el("thead", {}, el("tr", {}, ["Waktu", "Hazard", "Kamera", "Shift", "Bobot", "Hasil cek"].map((t) => el("th", {}, t)))),
      el("tbody", {}, rows.map((e) => el("tr", {}, el("td", {}, `${time(e.at)}`), el("td", {}, el("a", { href: `#pantau/${e.id}` }, e.advice.label)), el("td", {}, cam(e.camera)), el("td", {}, e.shift || "-"), el("td", { class: high(e) ? "bad" : "" }, e.weight ?? "-"),
        el("td", { class: e.correct ? "good" : "" }, verdict(e), e.verified_by && `, ${e.verified_by}`))))))
      : el("p", { class: "empty" }, "Belum ada hazard di pilihan ini."),
  ];
}

// Kamera: izin dan zona bahaya

async function cameras() {
  const events = await api("qhse/events?limit=500");
  return [
    el("h2", {}, "Kamera"), el("p", { class: "muted" }, `Model ${setup.model}. Alert memakai confidence mulai ${fmt(setup.alert_confidence, 2)}. Kamera hanya merekam kalau izinnya masih berlaku.`),
    await Promise.all(setup.cameras.map(async (c) => {
      const last = events.find((e) => e.camera === c.id && e.has_snapshot);
      const row = (t, v, cls) => [el("dt", {}, t), el("dd", { class: cls }, v)];
      return el("section", { class: "panel cam" },
        el("div", { class: "view" }, last && await picture("hazard", last.id, `Gambar terakhir ${c.name}`), svg("svg", { viewBox: "0 0 100 100", preserveAspectRatio: "none", role: "img", "aria-label": `Zona ${c.zones.map((z) => z.name).join(", ")}` }, c.zones.map((z) => svg("polygon", { points: z.polygon.map(([x, y]) => `${x * 100},${y * 100}`).join(" ") })))),
        el("div", {}, el("h3", {}, `${c.id}, ${c.name}`), el("dl", {}, row("Status", c.problem ? `Tidak merekam. ${c.problem}` : "Boleh merekam", c.problem ? "bad" : "good"), row("Izin", c.permit || "Belum ada"), row("Berlaku sampai", day(c.valid_until)), row("Hazard terakhir", c.last_event ? `${time(c.last_event)}` : "Belum ada"), c.zones.map((z) => row("Zona", `${z.name}: ${z.label.toLowerCase()}`)))));
    })),
  ];
}

// Alert yang dikirim ke Foreman saat mode live

async function alerts() {
  const rows = await api("alerts");
  const move = (a, status) => act(async () => {
    const note = status === "closed" ? await ask("Tindakan di lokasi") : "";
    if (note === null) return;
    await api(`alerts/${a.id}`, { method: "POST", json: { status, note } });
    state.show();
  });
  return [
    el("h2", {}, "Alert Foreman"), el("p", { class: "muted" }, "Foreman mengecek ke lokasi dan menghentikan pekerjaan kalau hazard benar."),
    rows.length ? oldest(rows).map((a) => el("section", { class: "panel bar" }, el("div", { style: "flex:1 1 300px" }, el("h3", {}, a.subject), el("p", { style: "margin:0" }, a.message), el("p", { class: "muted", style: "margin:0" }, `PIC ${a.pic}. ${age(a.created)}. ${a.status === "ack" ? `Ditangani ${a.handled_by}.` : a.source}`)),
      el("div", { class: "seg" }, a.status === "open" && el("button", { class: "yes", onclick: move(a, "ack") }, "Saya ke lokasi"), el("button", { onclick: move(a, "closed") }, "Tutup"))))
      : el("p", { class: "empty" }, setup.mode === "live" ? "Tidak ada alert aktif." : "Sistem masih dalam mode shadow, jadi hazard hanya dicatat. Alert mulai dikirim setelah matriks risiko disetujui HSE dan mode diubah ke live."),
  ];
}
