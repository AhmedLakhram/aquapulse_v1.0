/* EcoAlert TN — utilitaires communs : session, appels API, garde d'accès */
const AP = (() => {
  const KEY = 'ap_session';
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const session = () => { try { return JSON.parse(localStorage.getItem(KEY)); } catch (e) { return null; } };
  const setSession = s => { try { s ? localStorage.setItem(KEY, JSON.stringify(s)) : localStorage.removeItem(KEY); } catch (e) {} };
  const homeFor = role => role === 'admin' ? '/admin' : (role === 'steg' || role === 'sonede') ? '/agent' : '/';

  const FIELD = {email: 'e-mail', password: 'mot de passe', name: 'nom', matricule: 'matricule', org: 'organisme',
    lat: 'latitude', lng: 'longitude', place: 'lieu', kind: 'type', gov: 'gouvernorat', description: 'description',
    status: 'statut', eta: 'délai', why: 'motif', note: 'note', starts_at: 'début', ends_at: 'fin', type: 'type'};

  function message(data, status) {
    if (data && typeof data.detail === 'string') return data.detail;
    if (data && data.detail && typeof data.detail.message === 'string') return data.detail.message;
    if (data && Array.isArray(data.detail) && data.detail.length) {
      const d = data.detail[0];
      if (d.msg && d.msg.startsWith('Value error, ')) return d.msg.slice(13);
      const f = d.loc ? d.loc[d.loc.length - 1] : '';
      return 'Vérifiez le champ « ' + (FIELD[f] || f) + ' ».';
    }
    return 'Erreur ' + status;
  }

  // Jeton d'accès valable 15 min ; le jeton de renouvellement est dans un cookie HttpOnly (illisible ici).
  // Un seul renouvellement à la fois, partagé par les appels qui échouent en même temps.
  let refreshing = null;
  function refresh() {
    if (!refreshing) {
      refreshing = fetch('/api/auth/refresh', {method: 'POST', credentials: 'include'})
        .then(r => r.ok ? r.json() : null)
        .then(d => { const s = session(); if (d && s) { setSession({token: d.token, user: d.user}); return true; } return false; })
        .catch(() => false)
        .finally(() => { refreshing = null; });
    }
    return refreshing;
  }

  // opts.file : envoie un fichier brut (photo) ; opts.blob : renvoie le fichier reçu (photo protégée)
  async function api(path, opts = {}, retried = false) {
    const headers = {};
    if (opts.body !== undefined) headers['Content-Type'] = 'application/json';
    if (opts.file) headers['Content-Type'] = opts.file.type || 'application/octet-stream';
    const s = session();
    if (s && opts.auth !== false) headers.Authorization = 'Bearer ' + s.token;
    let r;
    try {
      r = await fetch(path, {method: opts.method || 'GET', headers, credentials: 'include',
        body: opts.file || (opts.body !== undefined ? JSON.stringify(opts.body) : undefined)});
    } catch (e) { throw Object.assign(new Error('Serveur injoignable.'), {status: 0}); }
    let data = null;
    if (opts.blob && r.ok) return r.blob();
    try { data = await r.json(); } catch (e) {}
    if (r.status === 401 && s && opts.auth !== false && !retried && await refresh()) return api(path, opts, true);
    if (!r.ok) {
      if ((r.status === 401 || (r.status === 403 && path === '/api/me')) && s && opts.auth !== false) setSession(null);
      throw Object.assign(new Error(message(data, r.status)), {status: r.status, data});
    }
    return data;
  }

  async function logout(to) {
    try { await fetch('/api/auth/logout', {method: 'POST', credentials: 'include'}); } catch (e) {}
    setSession(null); location.href = to || '/login';
  }

  // n'autorise que des chemins internes (évite les redirections vers un autre site)
  function safeNext(n) { return (n && n.startsWith('/') && !n.startsWith('//') && !n.startsWith('/\\')) ? n : null; }

  // Vérifie auprès du serveur que la session est valide et que le rôle convient
  async function guard(roles) {
    const back = '/login?next=' + encodeURIComponent(location.pathname);
    if (!session()) { location.replace(back); return null; }
    try {
      const me = await api('/api/me');
      if (!roles.includes(me.role)) { location.replace(homeFor(me.role)); return null; }
      return me;
    } catch (e) {
      // Session expirée, compte suspendu ou supprimé : on l'efface, sinon /login nous renverrait ici en boucle
      if (e.status === 401 || e.status === 403) setSession(null);
      location.replace(back); return null;
    }
  }

  const fmt = ms => new Date(ms).toLocaleString(typeof APi18n !== "undefined" ? APi18n.locale() : 'fr-FR', {day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit'});
  const ago = ms => { const m = Math.round((Date.now() - ms) / 60000); return m < 60 ? `il y a ${Math.max(m, 0)} min` : m < 1440 ? `il y a ${Math.round(m / 60)} h` : `il y a ${Math.round(m / 1440)} j`; };

  let toastTimer;
  function toast(msg, isError) {
    let t = document.getElementById('toast');
    if (!t) { t = document.createElement('div'); t.id = 'toast'; t.className = 'toast'; document.body.appendChild(t); }
    t.textContent = msg; t.classList.toggle('err', !!isError); t.style.display = 'block';
    clearTimeout(toastTimer); toastTimer = setTimeout(() => t.style.display = 'none', 3600);
  }

  // Écoute les événements temps réel ; relance la connexion si elle tombe.
  // Connecté : le jeton est envoyé dans un message (jamais dans l'URL), puis renvoyé régulièrement
  // car il expire au bout de 15 minutes. opts.nets / opts.govs : ne recevoir que ces réseaux / gouvernorats.
  const CONTROL = ['hello', 'auth', 'subscribed'];
  function live(onEvent, opts = {}) {
    let ws, timer, retried = false;
    const sendAuth = () => {
      const s = session();
      if (s && ws && ws.readyState === 1) ws.send(JSON.stringify({type: 'auth', token: s.token}));
    };
    const open = () => {
      try {
        ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws');
        ws.onopen = () => {
          sendAuth();
          if (opts.nets || opts.govs) ws.send(JSON.stringify({type: 'subscribe', nets: opts.nets || [], govs: opts.govs || []}));
          clearInterval(timer); timer = setInterval(sendAuth, 5 * 60 * 1000);
        };
        ws.onmessage = async ev => {
          let m; try { m = JSON.parse(ev.data); } catch (e) { return; }
          if (m.type === 'auth' && !m.ok && session() && !retried) {      // jeton expiré : on le renouvelle une fois
            retried = true; if (await refresh()) sendAuth();
            return;
          }
          if (m.type === 'auth' && m.ok) retried = false;
          if (!CONTROL.includes(m.type)) onEvent(m);
        };
        ws.onclose = () => { clearInterval(timer); setTimeout(open, 5000); };
        ws.onerror = () => { try { ws.close(); } catch (e) {} };
      } catch (e) {}
    };
    open();
  }

  // Affiche les photos protégées : <img data-src="/api/attachments/…/file"> → chargées avec la session
  const photoCache = new Map();
  async function photos(rootEl) {
    for (const img of (rootEl || document).querySelectorAll('img[data-src]')) {
      const src = img.dataset.src; img.removeAttribute('data-src');
      try {
        if (!photoCache.has(src)) photoCache.set(src, URL.createObjectURL(await api(src, {blob: true})));
        img.src = photoCache.get(src);
      } catch (e) { img.alt = 'Photo indisponible'; }
    }
  }
  const PHOTO_TYPES = ['image/jpeg', 'image/png', 'image/webp'];
  function checkPhoto(f) {
    if (!f) return null;
    if (!PHOTO_TYPES.includes(f.type)) return 'Format non accepté : photo JPEG, PNG ou WebP uniquement';
    if (f.size > 8 * 1024 * 1024) return 'Photo trop lourde (8 Mo au maximum)';
    return null;
  }

  return {esc, session, setSession, homeFor, api, logout, safeNext, guard, fmt, ago, toast, live, photos, checkPhoto};
})();
