/* AquaPulse TN — utilitaires communs : session, appels API, garde d'accès */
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
    if (data && Array.isArray(data.detail) && data.detail.length) {
      const d = data.detail[0];
      if (d.msg && d.msg.startsWith('Value error, ')) return d.msg.slice(13);
      const f = d.loc ? d.loc[d.loc.length - 1] : '';
      return 'Vérifiez le champ « ' + (FIELD[f] || f) + ' ».';
    }
    return 'Erreur ' + status;
  }

  async function api(path, opts = {}) {
    const headers = {};
    if (opts.body !== undefined) headers['Content-Type'] = 'application/json';
    const s = session();
    if (s && opts.auth !== false) headers.Authorization = 'Bearer ' + s.token;
    let r;
    try {
      r = await fetch(path, {method: opts.method || 'GET', headers,
        body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined});
    } catch (e) { throw Object.assign(new Error('Serveur injoignable.'), {status: 0}); }
    let data = null;
    try { data = await r.json(); } catch (e) {}
    if (!r.ok) {
      if ((r.status === 401 || (r.status === 403 && path === '/api/me')) && s && opts.auth !== false) setSession(null);
      throw Object.assign(new Error(message(data, r.status)), {status: r.status, data});
    }
    return data;
  }

  function logout(to) { setSession(null); location.href = to || '/login'; }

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

  const fmt = ms => new Date(ms).toLocaleString(window.APi18n ? APi18n.locale() : 'fr-FR', {day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit'});
  const ago = ms => { const m = Math.round((Date.now() - ms) / 60000); return m < 60 ? `il y a ${Math.max(m, 0)} min` : m < 1440 ? `il y a ${Math.round(m / 60)} h` : `il y a ${Math.round(m / 1440)} j`; };

  let toastTimer;
  function toast(msg, isError) {
    let t = document.getElementById('toast');
    if (!t) { t = document.createElement('div'); t.id = 'toast'; t.className = 'toast'; document.body.appendChild(t); }
    t.textContent = msg; t.classList.toggle('err', !!isError); t.style.display = 'block';
    clearTimeout(toastTimer); toastTimer = setTimeout(() => t.style.display = 'none', 3600);
  }

  // Écoute les événements temps réel ; relance la connexion si elle tombe
  function live(onEvent) {
    let ws;
    const open = () => {
      try {
        ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws');
        ws.onmessage = ev => { try { const m = JSON.parse(ev.data); if (m.type !== 'hello') onEvent(m); } catch (e) {} };
        ws.onclose = () => setTimeout(open, 5000);
        ws.onerror = () => { try { ws.close(); } catch (e) {} };
      } catch (e) {}
    };
    open();
  }

  return {esc, session, setSession, homeFor, api, logout, safeNext, guard, fmt, ago, toast, live};
})();
