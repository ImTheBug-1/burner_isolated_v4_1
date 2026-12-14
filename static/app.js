const $ = id => document.getElementById(id);
const sel = $("sel");
for (let v = 50; v <= 1200; v += 50) sel.add(new Option(v + " °C", v));
const p2 = n => String(n).padStart(2, "0");
const fmt = s => [s / 3600 | 0, (s % 3600) / 60 | 0, s % 60].map(p2).join(":");
const TSRC = { RTC: "RTC", HP: "HP", none: "Belum" };
const RTCS = { ok: "OK", lost: "Jam hilang", none: "Tidak ada" };
const PH = { IDLE: "Siap", HEATING: "Pemanasan", HOLD: "Menahan SP" };

// Draft disimpan di browser; sesi berjalan selalu mengikuti status ESP.
const SETTINGS_KEY = "burner.settings.v4.1";
let savedSettings = "";
function saveSettings() {
  const values = [+sel.value, +$("hh").value, +$("mm").value];
  if (!$("hh").value || !$("mm").value ||
      !$("hh").checkValidity() || !$("mm").checkValidity() || values[1] * 60 + values[2] < 1) return;
  const json = JSON.stringify(values);
  if (json === savedSettings) return;
  savedSettings = json;
  try { localStorage.setItem(SETTINGS_KEY, json); } catch (e) {}
}
function restoreSettings(values) {
  if (!Array.isArray(values) || values.length !== 3) return;
  const [sp, hours, minutes] = values;
  if (!Number.isFinite(sp) || sp <= 0 || sp > 1200 ||
      !Number.isInteger(hours) || hours < 0 || hours > 99 ||
      !Number.isInteger(minutes) || minutes < 0 || minutes > 59 ||
      hours * 60 + minutes < 1) return;
  if (![...sel.options].some(option => +option.value === sp)) sel.add(new Option(sp + " \u00b0C", sp));
  sel.value = String(sp);
  $("hh").value = hours; $("mm").value = minutes;
  saveSettings();
}
try { restoreSettings(JSON.parse(localStorage.getItem(SETTINGS_KEY))); } catch (e) {}
["sel", "hh", "mm"].forEach(id => $(id).addEventListener("input", saveSettings));

async function api(path, body) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 5000);
  try {
    const opt = body === undefined ? {} : { method: "POST" };
    return await (await fetch(path, { ...opt, signal: controller.signal })).json();
  } finally { clearTimeout(timer); }
}

let polling = false;
async function poll() {
  if (polling) return;
  polling = true;
  try {
    const d = await api("/api/status");
    if (d.run || !savedSettings) {
      const minutes = d.hold_total_s / 60;
      restoreSettings([d.sp, Math.floor(minutes / 60), minutes % 60]);
    }
    $("pv").textContent = d.pv.toFixed(1);
    $("sp").textContent = d.sp + " °C";
    $("ph").textContent = PH[d.phase] || d.phase;
    $("st").textContent = d.burner; $("st").className = d.burner;
    $("vl").textContent = d.valve; $("vl").className = d.valve;
    $("ig").textContent = d.igniter ?? "--"; $("ig").className = d.igniter || "";
    $("on").textContent = fmt(d.on_s);
    $("hl").textContent = d.phase === "HOLD" ? fmt(d.hold_left_s)
      : d.run ? (d.hold_total_s ? "Belum mulai" : "Tanpa tahan") : "--";
    $("sd").textContent = d.sd;
    $("sd").className = d.sd === "ok" ? "good" : "FAULT";
    // Sesi log: nama file aktif; "Tanpa log" bila sesi jalan tanpa logging
    const noLog = d.run && !d.logging;
    $("lg").textContent = noLog ? "Tanpa log" : (d.log || "Belum diisi");
    $("lg").className = "small " + (noLog ? "FAULT" : d.log ? "good" : "OFF");
    const valid = d.status_valid === true && d.omron === "ok";
    const lba = d.lba_omron === "alarm";
    const alarmBits = (parseInt(d.st_lo, 16) & 0x7CDD) !== 0 || (parseInt(d.st_up, 16) & 0x9000) !== 0;
    const fault = lba || alarmBits || !valid;
    const configured = d.alarm1_type === 12;
    $("al").textContent = !valid ? "Belum terverifikasi" : lba ? "LBA aktif" : alarmBits ? "Alarm aktif" : !configured ? "LBA belum dikonfigurasi" : "Normal";
    $("al").className = fault || !configured ? "FAULT" : "good";
    $("alarm").hidden = !(fault || !configured);
    $("alarm").textContent = !valid ? "Status Omron tidak tersedia atau sensor bermasalah. Periksa komunikasi dan controller."
      : lba ? "ALARM LBA: periksa pemanas, sensor, dan valve pada perangkat."
      : alarmBits ? "Alarm Omron aktif. Periksa controller dan detail komunikasi."
      : "Proteksi LBA belum terverifikasi. Atur Alarm 1 Type = 12 pada Omron sebelum START.";
    $("omron").textContent = valid ? "Terhubung" : "Periksa perangkat";
    $("omron").className = valid ? "good" : "FAULT";
    $("output").textContent = valid ? d.control_output : "--";
    $("output").className = valid ? d.control_output : "";
    $("program").textContent = !valid ? "--" : d.stop_pending ? "Menunggu STOP" : d.program_end ? "Selesai" : d.stop_omron === "stop" ? "Controller STOP" : d.run ? "Berjalan" : "Siap / reset";
    $("raw").textContent = "Status LOW (0x2406): " + (d.st_lo || "--") +
      " | HIGH (0x2407): " + (d.st_up || "--") + " | Mode: " + (d.stop_omron || "--") +
      " | Alarm 1 Type: " + d.alarm1_type + " | Modbus: " + d.mb_err + " | Write: " + d.werr;
    $("tsrc").textContent = TSRC[d.time_src] || "--";
    $("tsrc").className = d.time_src === "none" ? "FAULT" : "";
    $("rtc").textContent = RTCS[d.rtc] || "--";
    $("rtc").className = d.rtc === "ok" ? "good" : "FAULT";
    $("ev").textContent = "Event terakhir: " + d.event + " (" + d.ts + ")";
    ["sel", "hh", "mm"].forEach(id => $(id).disabled = d.run || d.stop_pending);
    $("tsync").disabled = d.run || d.logging;
    $("start").disabled = d.run || d.stop_pending || d.igniter === "ON" || fault || !configured || d.stop_omron === "stop";
    $("ign_btn").disabled = d.run || d.stop_pending || d.igniter === "ON" || fault || d.stop_omron === "stop";
    $("conn").hidden = true;
  } catch (e) {
    $("conn").hidden = false;
    ["start", "ign_btn"].forEach(id => $(id).disabled = true);
  } finally { polling = false; }
}

// ---- Start: kalau SD tidak terbaca, server minta konfirmasi -> modal ----
async function doStart(noSd) {
  if (!$("hh").checkValidity() || !$("mm").checkValidity()) {
    $("msg").textContent = "Jam harus 0–99 dan menit 0–59, dalam bilangan bulat."; return;
  }
  const hold = (+$("hh").value || 0) * 60 + (+$("mm").value || 0);
  const r = await api("/api/start?sp=" + sel.value + "&hold_min=" + hold + (noSd ? "&nosd=1" : ""), {});
  if (r.need_sd_confirm) { openModal(); return; }
  $("msg").className = "err"; $("msg").textContent = r.ok ? "" : r.error; poll();
}
const report = fn => async () => {
  try { await fn(); }
  catch (e) { $("msg").className = "err"; $("msg").textContent = "Permintaan belum terkonfirmasi. Periksa koneksi dan status perangkat."; }
};
$("start").onclick = report(() => doStart(false));

// ---- Modal konfirmasi: tombol "lanjut" terkunci 10 detik ----
let cdTimer = null;
const LOCK_S = 10;
function openModal() {
  let left = LOCK_S;
  const yes = $("myes");
  yes.disabled = true;
  yes.textContent = "Lanjut tanpa logging (" + left + ")";
  $("modal").hidden = false;
  document.querySelector("main").inert = true;
  document.querySelector("header").inert = true;
  $("mno").focus();
  clearInterval(cdTimer);
  cdTimer = setInterval(() => {
    left--;
    if (left > 0) { yes.textContent = "Lanjut tanpa logging (" + left + ")"; return; }
    clearInterval(cdTimer);
    yes.disabled = false;
    yes.textContent = "Ya, lanjut tanpa logging";
  }, 1000);
}
function closeModal() {
  clearInterval(cdTimer);
  $("modal").hidden = true;
  document.querySelector("main").inert = false;
  document.querySelector("header").inert = false;
  $("start").focus();
}
$("mno").onclick = closeModal;
$("myes").onclick = report(async () => {
  if ($("myes").disabled) return;
  closeModal();
  await doStart(true);
});
document.addEventListener("keydown", e => {
  if ($("modal").hidden) return;
  if (e.key === "Escape") closeModal();
  if (e.key === "Tab") {
    const buttons = [...$("modal").querySelectorAll("button:not(:disabled)")];
    const index = buttons.indexOf(document.activeElement);
    e.preventDefault(); buttons[(index + (e.shiftKey ? -1 : 1) + buttons.length) % buttons.length].focus();
  }
});

$("tsync").onclick = report(async () => {
  const r = await api("/api/time/force?epoch=" + Math.floor(Date.now() / 1000), {});
  $("msg").className = r.ok ? "err ok" : "err";
  $("msg").textContent = r.ok ? "Jam disinkronkan dari perangkat ini" : r.error; poll();
});
$("stop").onclick = report(async () => {
  const r = await api("/api/stop", {});
  $("msg").className = r.ok ? "err ok" : "err";
  $("msg").textContent = r.ok ? "STOP diterima. Tunggu konfirmasi perangkat pada status program." : r.error;
  poll();
});
$("ign_btn").onclick = report(async () => {
  const r = await api("/api/igniter", {});
  $("msg").className = r.ok ? "err ok" : "err";
  $("msg").textContent = r.ok ? "Pematik dipicu. Lama nyala diatur program Omron." : r.error;
  poll();
});

api("/api/time?epoch=" + Math.floor(Date.now() / 1000), {}).catch(() => {});
setInterval(poll, 1000); poll();

