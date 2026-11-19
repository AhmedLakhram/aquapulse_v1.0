/* EcoAlert TN — en-tête, pied de page et comportements communs du site public.
   À charger après common.js et data.js, dans <head> (sans defer) : l'en-tête est inséré
   immédiatement, sans clignotement. */
const APSite = (() => {
  const FILE = location.protocol === "file:";
  // Hors serveur (fichier ouvert directement), les liens pointent vers les fichiers .html
  const ROUTES = {"/": "index.html", "/carte": "carte.html", "/electricite": "electricite.html", "/eau": "eau.html",
    "/ia": "ia.html", "/interruptions": "interruptions.html", "/a-propos": "apropos.html", "/login": "login.html", "/green-impact": "green.html"};
  const href = p => { if (!FILE) return p; const [path, qs] = p.split("?"); return (ROUTES[path] || path.slice(1)) + (qs ? "?" + qs : ""); };

  const NAV = [["accueil", "/", "Accueil"], ["carte", "/carte", "Carte nationale"], ["elec", "/electricite", "Électricité & STEG"],
    ["water", "/eau", "Eau & SONEDE"], ["ia", "/ia", "EcoAlert AI"], ["sched", "/interruptions", "Interruptions"], ["green", "/green-impact", "Green Impact"], ["about", "/a-propos", "À propos"]];

  const LOGO = `<svg viewBox="-20 -20 40 40" aria-hidden="true"><rect x="-20" y="-20" width="40" height="40" rx="9" fill="#e70013"/><circle r="15" fill="#fff"/><path d="M9.09 -6.62A11.25 11.25 0 1 0 9.09 6.62A9.0 9.0 0 1 1 9.09 -6.62ZM-3.75 0.00 L0.91 -1.52 L0.91 -6.42 L3.80 -2.45 L8.46 -3.97 L5.58 -0.00 L8.46 3.97 L3.80 2.45 L0.91 6.42 L0.91 1.52Z" fill="#e70013"/></svg>`;   // drapeau tunisien (loi organique 99-56)

  function header(active) {
    const nav = NAV.map(([k, p, l]) => `<a href="${href(p)}" class="${k === active ? "on" : ""}"${k === active ? ' aria-current="page"' : ""}>${l}</a>`).join("");
    const html = `
<div class="util"><div class="wrap">
  <span class="live off" id="liveDot"><i></i><span id="liveTxt">Connexion…</span></span>
  <span class="hide-s">Urgence vitale : Protection civile <b>198</b> · SAMU <b>190</b></span>
  <span class="sp"></span>
  <span id="langSlot"></span>
  <a href="${href("/interruptions")}" class="hide-s">Coupures programmées</a>
  <a href="${href("/login?tab=agent")}">Espace professionnel</a>
</div></div>
<header class="hdr" id="hdr"><div class="wrap">
  <a class="logo" href="${href("/")}">${LOGO}<span>Eco<em>Alert</em></span><small>TN</small></a>
  <nav class="nav" id="nav" aria-label="Navigation principale">${nav}</nav>
  <div class="hdr-acts">
    <span id="acct"></span>
    <a class="btn sm" href="${href("/carte?report=1")}">+ Signaler</a>
    <button class="burger" aria-label="Menu" aria-expanded="false" onclick="APSite.menu(this)">☰</button>
  </div>
</div></header>`;
    const el = document.currentScript;
    el.insertAdjacentHTML("beforebegin", html);
    account();
    addEventListener("scroll", () => document.getElementById("hdr").classList.toggle("scrolled", scrollY > 8), {passive: true});
  }

  function menu(b) {
    const n = document.getElementById("nav"); const open = n.classList.toggle("open");
    b.setAttribute("aria-expanded", open); b.textContent = open ? "✕" : "☰";
  }

  const ROLE = {citizen: "Citoyen", steg: "Agent STEG", sonede: "Agent SONEDE", admin: "Administrateur"};
  function account() {
    const box = document.getElementById("acct");
    const s = typeof AP !== "undefined" && AP.session();
    if (!s || !s.user) { box.innerHTML = `<a class="btn line sm hide-m" href="${href("/login?next=" + encodeURIComponent(location.pathname))}">Connexion</a>`; return; }
    const staff = s.user.role !== "citizen";
    box.innerHTML = `<span class="hide-m" style="display:inline-flex;gap:8px;align-items:center">
      <span style="font-size:13.5px;color:var(--muted)">${AP.esc(s.user.name || "")}<br><b style="color:var(--navy)">${ROLE[s.user.role] || ""}</b></span>
      ${staff ? `<a class="btn navy sm" href="${AP.homeFor(s.user.role)}">Mon espace</a>` : ""}
      <button class="btn line sm" onclick="AP.logout('${href("/")}')">Déconnexion</button></span>`;
  }

  function footer() {
    const html = `
<footer class="ftr"><div class="wrap">
  <div class="cols">
    <div><a class="logo" href="${href("/")}">${LOGO}<span>Eco<em>Alert</em> TN</span></a>
      <p>Plateforme de suivi en temps réel des coupures d'électricité et d'eau en Tunisie, entre citoyens, agents STEG et SONEDE.</p></div>
    <div><h4>Suivre</h4><a href="${href("/carte")}">Carte nationale</a><a href="${href("/interruptions")}">Interruptions programmées</a><a href="${href("/ia")}">Prévisions EcoAlert AI</a><a href="${href("/green-impact")}">Green Impact</a></div>
    <div><h4>Réseaux</h4><a href="${href("/electricite")}">Électricité & STEG</a><a href="${href("/eau")}">Eau & SONEDE</a><a href="${href("/carte?report=1")}">Signaler un incident</a></div>
    <div><h4>Comptes</h4><a href="${href("/login?tab=citizen")}">Créer un compte citoyen</a><a href="${href("/login?tab=agent")}">Demande de compte agent</a><a href="${href("/login")}">Connexion</a><a href="${href("/a-propos")}">À propos</a><a href="${href("/mobile-app")}">Application Android</a></div>
  </div>
  <div class="bottom"><span>© ${new Date().getFullYear()} EcoAlert TN · Projet de démonstration</span>
    <span>Données cartographiques © OpenStreetMap · Météo : Open-Meteo</span></div>
</div></footer>`;
    document.currentScript.insertAdjacentHTML("beforebegin", html);
  }

  /* Préchargement des pages au survol + règles de spéculation (navigation quasi instantanée) */
  function prefetch() {
    const done = new Set();
    const go = a => {
      const u = a.getAttribute("href");
      if (!u || done.has(u) || u.startsWith("http") || u.startsWith("#") || u.startsWith("javascript")) return;
      done.add(u); const l = document.createElement("link"); l.rel = "prefetch"; l.href = u; document.head.appendChild(l);
    };
    document.addEventListener("pointerover", e => { const a = e.target.closest && e.target.closest("a[href]"); if (a) go(a); }, {passive: true});
    document.addEventListener("touchstart", e => { const a = e.target.closest && e.target.closest("a[href]"); if (a) go(a); }, {passive: true});
    if (HTMLScriptElement.supports && HTMLScriptElement.supports("speculationrules")) {
      const s = document.createElement("script"); s.type = "speculationrules";
      s.textContent = JSON.stringify({prefetch: [{source: "document", where: {href_matches: "/*"}, eagerness: "moderate"}]});
      document.head.appendChild(s);
    }
  }

  /* Apparition progressive des blocs au défilement */
  function reveal() {
    const els = document.querySelectorAll(".reveal");
    if (!("IntersectionObserver" in window)) { els.forEach(e => e.classList.add("in")); return; }
    const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), {rootMargin: "0px 0px -40px 0px"});
    els.forEach(e => io.observe(e));
  }

  /* Compteur animé */
  function count(el, to) {
    if (!el) return;
    const from = +el.dataset.v || 0; el.dataset.v = to;
    if (matchMedia("(prefers-reduced-motion: reduce)").matches || from === to) { el.textContent = to; return; }
    const t0 = performance.now(), d = 700;
    const step = t => { const x = Math.min(1, (t - t0) / d); el.textContent = Math.round(from + (to - from) * (1 - (1 - x) ** 3)); if (x < 1) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  }

  /* Partenaires envisagés (aucun partenariat officiel n'existe à ce stade).
     Ajouter un logo : déposer le fichier dans assets/img/partenaires/ (WebP ou PNG, ≈ 100×100 px)
     puis indiquer son nom en 4e position, ex. ["ONAS", "Office…", "#2f7d4f", "partenaires/onas.webp"].
     N'ajouter un logo officiel qu'avec l'accord écrit de l'organisme (cahier des charges §12).
     Si le fichier est absent, le sigle coloré s'affiche à la place. */
  const PARTNERS = [
    ["STEG", "Société Tunisienne de l'Électricité et du Gaz", "#b57600", "logo-steg.webp"],
    ["SONEDE", "Société Nationale d'Exploitation et de Distribution des Eaux", "#08868b", "logo-sonede.webp"],
    ["TT", "Tunisie Telecom · alertes SMS", "#1c5fa8", "logo-tt.webp"],
    ["ONAS", "Office National de l'Assainissement", "#2f7d4f"],
    ["INM", "Institut National de la Météorologie", "#3b7bd6"],
    ["ANME", "Agence Nationale pour la Maîtrise de l'Énergie", "#5b8c1a"],
    ["ONPC", "Office National de la Protection Civile", "#c8372d"],
    ["MIME", "Ministère de l'Industrie, des Mines et de l'Énergie", "#0a2540"],
    ["MARHP", "Ministère de l'Agriculture, des Ressources Hydrauliques et de la Pêche", "#4a7a2c"],
    ["CRDA", "Commissariats Régionaux au Développement Agricole", "#7a5a1f"],
    ["ANPE", "Agence Nationale de Protection de l'Environnement", "#2e9e5b"],
    ["Ooredoo", "Opérateur mobile · diffusion d'alertes", "#c41230"],
    ["Orange TN", "Opérateur mobile · diffusion d'alertes", "#e66a00"],
    ["Municipalités", "Communes et gouvernorats", "#5f7184"]
  ];
  function partners(el, reverse, subset) {
    const list = subset ? PARTNERS.filter(p => subset.includes(p[0])) : PARTNERS;
    const tiles = list.map(([m, n, c, logo]) => `<div class="pt">${logo
      ? `<img class="logo-img" src="/static/assets/img/${logo}" alt="Logo ${m}" width="46" height="46" loading="lazy" onerror="this.outerHTML='<div class=&quot;mono&quot; style=&quot;background:${c}&quot;>${m.length > 7 ? m.slice(0, 3) + "." : m}</div>'">`
      : `<div class="mono" style="background:${c}">${m.length > 7 ? m.slice(0, 3) + "." : m}</div>`}<div><b>${m}</b><small>${n}</small></div></div>`).join("");
    el.classList.add("partners"); if (reverse) el.classList.add("rev");
    el.innerHTML = `<div class="track">${tiles}${tiles.replace(/<div class="pt">/g, '<div class="pt" aria-hidden="true">')}</div>`;
  }

  /* Indicateur « en direct » de la barre utilitaire */
  function live(online, txt) {
    const d = document.getElementById("liveDot"), t = document.getElementById("liveTxt");
    if (!d) return;
    d.classList.toggle("off", !online);
    t.textContent = txt || (online ? "Données en direct · " + new Date().toLocaleTimeString((typeof APi18n !== "undefined" ? APi18n.locale() : "fr-FR"), {hour: "2-digit", minute: "2-digit"}) : "Mode démonstration hors ligne");
  }

  /* Abonnement temps réel : recharge les données à chaque événement du serveur */
  function realtime(onChange) {
    if (FILE || typeof AP === "undefined") return;
    AP.live(m => { if (m.type !== "notification") APData.invalidate(); onChange(m); });
  }

  function itemHTML(i, link) {
    const L = APData.LEVEL[i.level] || APData.LEVEL.low;
    const tag = `<span class="tag t-${i.src}">${APData.SRC[i.src]}</span><span class="tag" style="background:${L[1]}">${L[0]}</span>`;
    const cls = `item ${i.net === "water" ? "water" : ""} ${i.src === "ai" ? "ai" : ""}`;
    const inner = `<h4>${i.net === "elec" ? "⚡" : "💧"} ${AP.esc(i.kind)}</h4><p>${AP.esc(i.place)}, ${AP.esc(i.gov)} · ${AP.ago(i.t)}${i.users ? " · " + i.users + " foyers/utilisateurs" : ""}</p>${tag}`;
    return link ? `<a class="${cls}" href="${href("/carte?focus=" + i.id)}">${inner}</a>` : `<div class="${cls}">${inner}</div>`;
  }

  function schedRange(s) {
    const o = {weekday: "long", day: "numeric", month: "long"};
    return new Date(s.starts_at).toLocaleDateString((typeof APi18n !== "undefined" ? APi18n.locale() : "fr-FR"), o) + " · " +
      new Date(s.starts_at).toLocaleTimeString((typeof APi18n !== "undefined" ? APi18n.locale() : "fr-FR"), {hour: "2-digit", minute: "2-digit"}) + " → " +
      new Date(s.ends_at).toLocaleTimeString((typeof APi18n !== "undefined" ? APi18n.locale() : "fr-FR"), {hour: "2-digit", minute: "2-digit"});
  }

  document.addEventListener("DOMContentLoaded", () => { prefetch(); reveal(); });
  return {header, footer, menu, href, partners, count, live, realtime, reveal, itemHTML, schedRange, PARTNERS, FILE};
})();
