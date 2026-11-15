/* AquaPulse TN — double authentification (agents STEG/SONEDE et administrateur).
   Ajoute un bouton « Sécurité » dans la barre du haut et une fenêtre pour activer ou désactiver la protection.
   À charger après common.js. Tous les textes sont aussi dans i18n-ar.js. */
(() => {
  const esc = AP.esc;
  const css = document.createElement('style');
  css.textContent = `
.mfa-ov{position:fixed;inset:0;background:rgba(8,25,45,.55);display:none;align-items:center;justify-content:center;z-index:3500;padding:14px}
.mfa-ov.show{display:flex}
.mfa-box{background:#fff;border-radius:14px;width:500px;max-width:100%;padding:20px;max-height:92vh;overflow:auto}
.mfa-box h3{color:var(--navy);margin-bottom:8px}
.mfa-box ol{margin:8px 0 12px;padding-inline-start:20px;line-height:1.6;font-size:14px}
.mfa-key{display:block;font-family:monospace;font-size:16px;letter-spacing:2px;background:#f2f6fa;border:1px solid var(--line);border-radius:8px;padding:10px;margin:6px 0;word-break:break-all;direction:ltr;text-align:center;user-select:all}
.mfa-acts{display:flex;gap:8px;justify-content:flex-end;margin-top:14px;flex-wrap:wrap}
[hidden]{display:none!important}`;
  document.head.appendChild(css);

  const ov = document.createElement('div');
  ov.className = 'mfa-ov';
  ov.innerHTML = `<div class="mfa-box" role="dialog" aria-modal="true" aria-labelledby="mfaTitle">
    <h3 id="mfaTitle">Double authentification</h3>
    <div class="msg" id="mfaMsg"></div>
    <div id="mfaBody"></div>
    <div class="mfa-acts"><button class="btn sec" type="button" id="mfaClose">Fermer</button></div>
  </div>`;
  document.body.appendChild(ov);
  const $ = id => document.getElementById(id);
  const say = (t, k) => { $('mfaMsg').textContent = t; $('mfaMsg').className = 'msg ' + (k || ''); };
  const close = () => ov.classList.remove('show');
  $('mfaClose').onclick = close;
  ov.addEventListener('click', e => { if (e.target === ov) close(); });

  function renderOff() {
    $('mfaBody').innerHTML = `
      <p class="muted">Elle protège votre compte : en plus du mot de passe, un code à 6 chiffres affiché par une application sur votre téléphone est demandé à chaque connexion. Recommandée pour tous les comptes professionnels.</p>
      <div class="mfa-acts"><button class="btn" type="button" id="mfaStart">Activer</button></div>`;
    $('mfaStart').onclick = start;
  }

  async function start() {
    try {
      const r = await AP.api('/api/auth/mfa/setup', {method: 'POST'});
      $('mfaBody').innerHTML = `
        <ol>
          <li>Installez une application d'authentification sur votre téléphone (Google Authenticator, Microsoft Authenticator, FreeOTP…).</li>
          <li>Ajoutez un compte en saisissant cette clé :</li>
        </ol>
        <code class="mfa-key">${esc(r.secret.replace(/(.{4})/g, '$1 ').trim())}</code>
        <p class="fine">Sur le téléphone : <a href="${esc(r.otpauth_uri)}">ouvrir directement dans l'application</a>. Ne communiquez jamais cette clé.</p>
        <div class="field"><label for="mfaCode">3. Saisissez le code affiché par l'application</label>
          <input id="mfaCode" type="text" inputmode="numeric" autocomplete="one-time-code" maxlength="6" placeholder="6 chiffres" dir="ltr"></div>
        <div class="mfa-acts"><button class="btn" type="button" id="mfaConfirm">Confirmer</button></div>`;
      $('mfaConfirm').onclick = async () => {
        try {
          await AP.api('/api/auth/mfa/enable', {method: 'POST', body: {code: $('mfaCode').value.trim()}});
          say('Double authentification activée. Le code sera demandé à votre prochaine connexion.', 'ok');
          renderOn();
        } catch (e) { say(e.message, 'err'); }
      };
      say('');
    } catch (e) { say(e.message, 'err'); }
  }

  function renderOn() {
    $('mfaBody').innerHTML = `
      <p><span class="tag t-active">Active</span> Un code est demandé à chaque connexion à ce compte.</p>
      <p class="muted" style="margin-top:10px">Pour la désactiver, confirmez avec votre mot de passe et un code. Téléphone perdu : demandez à l'administrateur de la retirer.</p>
      <div class="grid2">
        <div class="field"><label for="mfaPwd">Mot de passe</label><input id="mfaPwd" type="password" autocomplete="current-password"></div>
        <div class="field"><label for="mfaOff">Code</label><input id="mfaOff" type="text" inputmode="numeric" autocomplete="one-time-code" maxlength="6" placeholder="6 chiffres" dir="ltr"></div>
      </div>
      <div class="mfa-acts"><button class="btn danger" type="button" id="mfaDisable">Désactiver</button></div>`;
    $('mfaDisable').onclick = async () => {
      try {
        await AP.api('/api/auth/mfa/disable', {method: 'POST', body: {password: $('mfaPwd').value, code: $('mfaOff').value.trim()}});
        say('Double authentification désactivée.', 'ok');
        renderOff();
      } catch (e) { say(e.message, 'err'); }
    };
  }

  async function open() {
    say('');
    ov.classList.add('show');
    try { const r = await AP.api('/api/auth/mfa'); r.enabled ? renderOn() : renderOff(); }
    catch (e) { $('mfaBody').innerHTML = ''; say(e.message, 'err'); }
  }

  // Bouton dans la barre du haut, juste avant « Déconnexion »
  const logoutBtn = document.querySelector('header .btn[onclick^="AP.logout"]');
  if (logoutBtn) {
    const b = document.createElement('button');
    b.className = 'btn ghost'; b.type = 'button'; b.textContent = 'Sécurité';
    b.title = 'Double authentification';
    b.onclick = open;
    logoutBtn.before(b);
  }
  window.APmfa = {open};
})();
