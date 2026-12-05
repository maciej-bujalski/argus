// Interfejs ARGUS-a: animacja, rozmowa z serwerem, rozpoznawanie i synteza mowy.
const $ = (id) => document.getElementById(id);
const liczba = new Intl.NumberFormat("pl-PL", { maximumFractionDigits: 1, minimumFractionDigits: 1 });

const STATUSY = {
  czuwanie: ["Gotowy", "Czuwanie"],
  slucham: ["Słucham", "Nasłuch aktywny"],
  mysle: ["Analiza", "Przetwarzanie"],
  mowie: ["Odpowiedź", "Transmisja głosowa"],
};
let stan = "czuwanie";
function ustawStan(nowy) {
  stan = nowy;
  document.body.dataset.stan = nowy;
  $("napis-rdzen").textContent = STATUSY[nowy][0];
  const nasluch = czuwanieWl ? " · powiedz „Argus”" : "";
  $("status-tekst").textContent = STATUSY[nowy][1] + (nowy === "czuwanie" ? nasluch : "");
}

// ---------- dziennik ----------
function loguj(tekst, blad = false) {
  const li = document.createElement("li");
  const czas = new Date().toLocaleTimeString("pl-PL");
  li.innerHTML = `<b>${czas}</b>`;
  li.append(tekst);
  if (blad) li.className = "blad";
  $("dziennik").prepend(li);
  while ($("dziennik").children.length > 12) $("dziennik").lastChild.remove();
}

// ---------- zegar i wskaźniki ----------
const start = Date.now();
let wymiany = 0;
function zegar() {
  const t = new Date();
  $("zegar").textContent = t.toLocaleTimeString("pl-PL");
  $("data").textContent = t.toLocaleDateString("pl-PL", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  const min = Math.floor((Date.now() - start) / 60000);
  wskaznik("w-sesja", String(min), Math.min(min / 60, 1));
}
function wskaznik(id, tekst, ulamek) {
  const el = $(id);
  el.querySelector("b").textContent = tekst;
  el.querySelector(".luk").style.strokeDashoffset = 157 * (1 - ulamek);
}
setInterval(zegar, 1000);
zegar();

// ---------- pasek poziomu (bursztynowe bloki) ----------
const BLOKI = 11;
for (let i = 0; i < BLOKI; i++) $("poziom").append(document.createElement("i"));
let poziom = 0;
function rysujPoziom() {
  const bloki = $("poziom").children;
  const srodek = (BLOKI - 1) / 2;
  for (let i = 0; i < BLOKI; i++) {
    const odl = Math.abs(i - srodek) / srodek;
    bloki[i].classList.toggle("on", poziom > odl * 0.9 + 0.05);
  }
}

// ---------- cząsteczki wokół rdzenia ----------
const plotno = $("czastki");
const ctx = plotno.getContext("2d");
let czastki = [];
function rozmiar() {
  plotno.width = innerWidth * devicePixelRatio;
  plotno.height = innerHeight * devicePixelRatio;
  czastki = Array.from({ length: 420 }, () => ({
    kat: Math.random() * Math.PI * 2,
    r: 0.55 + Math.random() * 0.75,
    v: (0.0006 + Math.random() * 0.002) * (Math.random() < 0.5 ? -1 : 1),
    w: Math.random() * 1.6 + 0.3,
    f: Math.random() * Math.PI * 2,
  }));
}
addEventListener("resize", rozmiar);
rozmiar();

function klatka(t) {
  const d = devicePixelRatio;
  const reaktor = $("reaktor").getBoundingClientRect();
  const cx = (reaktor.left + reaktor.width / 2) * d;
  const cy = (reaktor.top + reaktor.height / 2) * d;
  const R = (reaktor.width / 2) * d;
  ctx.clearRect(0, 0, plotno.width, plotno.height);

  // w trakcie mówienia poziom "oddycha", przy nasłuchu też delikatnie
  if (stan === "mowie") poziom = 0.45 + 0.45 * Math.abs(Math.sin(t / 110)) * Math.random();
  else if (stan === "slucham") poziom = Math.max(poziom * 0.9, 0.15 + 0.1 * Math.sin(t / 200));
  else if (stan === "mysle") poziom = 0.3 + 0.2 * Math.sin(t / 150);
  else poziom *= 0.9;
  rysujPoziom();
  $("reaktor").querySelector(".r-srodek").style.transform = `scale(${1 + poziom * 0.6})`;

  const tempo = stan === "mysle" ? 5 : stan === "mowie" ? 2 : 1;
  const kolor = stan === "mysle" ? "255,154,46" : "120,220,255";
  for (const c of czastki) {
    c.kat += c.v * tempo;
    const drgania = 1 + Math.sin(t / 600 + c.f) * 0.03 + poziom * 0.08 * Math.sin(c.f * 7 + t / 90);
    const x = cx + Math.cos(c.kat) * R * c.r * drgania;
    const y = cy + Math.sin(c.kat) * R * c.r * drgania;
    const alfa = (1.3 - c.r) * (0.5 + 0.5 * Math.sin(t / 400 + c.f));
    ctx.fillStyle = `rgba(${kolor},${Math.max(alfa, 0.05)})`;
    ctx.fillRect(x, y, c.w * d, c.w * d);
  }
  requestAnimationFrame(klatka);
}
requestAnimationFrame(klatka);

// ---------- synteza mowy ----------
let glosWl = true;
let glos = null;
function wybierzGlos() {
  const polskie = speechSynthesis.getVoices().filter((g) => g.lang.startsWith("pl"));
  // preferuj męski głos, jeśli system go ma
  glos = polskie.find((g) => /krzysztof|jacek|marek|male/i.test(g.name)) || polskie[0] || null;
  if (glos) loguj(`Głos: ${glos.name}`);
}
if ("speechSynthesis" in window) {
  speechSynthesis.onvoiceschanged = wybierzGlos;
  wybierzGlos();
}
function powiedz(tekst) {
  return new Promise((gotowe) => {
    if (!glosWl || !("speechSynthesis" in window)) return gotowe();
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(tekst);
    u.lang = "pl-PL";
    if (glos) u.voice = glos;
    u.rate = 1.03;
    u.pitch = 0.85;
    u.onstart = () => ustawStan("mowie");
    u.onend = u.onerror = () => gotowe();
    speechSynthesis.speak(u);
  });
}

// ---------- rozmowa z serwerem ----------
let zajety = false;
async function zapytaj(tekst) {
  tekst = tekst.trim();
  if (!tekst || zajety) return;
  zajety = true;
  $("ty").textContent = tekst;
  $("argus").textContent = "…";
  ustawStan("mysle");
  loguj(`Zapytanie: ${tekst.slice(0, 40)}`);
  const t0 = performance.now();
  try {
    const r = await fetch("/api/rozmowa", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tekst }),
    });
    const dane = await r.json();
    if (!r.ok) throw new Error(dane.detail || `Błąd ${r.status}`);
    const sek = (performance.now() - t0) / 1000;
    wymiany += 1;
    wskaznik("w-czas", `${liczba.format(sek)} s`, Math.min(sek / 15, 1));
    wskaznik("w-rozmowy", String(wymiany), Math.min(wymiany / 20, 1));
    loguj(`Odpowiedź w ${liczba.format(sek)} s`);
    $("argus").textContent = dane.odpowiedz;
    await powiedz(dane.odpowiedz);
  } catch (e) {
    $("argus").textContent = "Przepraszam, sir. Straciłem połączenie z rdzeniem.";
    loguj(e.message, true);
  } finally {
    zajety = false;
    ustawStan("czuwanie");
    if (czuwanieWl) nasluchuj();
  }
}

$("forma").addEventListener("submit", (e) => {
  e.preventDefault();
  zapytaj($("pole").value);
  $("pole").value = "";
});

// ---------- rozpoznawanie mowy ----------
const Rozpoznawanie = window.SpeechRecognition || window.webkitSpeechRecognition;
let czuwanieWl = false;
let rozp = null;
let trybPolecenia = false; // po samym "Argus" następna wypowiedź jest poleceniem

if (Rozpoznawanie) {
  $("mod-mikrofon").classList.add("aktywny");
} else {
  loguj("Ta przeglądarka nie obsługuje rozpoznawania mowy. Użyj Chrome.", true);
}

function nowyRozp(ciagly) {
  const r = new Rozpoznawanie();
  r.lang = "pl-PL";
  r.continuous = ciagly;
  r.interimResults = true;
  return r;
}

// Jednorazowe słuchanie: przycisk mikrofonu albo przytrzymana spacja
function sluchajRaz() {
  if (!Rozpoznawanie || zajety) return;
  zatrzymajNasluch();
  speechSynthesis.cancel();
  rozp = nowyRozp(false);
  let ostatni = "";
  rozp.onstart = () => { ustawStan("slucham"); $("btn-mikrofon").classList.add("nagrywa"); };
  rozp.onresult = (e) => {
    ostatni = Array.from(e.results).map((x) => x[0].transcript).join("");
    $("ty").textContent = ostatni;
  };
  rozp.onend = () => {
    $("btn-mikrofon").classList.remove("nagrywa");
    rozp = null;
    if (ostatni) zapytaj(ostatni);
    else { ustawStan("czuwanie"); if (czuwanieWl) nasluchuj(); }
  };
  rozp.start();
}

// Ciągły nasłuch słowa "Argus"
function nasluchuj() {
  if (!Rozpoznawanie || !czuwanieWl || rozp || zajety) return;
  rozp = nowyRozp(true);
  rozp.onresult = (e) => {
    const wynik = e.results[e.results.length - 1];
    if (!wynik.isFinal) return;
    const tekst = wynik[0].transcript.trim();
    const m = tekst.match(/argus|argos|arguz/i);
    if (trybPolecenia) { trybPolecenia = false; zatrzymajNasluch(); zapytaj(tekst); return; }
    if (!m) return;
    const polecenie = tekst.slice(m.index + m[0].length).replace(/^[\s,.!?]+/, "");
    if (polecenie.length > 2) { zatrzymajNasluch(); zapytaj(polecenie); }
    else { trybPolecenia = true; ustawStan("slucham"); $("argus").textContent = "Słucham, sir."; powiedz("Słucham, sir.").then(() => ustawStan("slucham")); }
  };
  // przeglądarka sama kończy nasłuch po chwili ciszy: wznawiamy go
  rozp.onend = () => { rozp = null; if (czuwanieWl && !zajety) setTimeout(nasluchuj, 300); };
  rozp.onerror = (e) => { if (e.error === "not-allowed") { loguj("Brak dostępu do mikrofonu.", true); ustawCzuwanie(false); } };
  rozp.start();
}
function zatrzymajNasluch() {
  if (!rozp) return;
  const r = rozp;
  rozp = null;
  r.onend = null;
  r.abort();
}
function ustawCzuwanie(wl) {
  czuwanieWl = wl;
  $("btn-czuwanie").classList.toggle("wl", wl);
  loguj(wl ? "Nasłuch słowa „Argus” włączony" : "Nasłuch wyłączony");
  if (wl) nasluchuj(); else zatrzymajNasluch();
  ustawStan(stan);
}

$("btn-mikrofon").addEventListener("click", sluchajRaz);
$("btn-czuwanie").addEventListener("click", () => ustawCzuwanie(!czuwanieWl));
$("btn-wycisz").addEventListener("click", () => {
  glosWl = !glosWl;
  $("btn-wycisz").classList.toggle("wl", glosWl);
  if (!glosWl) speechSynthesis.cancel();
});
$("btn-reset").addEventListener("click", async () => {
  await fetch("/api/reset", { method: "POST" });
  $("ty").textContent = "";
  $("argus").textContent = "Zaczynamy od nowa, sir.";
  loguj("Nowa rozmowa");
});

// Spacja (poza polem tekstowym) = mów
addEventListener("keydown", (e) => {
  if (e.code === "Space" && document.activeElement !== $("pole") && !e.repeat) {
    e.preventDefault();
    sluchajRaz();
  }
});
addEventListener("keyup", (e) => {
  if (e.code === "Space" && rozp && !czuwanieWl && document.activeElement !== $("pole")) rozp.stop();
});

loguj("Systemy uruchomione");
ustawStan("czuwanie");
