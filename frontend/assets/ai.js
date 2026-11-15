/* AquaPulse AI — météo par gouvernorat (Open-Meteo) + indice de risque expliqué.
   Ce n'est PAS un modèle entraîné : faute d'historique d'incidents réel, on utilise des règles
   pondérées et transparentes. Chaque point du score est justifié par un facteur affiché à l'écran.
   Le résultat est un INDICE (0–100), jamais une probabilité ni un événement confirmé. */
(function (root) {
  const WX_CACHE = "ap_wx_v3", WX_TTL = 30 * 60e3;
  const OPEN_METEO = "https://api.open-meteo.com/v1/forecast";

  const WMO = c => c == null ? "—" : c === 0 ? "Ciel dégagé" : c <= 2 ? "Peu nuageux" : c === 3 ? "Couvert" :
    c <= 48 ? "Brouillard" : c <= 57 ? "Bruine" : c <= 67 ? "Pluie" : c <= 77 ? "Neige" : c <= 82 ? "Averses" :
    c <= 86 ? "Averses de neige" : "Orage";
  const WICON = c => c == null ? "·" : c === 0 ? "☀️" : c <= 2 ? "🌤️" : c === 3 ? "☁️" : c <= 48 ? "🌫️" :
    c <= 67 ? "🌧️" : c <= 77 ? "🌨️" : c <= 82 ? "🌦️" : c <= 86 ? "🌨️" : "⛈️";

  /* Météo simulée (si l'API est injoignable) : ordre de grandeur selon la latitude et le mois.
     Toujours signalée comme « simulée » à l'écran. */
  function simulated(govs, date) {
    const m = (date || new Date()).getMonth();
    const season = [12, 13, 16, 19, 23, 28, 32, 32, 28, 23, 18, 14][m];
    const out = {};
    for (const [g, [lat, lng]] of Object.entries(govs)) {
      const south = Math.max(0, 37 - lat);                        // plus chaud au sud
      const coast = lng > 10.3 ? -1.5 : 0;                        // littoral plus tempéré
      const seed = Math.abs(Math.sin(lat * 12.9898 + lng * 78.233)) % 1;
      const tmax = Math.round((season + south * 1.1 + coast + seed * 2) * 10) / 10;
      out[g] = {temp: Math.round((tmax - 3) * 10) / 10, tmax, tmin: Math.round((tmax - 10) * 10) / 10,
        rh: Math.round(70 - south * 5), precip: 0, rain: lat > 36 && m >= 9 ? Math.round(seed * 6) : 0,
        wind: Math.round(12 + seed * 14), gust: Math.round(25 + seed * 25), code: seed > .8 && lat > 36 ? 61 : seed > .5 ? 2 : 0,
        simulated: true};
    }
    return out;
  }

  function parse(list, names) {
    const out = {};
    list.forEach((r, k) => {
      const c = r.current || {}, d = r.daily || {};
      const day0 = i => (d[i] || [])[0];
      out[names[k]] = {temp: c.temperature_2m, rh: c.relative_humidity_2m, precip: c.precipitation, code: c.weather_code,
        wind: c.wind_speed_10m, gust: Math.max(c.wind_gusts_10m || 0, day0("wind_gusts_10m_max") || 0),
        tmax: day0("temperature_2m_max"), tmin: day0("temperature_2m_min"), rain: day0("precipitation_sum") || 0, simulated: false};
    });
    return out;
  }

  /* Renvoie {data: {gouvernorat: météo}, simulated: bool, at}. */
  async function weather(govs) {
    try { const c = JSON.parse(sessionStorage.getItem(WX_CACHE)); if (c && Date.now() - c.at < WX_TTL) return c; } catch (e) {}
    const names = Object.keys(govs);
    const q = new URLSearchParams({
      latitude: names.map(g => govs[g][0]).join(","), longitude: names.map(g => govs[g][1]).join(","),
      current: "temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m,wind_gusts_10m",
      daily: "temperature_2m_max,temperature_2m_min,precipitation_sum,wind_gusts_10m_max",
      timezone: "Africa/Tunis", forecast_days: "1"
    });
    try {
      const ctl = new AbortController(); const to = setTimeout(() => ctl.abort(), 8000);
      const r = await fetch(OPEN_METEO + "?" + q, {signal: ctl.signal}); clearTimeout(to);
      if (!r.ok) throw new Error(r.status);
      const j = await r.json();
      const res = {data: parse(Array.isArray(j) ? j : [j], names), simulated: false, at: Date.now()};
      try { sessionStorage.setItem(WX_CACHE, JSON.stringify(res)); } catch (e) {}
      return res;
    } catch (e) {
      return {data: simulated(govs), simulated: true, at: Date.now()};
    }
  }

  /* ---------- Indice de risque ---------- */
  const add = (f, label, pts, detail) => { if (pts > 0) f.push({label, pts, detail}); };
  const n1 = v => v == null ? "?" : Math.round(v);

  function assess(gov, net, wx, incidents, now) {
    now = now || Date.now();
    const f = [];
    const w = wx || {};
    const tmax = w.tmax ?? w.temp, tmin = w.tmin ?? w.temp, gust = w.gust || 0, rain = w.rain || 0, storm = (w.code || 0) >= 95;
    const here = (incidents || []).filter(i => i.gov === gov && i.net === net && i.src !== "ai" && (i.state ? !["resolved", "rejected"].includes(i.state) : i.status !== "Résolu"));
    const recent = here.filter(i => now - i.t <= 72 * 3600e3);
    const fresh = here.filter(i => i.src === "citizen" && now - i.t <= 6 * 3600e3);

    if (net === "elec") {
      if (tmax >= 40) add(f, "Forte chaleur", 35, `Max. ${n1(tmax)} °C : pic de climatisation, surcharge des transformateurs`);
      else if (tmax >= 36) add(f, "Chaleur", 25, `Max. ${n1(tmax)} °C : forte demande d'électricité`);
      else if (tmax >= 32) add(f, "Chaleur modérée", 12, `Max. ${n1(tmax)} °C : demande en hausse`);
      if (tmin != null && tmin <= 3) add(f, "Froid", 10, `Min. ${n1(tmin)} °C : chauffage électrique`);
      if (gust >= 75) add(f, "Rafales violentes", 30, `Rafales ${n1(gust)} km/h : risque de chute de lignes`);
      else if (gust >= 55) add(f, "Rafales fortes", 18, `Rafales ${n1(gust)} km/h`);
      else if (gust >= 40) add(f, "Vent", 8, `Rafales ${n1(gust)} km/h`);
      if (storm) add(f, "Orage", 25, "Orage prévu : foudre et coupures");
      if (rain >= 20) add(f, "Fortes pluies", 15, `${n1(rain)} mm prévus`);
      else if (rain >= 8) add(f, "Pluie", 7, `${n1(rain)} mm prévus`);
    } else {
      if (tmax >= 38) add(f, "Forte chaleur", 28, `Max. ${n1(tmax)} °C : pic de consommation d'eau`);
      else if (tmax >= 34) add(f, "Chaleur", 18, `Max. ${n1(tmax)} °C : consommation élevée, baisse de pression`);
      else if (tmax >= 30) add(f, "Chaleur modérée", 8, `Max. ${n1(tmax)} °C`);
      if (tmin != null && tmin <= 0) add(f, "Gel", 15, `Min. ${n1(tmin)} °C : risque de rupture de conduites`);
      if (rain >= 25) add(f, "Fortes pluies", 22, `${n1(rain)} mm : turbidité, arrêt possible du traitement`);
      else if (rain >= 10) add(f, "Pluie", 10, `${n1(rain)} mm prévus`);
      if (storm) add(f, "Orage", 10, "Orage : coupures d'alimentation des stations de pompage");
    }
    if (recent.length) add(f, "Incidents en cours", Math.min(24, recent.length * 8), `${recent.length} incident(s) actif(s) sur ce réseau dans le gouvernorat`);
    if (fresh.length) add(f, "Signalements récents", Math.min(12, fresh.length * 4), `${fresh.length} signalement(s) citoyen(s) depuis moins de 6 h`);

    const score = Math.max(0, Math.min(100, 5 + f.reduce((s, x) => s + x.pts, 0)));
    const level = score >= 60 ? "high" : score >= 35 ? "mid" : "low";
    return {gov, net, score, level, factors: f.sort((a, b) => b.pts - a.pts)};
  }

  function assessAll(govs, wxData, incidents, now) {
    const out = [];
    for (const g of Object.keys(govs)) for (const net of ["elec", "water"]) out.push(assess(g, net, wxData[g], incidents, now));
    return out;
  }

  /* Couleur d'une température (bleu → vert → jaune → rouge) */
  function tempColor(t) {
    const stops = [[0, [49, 104, 196]], [10, [70, 170, 220]], [18, [80, 190, 120]], [25, [240, 200, 60]], [32, [240, 130, 40]], [40, [200, 30, 40]]];
    if (t == null) return "#999";
    if (t <= stops[0][0]) return `rgb(${stops[0][1]})`;
    for (let k = 1; k < stops.length; k++) {
      if (t <= stops[k][0]) {
        const [a, ca] = stops[k - 1], [b, cb] = stops[k], x = (t - a) / (b - a);
        return `rgb(${ca.map((v, i) => Math.round(v + (cb[i] - v) * x)).join(",")})`;
      }
    }
    return `rgb(${stops[stops.length - 1][1]})`;
  }

  root.APAI = {weather, simulated, assess, assessAll, tempColor, WMO, WICON};
})(typeof window !== "undefined" ? window : globalThis);
