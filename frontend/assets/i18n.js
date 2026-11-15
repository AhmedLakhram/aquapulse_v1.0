/* AquaPulse TN — langues (français par défaut, arabe avec mise en page de droite à gauche).

   Chargé dans <head>, sans defer, sur toutes les pages.
   - Le dictionnaire arabe (i18n-ar.js) n'est téléchargé QUE si l'arabe est choisi (Green IT).
   - Les textes sont traduits à l'affichage, y compris ceux ajoutés plus tard par JavaScript
     (listes d'incidents, messages, fenêtres de la carte), grâce à un MutationObserver.
   - Le choix est mémorisé dans le navigateur. Changer de langue recharge la page.
   - Pour exclure un élément de la traduction : attribut translate="no" (ex. noms propres, codes).

   Étape suivante prévue (frontend React) : i18next avec des clés au lieu de phrases. */
const APi18n = (() => {
  const KEY = "ap_lang";
  const LANGS = {fr: {label: "Français", dir: "ltr", locale: "fr-FR"}, ar: {label: "العربية", dir: "rtl", locale: "ar-TN"}};
  let lang = "fr";
  try { lang = localStorage.getItem(KEY) || "fr"; } catch (e) {}
  if (!LANGS[lang]) lang = "fr";
  const qs = new URLSearchParams(location.search).get("lang");     // lien direct : ?lang=ar
  if (qs && LANGS[qs]) { lang = qs; try { localStorage.setItem(KEY, qs); } catch (e) {} }

  const root = document.documentElement;
  root.lang = lang;
  root.dir = LANGS[lang].dir;

  if (lang === "ar") {
    // Chargement synchrone du dictionnaire avant l'affichage : pas de clignotement en français.
    const here = document.currentScript && document.currentScript.src;
    const src = here ? here.replace(/i18n\.js(\?.*)?$/, "i18n-ar.js") : "/static/assets/i18n-ar.js";
    document.write(`<script src="${src}"><\/script>`);
  }

  const ATTRS = ["placeholder", "title", "aria-label", "alt"];
  const SKIP = new Set(["SCRIPT", "STYLE", "NOSCRIPT", "CODE", "PRE", "TEXTAREA"]);
  const norm = s => s.replace(/\s+/g, " ").trim();
  const esc = s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  let termRe = null;


  /** Traduit une chaîne (renvoie l'original si aucune traduction n'est connue). */
  function t(s) {
    if (lang === "fr" || !s || !/[A-Za-zÀ-ÿ]/.test(s)) return s;
    const D = window.AP_I18N_AR;
    if (!D) return s;
    const k = norm(s);
    const lead = s.match(/^\s*/)[0], trail = s.match(/\s*$/)[0];
    if (D.text[k] !== undefined) return lead + D.text[k] + trail;
    for (const [re, rep] of D.patterns) {
      if (re.test(k)) return lead + k.replace(re, rep) + trail;
    }
    let out = s;
    // Phrases composées (« Lac 2, Tunis · il y a 3 h ») : remplacement des termes connus
    if (!termRe) {
      const keys = Object.keys(D.terms).sort((a, b) => b.length - a.length).map(esc);
      termRe = keys.length ? new RegExp(`(^|[^A-Za-zÀ-ÿ])(${keys.join("|")})(?=$|[^A-Za-zÀ-ÿ])`, "g") : null;
    }
    out = D.inline.reduce((acc, [re, rep]) => acc.replace(re, rep), out);
    if (termRe) out = out.replace(termRe, (m, pre, w) => pre + D.terms[w]);
    return out;
  }

  /** Une <option> sans attribut value envoie son texte au serveur : on fige la valeur d'origine
      (française) avant de traduire le texte affiché. Sinon un statut serait enregistré en arabe. */
  function setText(n, v) {
    const p = n.parentElement;
    if (p && p.tagName === "OPTION" && !p.hasAttribute("value")) p.setAttribute("value", n.data.trim());
    n.data = v;
  }

  function skip(el) {
    for (let e = el; e && e !== root; e = e.parentElement) {
      if (SKIP.has(e.tagName) || e.getAttribute("translate") === "no" || e.isContentEditable) return true;
    }
    return false;
  }

  function translateNode(node) {
    if (node.nodeType === 3) {
      if (node.parentElement && !skip(node.parentElement)) {
        const v = t(node.data);
        if (v !== node.data) setText(node, v);
      }
      return;
    }
    if (node.nodeType !== 1 || skip(node)) return;
    for (const a of ATTRS) {
      if (node.hasAttribute(a)) { const v = t(node.getAttribute(a)); if (v !== node.getAttribute(a)) node.setAttribute(a, v); }
    }
    if (node.tagName === "INPUT" && (node.type === "submit" || node.type === "button") && node.value) node.value = t(node.value);
    const w = document.createTreeWalker(node, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
    for (let n = w.nextNode(); n; n = w.nextNode()) {
      if (n.nodeType === 1) {
        for (const a of ATTRS) if (n.hasAttribute(a)) { const v = t(n.getAttribute(a)); if (v !== n.getAttribute(a)) n.setAttribute(a, v); }
      } else if (n.parentElement && !skip(n.parentElement)) {
        const v = t(n.data); if (v !== n.data) setText(n, v);
      }
    }
  }

  function start() {
    if (lang !== "ar") return;
    document.title = t(document.title);
    translateNode(document.body);
    new MutationObserver(ms => {
      for (const m of ms) {
        if (m.type === "characterData") translateNode(m.target);
        else if (m.type === "attributes") translateNode(m.target);
        else m.addedNodes.forEach(translateNode);
      }
    }).observe(document.body, {childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS});
  }

  function set(l) {
    if (!LANGS[l]) return;
    try { localStorage.setItem(KEY, l); } catch (e) {}
    const u = new URL(location.href); u.searchParams.delete("lang");
    location.replace(u.toString());
  }

  /** Bouton de changement de langue. Dans l'en-tête s'il existe (#langSlot), sinon en bas de l'écran. */
  function button() {
    const other = lang === "ar" ? "fr" : "ar";
    const b = document.createElement("button");
    b.type = "button";
    b.className = "lang-btn";
    b.setAttribute("translate", "no");
    b.lang = other;
    b.textContent = LANGS[other].label;
    b.setAttribute("aria-label", other === "ar" ? "التبديل إلى العربية" : "Passer en français");
    b.onclick = () => set(other);
    const slot = document.getElementById("langSlot");
    if (slot) slot.appendChild(b); else { b.classList.add("floating"); document.body.appendChild(b); }
  }

  document.addEventListener("DOMContentLoaded", () => { button(); start(); });

  return {
    lang: () => lang,
    locale: () => LANGS[lang].locale,
    dir: () => LANGS[lang].dir,
    t, set,
  };
})();
