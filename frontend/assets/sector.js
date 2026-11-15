/* Pages « Électricité & STEG » et « Eau & SONEDE » : même logique, réseau donné par <body data-net>. */
(async function () {
  const net = document.body.dataset.net;
  const {GOV, LEVEL} = APData;
  const $ = id => document.getElementById(id);

  async function draw(fresh) {
    const d = await APData.load({fresh});
    const mine = d.incidents.filter(i => i.net === net);
    const act = mine.filter(APData.isActive);
    APSite.count($("kA"), act.length);
    APSite.count($("kH"), act.filter(i => i.level === "high").length);
    APSite.count($("kU"), act.reduce((s, i) => s + (i.users || 0), 0));
    const sch = d.scheduled.filter(s => s.net === net);
    APSite.count($("kS"), sch.length);
    APSite.live(d.online);

    const top = act.slice().sort((a, b) => ({high: 3, mid: 2, low: 1}[b.level] - {high: 3, mid: 2, low: 1}[a.level]) || b.t - a.t).slice(0, 8);
    $("list").innerHTML = top.length ? top.map(i => APSite.itemHTML(i, true)).join("") : '<div class="empty">Aucun incident actif sur ce réseau.</div>';
    $("sched").innerHTML = sch.length ? sch.slice(0, 5).map(s => `
      <a class="item ${net === "water" ? "water" : ""}" href="${APSite.href("/interruptions")}">
        <h4>${AP.esc(s.place)}, ${AP.esc(s.gov)}</h4><p>${APSite.schedRange(s)}</p><p>${AP.esc(s.why)}</p>
        <span class="tag t-scheduled">Programmée · officielle</span></a>`).join("") : '<div class="empty">Aucune interruption programmée.</div>';

    // Incidents par gouvernorat
    const by = {};
    act.forEach(i => { by[i.gov] = by[i.gov] || {n: 0, u: 0, high: 0}; by[i.gov].n++; by[i.gov].u += i.users || 0; if (i.level === "high") by[i.gov].high++; });
    const rows = Object.entries(by).sort((a, b) => b[1].n - a[1].n || b[1].u - a[1].u);
    $("govs").innerHTML = rows.length ? rows.map(([g, v]) => `<tr><td><b>${g}</b></td><td>${v.n}</td><td>${v.u}</td>
      <td>${v.high ? `<span class="pill" style="background:${LEVEL.high[1]}">${v.high} élevé${v.high > 1 ? "s" : ""}</span>` : "—"}</td>
      <td><a href="${APSite.href("/carte?net=" + net + "&gov=" + encodeURIComponent(g))}">Voir</a></td></tr>`).join("")
      : '<tr><td colspan="5" class="empty">Aucun incident actif.</td></tr>';
    return d;
  }

  async function risk(d) {
    const wx = await APAI.weather(GOV);
    const r = APAI.assessAll(GOV, wx.data, d.incidents).filter(x => x.net === net).sort((a, b) => b.score - a.score).slice(0, 6);
    $("risk").innerHTML = r.map(x => `<tr><td><b>${x.gov}</b></td>
      <td style="min-width:150px"><b style="color:${LEVEL[x.level][1]}">${x.score}/100</b><div class="meter"><i style="width:${x.score}%;background:${LEVEL[x.level][1]}"></i></div></td>
      <td>${x.factors.length ? AP.esc(x.factors[0].detail) : "Aucun facteur aggravant"}</td></tr>`).join("");
    $("riskNote").textContent = wx.simulated ? "Météo simulée : l'API Open-Meteo n'a pas répondu. Les indices sont indicatifs."
      : "Météo du jour : Open-Meteo. Indice expliqué facteur par facteur sur la page AquaPulse AI.";
  }

  const d = await draw(false);
  risk(d);
  APSite.realtime(() => draw(true));
})();
