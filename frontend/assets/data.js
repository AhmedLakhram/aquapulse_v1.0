/* AquaPulse TN — données partagées : gouvernorats, libellés, données de démonstration,
   chargement depuis l'API avec cache court (navigation plus fluide entre les pages). */
(function (root) {
  const GOV = {
    "Tunis": [36.8065, 10.1815], "Ariana": [36.8625, 10.1956], "Ben Arous": [36.7531, 10.2189], "Manouba": [36.8101, 10.0863],
    "Nabeul": [36.4513, 10.7357], "Zaghouan": [36.4029, 10.1429], "Bizerte": [37.2744, 9.8739], "Béja": [36.7256, 9.1817],
    "Jendouba": [36.5011, 8.7802], "Le Kef": [36.1675, 8.7049], "Siliana": [36.085, 9.3708], "Sousse": [35.8256, 10.6369],
    "Monastir": [35.7643, 10.8113], "Mahdia": [35.5047, 11.0622], "Sfax": [34.7406, 10.7603], "Kairouan": [35.6781, 10.0963],
    "Kasserine": [35.1676, 8.8365], "Sidi Bouzid": [35.0382, 9.4849], "Gabès": [33.8815, 10.0982], "Médenine": [33.3549, 10.5055],
    "Tataouine": [32.9297, 10.4518], "Gafsa": [34.425, 8.7842], "Tozeur": [33.9197, 8.1335], "Kébili": [33.7044, 8.969]
  };
  const SRC = {official: "Annonce officielle", confirmed: "Confirmé par l'organisme", citizen: "Signalé par des citoyens", ai: "Prévision IA (non confirmée)"};
  const LEVEL = {low: ["Faible", "#2e9e5b"], mid: ["Modéré", "#f08a00"], high: ["Élevé", "#d6342c"]};
  const NET = {elec: "Électricité · STEG", water: "Eau · SONEDE"};
  const H = 3600e3;

  function demo() {
    const now = Date.now();
    const I = (id, net, kind, src, gov, place, lat, lng, level, users, eta, status, desc, h, extra) =>
      Object.assign({id, net, kind, src, gov, place, lat, lng, level, users, eta, status, desc, t: now - h * H}, extra || {});
    const incidents = [
      I(1, "elec", "Coupure d'électricité", "official", "Tunis", "Lac 2", 36.837, 10.236, "high", 142, "Rétablissement vers 18:30", "En cours d'intervention", "Défaut sur un câble moyenne tension. Équipe STEG sur place.", 3, {agent: "STEG"}),
      I(2, "water", "Fuite sur conduite", "confirmed", "Ariana", "Ennasr", 36.862, 10.165, "mid", 38, "Réparation sous 5 h", "Équipe en route", "Fuite sur conduite principale DN200, baisse de pression dans le quartier.", 6, {agent: "SONEDE"}),
      I(3, "elec", "Coupure d'électricité", "citizen", "Sfax", "Sakiet Ezzit", 34.8, 10.75, "mid", 17, "Non estimé", "En attente de vérification", "Plusieurs habitants signalent une coupure depuis le milieu de matinée.", 2),
      I(4, "water", "Coupure d'eau", "official", "Sousse", "Hammam Sousse", 35.86, 10.595, "high", 210, "Retour de l'eau vers 20:00", "En cours d'intervention", "Remplacement d'une vanne de réseau, coupure d'eau potable.", 4, {agent: "SONEDE"}),
      I(5, "elec", "Coupure d'électricité", "confirmed", "Nabeul", "Hammamet", 36.4, 10.616, "mid", 64, "Rétablissement vers 16:00", "Équipe en route", "Incident sur poste de transformation confirmé par la STEG.", 5, {agent: "STEG"}),
      I(6, "water", "Fuite d'eau", "citizen", "Bizerte", "Menzel Bourguiba", 37.153, 9.786, "low", 5, "Non estimé", "Signalé", "Fuite visible sur la chaussée, signalée par 5 utilisateurs distincts.", 1),
      I(7, "elec", "Coupure d'électricité", "official", "Gabès", "Gabès Ville", 33.888, 10.098, "high", 320, "Rétablissement vers 22:00", "En cours d'intervention", "Défaillance d'un départ HTA, délestage ciblé.", 8, {agent: "STEG"}),
      I(8, "water", "Baisse de pression", "confirmed", "Kairouan", "Kairouan Sud", 35.65, 10.09, "mid", 90, "Retour à la normale sous 24 h", "En cours d'analyse", "Pression insuffisante suite à une panne de station de pompage.", 12, {agent: "SONEDE"}),
      I(9, "elec", "Risque de surcharge (prévision)", "ai", "Sousse", "Zone littorale", 35.83, 10.64, "mid", 0, "Fenêtre estimée : 18h–21h", "Prévision expérimentale", "Demande élevée attendue avec la chaleur. Indice de risque : 62/100.", 1, {prob: 62}),
      I(10, "water", "Risque de fuite (prévision)", "ai", "Tunis", "Mutuelleville", 36.82, 10.17, "low", 0, "Sur 48 h", "Prévision expérimentale", "Anomalie de pression détectée sur ce secteur. Indice de risque : 41/100.", 2, {prob: 41}),
      I(11, "elec", "Coupure d'électricité", "citizen", "Médenine", "Zarzis", 33.504, 11.112, "low", 8, "Non estimé", "Signalé", "Coupure localisée sur quelques rues.", 3),
      I(12, "water", "Coupure d'eau", "official", "Gafsa", "Gafsa Nord", 34.44, 8.78, "mid", 120, "Retour vers 14:00", "En cours d'intervention", "Travaux sur la conduite d'adduction.", 9, {agent: "SONEDE"}),
      I(13, "elec", "Coupure d'électricité", "confirmed", "Jendouba", "Tabarka", 36.954, 8.758, "mid", 75, "Rétablissement sous 3 h", "Équipe en route", "Arbre tombé sur ligne basse tension après intempéries.", 2, {agent: "STEG"}),
      I(14, "water", "Fuite d'eau", "confirmed", "Monastir", "Skanes", 35.757, 10.79, "low", 20, "Réparation sous 8 h", "Planifié", "Fuite sur branchement confirmée par SONEDE.", 20, {agent: "SONEDE"}),
      I(15, "elec", "Coupure d'électricité", "citizen", "Kasserine", "Sbeitla", 35.23, 9.12, "low", 6, "Non estimé", "Signalé", "Coupure signalée par plusieurs habitants.", 30),
      I(16, "water", "Coupure d'eau", "citizen", "Ben Arous", "Mégrine", 36.77, 10.23, "mid", 24, "Non estimé", "En attente de vérification", "Absence d'eau signalée dans plusieurs immeubles.", 3),
      I(17, "elec", "Risque de délestage (prévision)", "ai", "Sfax", "Grand Sfax", 34.74, 10.76, "high", 0, "Pic attendu 19h–21h", "Prévision expérimentale", "Pic de demande probable. Indice de risque : 71/100. Non confirmé.", 1, {prob: 71}),
      I(18, "water", "Baisse de pression", "official", "Tozeur", "Nefta", 33.873, 7.877, "low", 45, "Normal sous 6 h", "En cours d'intervention", "Maintenance de la station de pompage.", 5, {agent: "SONEDE"}),
      I(19, "water", "Coupure d'eau", "official", "Sfax", "Sfax Médina", 34.735, 10.76, "high", 260, "Retour de l'eau vers 21:00", "En cours d'intervention", "Casse sur conduite DN400, plusieurs quartiers privés d'eau.", 3, {agent: "SONEDE"}),
      I(20, "water", "Coupure d'eau", "confirmed", "Nabeul", "Korba", 36.578, 10.858, "mid", 55, "Retour sous 6 h", "Équipe en route", "Panne de surpresseur, coupure partielle confirmée.", 4, {agent: "SONEDE"})
    ];
    const day = d => { const x = new Date(now); x.setHours(0, 0, 0, 0); return x.getTime() + d * 24 * H; };
    const S = (id, net, gov, place, d, h1, h2, why, lat, lng) => ({id, net, gov, place, starts_at: day(d) + h1 * H, ends_at: day(d) + h2 * H, why, lat, lng});
    const scheduled = [
      S(1, "elec", "Tunis", "El Menzah / El Manar", 1, 9, 13, "Maintenance du réseau HTA", 36.84, 10.15),
      S(2, "water", "Sfax", "Sfax Sud", 1, 8, 16, "Remplacement de canalisations", 34.72, 10.73),
      S(3, "elec", "Nabeul", "Kelibia", 2, 10, 14, "Élagage et contrôle des lignes", 36.847, 11.094),
      S(4, "water", "Bizerte", "Ras Jebel", 3, 7.5, 15, "Raccordement d'une nouvelle conduite", 37.217, 10.12),
      S(5, "elec", "Sousse", "Sahloul", 4, 8, 12, "Remplacement d'un transformateur", 35.836, 10.59),
      S(6, "water", "Gabès", "Gabès Ouest", 5, 9, 17, "Nettoyage du réservoir", 33.88, 10.07)
    ];
    return {incidents, scheduled};
  }

  const CACHE = "ap_cache_v3", TTL = 45e3;
  const readCache = () => { try { const c = JSON.parse(sessionStorage.getItem(CACHE)); return c && Date.now() - c.at < TTL ? c : null; } catch (e) { return null; } };
  const writeCache = c => { try { sessionStorage.setItem(CACHE, JSON.stringify(c)); } catch (e) {} };
  const API_OK = typeof location !== "undefined" && location.protocol.startsWith("http");

  async function getJSON(url) { const r = await fetch(url); if (!r.ok) throw new Error(r.status); return r.json(); }

  /* Renvoie {incidents, scheduled, online}. Utilise le cache (< 45 s) sauf si fresh. */
  async function load(opts) {
    opts = opts || {};
    if (!opts.fresh) { const c = readCache(); if (c) return c; }
    if (API_OK) {
      try {
        const [incidents, scheduled] = await Promise.all([getJSON("/api/incidents"), getJSON("/api/scheduled")]);
        const res = {incidents, scheduled, online: true, at: Date.now()};
        writeCache(res); return res;
      } catch (e) { /* serveur indisponible : données de démonstration */ }
    }
    const d = demo();
    return {incidents: d.incidents, scheduled: d.scheduled, online: false, at: Date.now()};
  }
  function invalidate() { try { sessionStorage.removeItem(CACHE); } catch (e) {} }

  function nearestGov(lat, lng) {
    let best = null, d = 1e9;
    for (const [g, c] of Object.entries(GOV)) { const x = (c[0] - lat) ** 2 + (c[1] - lng) ** 2; if (x < d) { d = x; best = g; } }
    return best;
  }
  // state : depuis la phase 3 ; status : données de démonstration hors ligne
  const isActive = i => i.src !== "ai" && (i.state ? !["resolved", "rejected", "forecast"].includes(i.state) : i.status !== "Résolu");

  root.APData = {GOV, SRC, LEVEL, NET, H, demo, load, invalidate, nearestGov, isActive};
})(typeof window !== "undefined" ? window : globalThis);
