/* Runsheet, template 1 "Depot". Renders every view from window.OPS_DATA. No libraries. */
(function () {
  'use strict';

  const D = window.OPS_DATA;
  if (!D) { document.body.textContent = 'The data file did not load.'; return; }
  const C = D.copy;
  const S = D.settings;
  const $ = (id) => document.getElementById(id);
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  const EASE = 'cubic-bezier(0.23, 1, 0.32, 1)';

  /* Icons: Tabler outline paths. "|" separates the paths of one icon. Stroke width is set once in CSS. */
  const ICONS = {
    dashboard: 'M5 4h4a1 1 0 0 1 1 1v6a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1m0 12h4a1 1 0 0 1 1 1v2a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1v-2a1 1 0 0 1 1-1m10-4h4a1 1 0 0 1 1 1v6a1 1 0 0 1-1 1h-4a1 1 0 0 1-1-1v-6a1 1 0 0 1 1-1m0-8h4a1 1 0 0 1 1 1v2a1 1 0 0 1-1 1h-4a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1',
    inbox: 'M4 6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z|M4 13h3l3 3h4l3-3h3',
    truck: 'M5 17a2 2 0 1 0 4 0a2 2 0 1 0-4 0m10 0a2 2 0 1 0 4 0a2 2 0 1 0-4 0|M5 17H3V6a1 1 0 0 1 1-1h9v12m-4 0h6m4 0h2v-6h-8m0-5h5l3 5',
    snowflake: 'm10 4l2 1l2-1|M12 2v6.5l3 1.72m2.928-3.952l.134 2.232l1.866 1.232|m20.66 7l-5.629 3.25l.01 3.458m4.887.56L18.062 15.5l-.134 2.232|m20.66 17l-5.629-3.25l-2.99 1.738M14 20l-2-1l-2 1|M12 22v-6.5l-3-1.72m-2.928 3.952L5.938 15.5l-1.866-1.232|m3.34 17l5.629-3.25l-.01-3.458m-4.887-.56L5.938 8.5l.134-2.232|m3.34 7l5.629 3.25l2.99-1.738',
    fileCheck: 'M14 3v4a1 1 0 0 0 1 1h4|M17 21H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h7l5 5v11a2 2 0 0 1-2 2|m9 15l2 2l4-4',
    receipt: 'M5 21V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16l-3-2l-2 2l-2-2l-2 2l-2-2zM9 7h6m-6 4h6m-2 4h2',
    checklist: 'M9.615 20H7a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v8m-3 5l2 2l4-4M9 8h4m-4 4h2',
    certificate: 'M12 15a3 3 0 1 0 6 0a3 3 0 1 0-6 0|M13 17.5V22l2-1.5l2 1.5v-4.5|M10 19H5a2 2 0 0 1-2-2V7c0-1.1.9-2 2-2h14a2 2 0 0 1 2 2v10a2 2 0 0 1-1 1.73M6 9h12M6 12h3m-3 3h2',
    coins: 'M9 14c0 1.657 2.686 3 6 3s6-1.343 6-3s-2.686-3-6-3s-6 1.343-6 3|M9 14v4c0 1.656 2.686 3 6 3s6-1.344 6-3v-4M3 6c0 1.072 1.144 2.062 3 2.598s4.144.536 6 0S15 7.072 15 6s-1.144-2.062-3-2.598s-4.144-.536-6 0S3 4.928 3 6|M3 6v10c0 .888.772 1.45 2 2|M3 11c0 .888.772 1.45 2 2',
    settings: 'M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 0 0 2.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 0 0 1.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 0 0-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 0 0-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 0 0-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 0 0-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 0 0 1.066-2.573c-.94-1.543.826-3.31 2.37-2.37c1 .608 2.296.07 2.572-1.065|M9 12a3 3 0 1 0 6 0a3 3 0 0 0-6 0',
    code: 'm7 8l-4 4l4 4m10-8l4 4l-4 4M14 4l-4 16',
    cpu: 'M5 6a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1z|M9 9h6v6H9zm-6 1h2m-2 4h2m5-11v2m4-2v2m7 5h-2m2 4h-2m-5 7v-2m-4 2v-2',
    cloud: 'M6.657 18C4.085 18 2 15.993 2 13.517s2.085-4.482 4.657-4.482c.393-1.762 1.794-3.2 3.675-3.773c1.88-.572 3.956-.193 5.444 1c1.488 1.19 2.162 3.007 1.77 4.769h.99c1.913 0 3.464 1.56 3.464 3.486s-1.551 3.487-3.465 3.487H6.657',
    user: 'M8 7a4 4 0 1 0 8 0a4 4 0 0 0-8 0M6 21v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2',
    ok: 'M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0|m9 12l2 2l4-4',
    warn: 'M12 9v4m-1.637-9.409L2.257 17.125a1.914 1.914 0 0 0 1.636 2.871h16.214a1.914 1.914 0 0 0 1.636-2.87L13.637 3.59a1.914 1.914 0 0 0-3.274 0M12 16h.01',
    danger: 'M3 12a9 9 0 1 0 18 0a9 9 0 0 0-18 0m9-4v4m0 4h.01',
    clock: 'M3 12a9 9 0 1 0 18 0a9 9 0 0 0-18 0|M12 7v5l3 3',
    dashed: 'M8.56 3.69a9 9 0 0 0-2.92 1.95M3.69 8.56A9 9 0 0 0 3 12m.69 3.44a9 9 0 0 0 1.95 2.92m2.92 1.95A9 9 0 0 0 12 21m3.44-.69a9 9 0 0 0 2.92-1.95m1.95-2.92A9 9 0 0 0 21 12m-.69-3.44a9 9 0 0 0-1.95-2.92m-2.92-1.95A9 9 0 0 0 12 3',
    x: 'M18 6L6 18M6 6l12 12',
    chevR: 'm9 6l6 6l-6 6',
    dots: 'M4 12a1 1 0 1 0 2 0a1 1 0 1 0-2 0m7 0a1 1 0 1 0 2 0a1 1 0 1 0-2 0m7 0a1 1 0 1 0 2 0a1 1 0 1 0-2 0',
    pause: 'M6 6a1 1 0 0 1 1-1h2a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1zm8 0a1 1 0 0 1 1-1h2a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1h-2a1 1 0 0 1-1-1z',
    play: 'M7 4v16l13-8z',
    undo: 'm9 14l-4-4l4-4|M5 10h11a4 4 0 1 1 0 8h-1',
    lock: 'M5 13a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2z|M11 16a1 1 0 1 0 2 0a1 1 0 0 0-2 0m-3-5V7a4 4 0 1 1 8 0v4',
    search: 'M3 10a7 7 0 1 0 14 0a7 7 0 1 0-14 0m18 11l-6-6',
    pencil: 'M4 20h4L18.5 9.5a2.828 2.828 0 1 0-4-4L4 16zm9.5-13.5l4 4',
    sun: 'M8 12a4 4 0 1 0 8 0a4 4 0 1 0-8 0|M3 12h1m8-9v1m8 8h1m-9 8v1M5.6 5.6l.7.7m12.1-.7l-.7.7m0 11.4l.7.7m-12.1-.7l-.7.7',
    moon: 'M12 3h.393a7.5 7.5 0 0 0 7.92 12.446A9 9 0 1 1 12 2.992z',
    collapse: 'M4 6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2zm5-2v16|m15 10l-2 2l2 2',
    mail: 'M3 7a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z|m3 7l9 6l9-6',
    wifiOff: 'M12 18h.01m-2.838-2.828a4 4 0 0 1 5.656 0m-8.485-2.829a7.96 7.96 0 0 1 3.864-2.14m4.163.155a8 8 0 0 1 3.287 2M3.515 9.515A12 12 0 0 1 7.059 7.06m3.101-.92a12 12 0 0 1 10.325 3.374M3 3l18 18',
    fileOff: 'm3 3l18 18M7 3h7l5 5v7m0 4a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5',
    refresh: 'M20 11A8.1 8.1 0 0 0 4.5 9M4 5v4h4m-4 4a8.1 8.1 0 0 0 15.5 2m.5 4v-4h-4',
    fileUnknown: 'M14 3v4a1 1 0 0 0 1 1h4|M17 21H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h7l5 5v11a2 2 0 0 1-2 2m-5-4v.01|M12 14a1.5 1.5 0 1 0-1.14-2.474',
  };
  const icon = (name, cls) => '<svg class="ic' + (cls ? ' ' + cls : '') + '" viewBox="0 0 24 24" aria-hidden="true">' +
    (ICONS[name] || ICONS.dashed).split('|').map((d) => '<path d="' + d + '"/>').join('') + '</svg>';

  /* Formatting. Every helper returns a string, never undefined, null or NaN. */
  const has = (v) => v !== null && v !== undefined && v !== '' && !(typeof v === 'number' && Number.isNaN(v));
  const or = (v, fallback) => (has(v) ? v : fallback);
  const esc = (v) => String(has(v) ? v : '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const NOT_STATED = 'Not stated';
  const num = (n) => (has(n) ? Number(n).toLocaleString('en-AU') : '');
  const moneyFmt = new Intl.NumberFormat('en-AU', { style: 'currency', currency: or(D.meta.currency, 'AUD') });
  const aud = (n) => (has(n) ? moneyFmt.format(n) : '');
  const pct = (n) => (has(n) ? Math.round(n * 100) + '%' : '');
  const deg = (n) => (has(n) ? Number(n).toFixed(1) + ' °C' : 'No reading');
  const plural = (n, one, many) => n + ' ' + (n === 1 ? one : many);
  const sum = (arr, f) => arr.reduce((t, x) => t + (Number(f(x)) || 0), 0);
  const mins = (t) => { const m = /(\d{1,2}):(\d{2})/.exec(or(t, '')); return m ? m[1] * 60 + Number(m[2]) : null; };
  const hhmm = (m) => String(Math.floor(m / 60) % 24).padStart(2, '0') + ':' + String(m % 60).padStart(2, '0');
  const clone = (x) => JSON.parse(JSON.stringify(x));

  /* Tiers and status. Colour never stands alone: each mark carries an icon and a word. */
  const TIER = Object.fromEntries(D.tiers.map((t) => [t.id, t]));
  const TIER_ICON = { rule: 'code', local: 'cpu', large: 'cloud', person: 'user' };
  const tierLabel = (id) => or(TIER[id] && TIER[id].label, or(id, ''));
  const tierMark = (id) => (has(id)
    ? '<span class="tier tier-' + esc(id) + '"><span class="tier-sw"></span>' + icon(TIER_ICON[id]) + esc(tierLabel(id)) + '</span>'
    : '');
  const tierPath = (ids) => '<span class="path">' + (ids || []).map(tierMark).join(icon('chevR')) + '</span>';

  const ST_ICON = { ok: 'ok', warn: 'warn', danger: 'danger', mute: 'dashed', info: 'clock' };
  const st = (kind, word, ic) => '<span class="st st-' + kind + '">' + icon(ic || ST_ICON[kind]) + esc(word) + '</span>';
  const KIND = {
    booking: { auto: 'ok', escalated: 'ok', review: 'warn', duplicate: 'mute' },
    run: { ok: 'ok', late: 'warn', alert: 'danger' },
    reefer: { ok: 'ok', breach: 'danger', silent: 'warn' },
    pod: { matched: 'ok', mismatch: 'warn', unreadable: 'danger', missing: 'danger' },
    invoice: { matched: 'ok', mismatch: 'danger', blocked: 'warn', missing: 'warn' },
    compliance: { expired: 'danger', soon: 'warn', upcoming: 'info', ok: 'ok' },
    integration: { ok: 'ok', retrying: 'warn', down: 'danger' },
  };
  const SPECIAL_ICON = { silent: 'wifiOff', unreadable: 'fileUnknown', missing: 'fileOff', retrying: 'refresh' };
  const status = (group, key, words) => st((KIND[group] || {})[key] || 'mute', or(words && words[key], or(key, '')), SPECIAL_ICON[key]);

  const meter = (v, low) => '<span class="meter"><span class="meter-fill' + (low ? ' is-low' : '') + '" style="--v:' + Math.max(0, Math.min(1, Number(v) || 0)) + '"></span></span>';
  const conf = (v, low) => '<span class="conf">' + meter(v, low) + '<span>' + pct(v) + '</span></span>';

  /* State. In memory only. */
  const state = {
    queue: D.approvals.map((a) => a.id),
    drafts: {},
    editing: {},
    feed: D.feed.slice(),
    feedAt: 0,
    filter: 'all',
    query: '',
    playing: true,
    values: {},
    toggles: {},
    saved: null,
  };
  const numericSettings = S.thresholds.concat(S.routing);
  function loadSettings(from) {
    numericSettings.forEach((t) => { state.values[t.id] = from ? from.values[t.id] : t.value; });
    S.toggles.forEach((t) => { state.toggles[t.id] = from ? from.toggles[t.id] : !!t.on; });
  }
  loadSettings(null);

  /* Derived once from the arrays. */
  const dockets = (() => {
    const range = D.pods.expectedRange || [];
    const byNumber = new Map(D.pods.received.map((p) => [p.docket, p]));
    const out = [];
    for (let n = range[0]; n <= range[1]; n++) out.push(byNumber.get(n) || { docket: n, status: 'missing' });
    return out;
  })();
  const podIssues = dockets.filter((p) => p.status !== 'matched');
  const invoiceIssues = D.invoices.filter((i) => i.status !== 'matched');
  const complianceStatus = (days) => (!has(days) ? 'ok' : days < 0 ? 'expired' : days <= 14 ? 'soon' : days <= 30 ? 'upcoming' : 'ok');
  const compliance = D.compliance
    .map((c) => Object.assign({}, c, { status: complianceStatus(c.expiresInDays) }))
    .sort((a, b) => or(a.expiresInDays, Infinity) - or(b.expiresInDays, Infinity));
  const reviewBookings = D.bookings.filter((b) => b.status === 'review');
  const dwellLimit = () => state.values.dwell;

  function counts() {
    return {
      bookings: reviewBookings.length,
      runs: D.runs.filter((r) => r.status !== 'ok').length,
      'cold-chain': D.reefers.filter((r) => r.status !== 'ok').length,
      pods: podIssues.length,
      invoices: invoiceIssues.length,
      approvals: state.queue.length,
      review: desk.pending,
      manual: desk.manual,
      compliance: compliance.filter((c) => c.status === 'expired' || c.status === 'soon').length,
    };
  }

  /* View timers. Everything started by a view is stopped when the view is left. */
  const timers = new Set();
  const frames = new Set();
  const every = (fn, ms) => { const id = setInterval(fn, ms); timers.add(id); return id; };
  const later = (fn, ms) => { const id = setTimeout(() => { timers.delete(id); fn(); }, ms); timers.add(id); return id; };
  const stop = (id) => { clearInterval(id); clearTimeout(id); timers.delete(id); };
  function leaveView() {
    timers.forEach((id) => { clearInterval(id); clearTimeout(id); });
    timers.clear();
    frames.forEach((id) => cancelAnimationFrame(id));
    frames.clear();
  }

  /* Shell */
  const NAV_ICON = { inbox: 'mail', review: 'checklist', manual: 'warn', overview: 'dashboard', bookings: 'inbox', read: 'mail', runs: 'truck', 'cold-chain': 'snowflake', pods: 'fileCheck', invoices: 'receipt', approvals: 'checklist', compliance: 'certificate', cost: 'coins', settings: 'settings' };
  const TAB_ROUTES = ['inbox', 'review', 'manual', 'overview'];
  const MORE_LABEL = 'More';
  let current = '';

  const navLink = (n, cls) => '<a class="' + cls + '" href="#/' + esc(n.route) + '" data-route="' + esc(n.route) + '" data-label="' + esc(n.label) + '">' +
    icon(NAV_ICON[n.route]) + '<span class="nav-label">' + esc((cls === 'tab' && n.tab) || n.label) + '</span>' +
    '<span class="badge" data-badge="' + esc(n.route) + '" data-zero="1"><span class="badge-n"></span></span></a>';

  function buildShell() {
    $('brand-name').textContent = or(D.meta.product, '');
    $('brand-desc').textContent = or(D.meta.descriptor, '');
    $('site').textContent = or(D.meta.site, '');
    $('depot').textContent = or(D.meta.site, '').split(' depot')[0];
    $('clock').title = or(D.meta.today, '');
    $('tz').textContent = or(D.meta.timezone, '');
    $('chip').textContent = or(D.meta.sampleNote, '');
    $('nav').innerHTML = C.nav.map((n) => '<li>' + navLink(n, 'nav-link') + '</li>').join('') + '<li class="nav-ind" id="nav-ind" aria-hidden="true"></li>';
    const tabs = C.nav.filter((n) => TAB_ROUTES.includes(n.route));
    $('tabbar').innerHTML = tabs.map((n) => navLink(n, 'tab')).join('') +
      '<button class="tab" type="button" id="more-btn" aria-haspopup="dialog" aria-expanded="false">' + icon('dots') + '<span class="nav-label">' + MORE_LABEL + '</span></button>';
    $('sheet-title').textContent = MORE_LABEL;
    $('sheet-list').innerHTML = C.nav.filter((n) => !TAB_ROUTES.includes(n.route)).map((n) => '<li>' + navLink(n, 'nav-link') + '</li>').join('');
    $('drawer-close').innerHTML = icon('x');
    $('drawer-close').setAttribute('aria-label', 'Close panel');
    $('sheet-close').innerHTML = icon('x');
    $('sheet-close').setAttribute('aria-label', 'Close menu');
    $('rail-toggle').innerHTML = icon('collapse');
    setRail(window.matchMedia('(max-width: 1180px)').matches);
    $('rail-toggle').addEventListener('click', () => setRail(!document.body.classList.contains('rail')));
    paintTheme();
    $('theme-toggle').addEventListener('click', (e) => {
      const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
      const swap = () => {
        document.documentElement.dataset.theme = next;
        try { localStorage.setItem('runsheet-theme', next); } catch (err) { /* storage blocked: the choice lasts for this visit only */ }
        paintTheme(true);
      };
      if (!document.startViewTransition || reduced.matches) { swap(); return; }
      /* Circular reveal from the button: radius reaches the farthest corner. */
      const b = e.currentTarget.getBoundingClientRect();
      const x = b.left + b.width / 2;
      const y = b.top + b.height / 2;
      const r = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
      document.documentElement.classList.add('vt-theme');
      const vt = document.startViewTransition(swap);
      vt.ready.then(() => {
        document.documentElement.animate({ clipPath: ['circle(0px at ' + x + 'px ' + y + 'px)', 'circle(' + r + 'px at ' + x + 'px ' + y + 'px)'] },
          { duration: 450, easing: EASE, pseudoElement: '::view-transition-new(root)' });
      }).catch(() => {});
      vt.finished.finally(() => document.documentElement.classList.remove('vt-theme'));
    });
    $('more-btn').addEventListener('click', openSheet);
    $('sheet-close').addEventListener('click', closeSheet);
    $('drawer-close').addEventListener('click', () => closeDrawer());
    $('scrim').addEventListener('click', () => { closeDrawer(); closeSheet(); });
    $('sheet-list').addEventListener('click', (e) => { if (e.target.closest('a')) closeSheet(); });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') { closeDrawer(); closeSheet(); } });
  }

  function paintTheme(animate) {
    const dark = document.documentElement.dataset.theme === 'dark';
    const btn = $('theme-toggle');
    btn.innerHTML = icon(dark ? 'sun' : 'moon');
    if (animate && !reduced.matches) {
      btn.firstElementChild.animate([{ transform: 'rotate(-90deg) scale(0.6)', opacity: 0 }, { transform: 'none', opacity: 1 }], { duration: 260, easing: EASE });
    }
    btn.setAttribute('aria-pressed', String(dark));
    btn.setAttribute('aria-label', 'Dark mode');
    btn.title = dark ? 'Switch to light mode' : 'Switch to dark mode';
  }

  function setRail(on) {
    document.body.classList.toggle('rail', on);
    const btn = $('rail-toggle');
    btn.setAttribute('aria-pressed', String(on));
    btn.setAttribute('aria-label', on ? 'Show menu labels' : 'Collapse menu to icons');
    btn.title = btn.getAttribute('aria-label');
  }

  /* Clock: starts at meta.now and keeps running. The feed stamps new lines with it. */
  let clockSec = or(mins(D.meta.now), 0) * 60;
  const clockNow = () => hhmm(Math.floor(clockSec / 60));
  const paintClock = () => { const t = clockNow(); if ($('clock').textContent !== t) $('clock').textContent = t; };

  /* Counts that depend on the queue: nav badges, the header line, any live figure on the page. */
  function syncCounts() {
    const c = counts();
    document.querySelectorAll('[data-badge]').forEach((badge) => {
      const n = c[badge.dataset.badge] || 0;
      const inner = badge.firstElementChild;
      const before = Number(inner.textContent) || 0;
      if (before === n && badge.dataset.zero === (n ? '0' : '1')) return;
      inner.textContent = n ? String(n) : '';
      badge.dataset.zero = n ? '0' : '1';
      if (before && n && !reduced.matches) {
        inner.animate([{ transform: 'translateY(' + (n < before ? -10 : 10) + 'px)', opacity: 0 }, { transform: 'none', opacity: 1 }], { duration: 340, easing: EASE });
      }
    });
    document.querySelectorAll('a[data-route]').forEach((a) => {
      const n = c[a.dataset.route] || 0;
      a.setAttribute('aria-label', a.dataset.label + (n ? ', ' + n : ''));
      a.title = a.dataset.label;
    });
    document.querySelectorAll('[data-live="approvals"]').forEach((el) => { el.textContent = String(c.approvals); });
    const total = D.approvals.length;
    const cleared = total - c.approvals;
    $('queue-fill').style.transform = 'scaleX(' + (total ? cleared / total : 1) + ')';
    $('queue-text').innerHTML = '<b>' + cleared + '</b>/' + total + '&nbsp;<span class="queue-word">cleared</span>';
    $('queue-text').title = cleared + ' of ' + total + ' exceptions cleared';
    const line = $('queue-line');
    line.setAttribute('aria-label', 'Exception queue cleared today');
    line.setAttribute('aria-valuemax', String(total));
    line.setAttribute('aria-valuenow', String(cleared));
  }

  /* Drawer, sheet, toast */
  let drawerReturn = null;
  function openDrawer(parts, trigger) {
    drawerReturn = trigger || document.activeElement;
    $('drawer-kicker').innerHTML = parts.kicker || '';
    $('drawer-title').textContent = or(parts.title, '');
    $('drawer-body').innerHTML = parts.body || '';
    $('drawer-foot').innerHTML = parts.foot || '';
    $('drawer-body').scrollTop = 0;
    $('drawer').classList.add('open');
    $('scrim').classList.add('open');
    $('shell').inert = true;
    $('drawer-close').focus();
  }
  function closeDrawer(silent) {
    if (!$('drawer').classList.contains('open')) return;
    $('drawer').classList.remove('open');
    $('scrim').classList.remove('open');
    $('shell').inert = false;
    document.querySelectorAll('tr.is-open').forEach((r) => r.classList.remove('is-open'));
    if (!silent && drawerReturn && document.contains(drawerReturn)) drawerReturn.focus();
    drawerReturn = null;
  }
  function openSheet() {
    $('sheet').classList.add('open');
    $('scrim').classList.add('open');
    $('shell').inert = true;
    $('more-btn').setAttribute('aria-expanded', 'true');
    $('sheet-close').focus();
  }
  function closeSheet() {
    if (!$('sheet').classList.contains('open')) return;
    $('sheet').classList.remove('open');
    $('scrim').classList.remove('open');
    $('shell').inert = false;
    $('more-btn').setAttribute('aria-expanded', 'false');
  }

  let toastTimer = 0;
  function hideToast() { clearTimeout(toastTimer); $('toast').classList.remove('open'); }
  function toast(message, onUndo) {
    const el = $('toast');
    clearTimeout(toastTimer);
    el.innerHTML = '<span class="toast-msg">' + esc(message) + '</span>' + (onUndo
      ? '<button class="btn" type="button" id="toast-undo">' + icon('undo') + esc(C.buttons.undo) + '</button><span class="toast-bar"></span>'
      : '');
    if (onUndo) $('toast-undo').addEventListener('click', () => { hideToast(); onUndo(); });
    el.classList.add('open');
    toastTimer = setTimeout(hideToast, onUndo ? 5000 : 2600);
  }

  /* FLIP: rows that stay slide to their new place while the list changes. Transform only. */
  function flip(list, mutate) {
    const before = new Map(Array.from(list.children).map((el) => [el, el.getBoundingClientRect().top]));
    mutate();
    if (reduced.matches) return;
    Array.from(list.children).forEach((el) => {
      if (!before.has(el)) return;
      const dy = before.get(el) - el.getBoundingClientRect().top;
      if (dy) el.animate([{ transform: 'translateY(' + dy + 'px)' }, { transform: 'none' }], { duration: 300, easing: EASE });
    });
  }

  /* Count up once when a view is entered. */
  function countUp(root) {
    root.querySelectorAll('[data-count]').forEach((el) => {
      const target = Number(el.dataset.count) || 0;
      if (reduced.matches || !target) { el.textContent = String(target); return; }
      const start = performance.now();
      const step = (now) => {
        const t = Math.min(1, (now - start) / 650);
        el.textContent = String(Math.round(target * (1 - Math.pow(1 - t, 3))));
        if (t < 1) { const id = requestAnimationFrame(step); frames.add(id); }
      };
      el.textContent = '0';
      frames.add(requestAnimationFrame(step));
    });
  }

  const section = (title, inner, aside, note) => '<section class="sec"><div class="sec-head"><h2>' + esc(title) + '</h2>' + (aside || '') + '</div>' +
    (note ? '<p class="sec-note">' + esc(note) + '</p>' : '') + inner + '</section>';
  const stat = (label, value, sub, href, attrs) => (href ? '<a class="stat" href="' + href + '">' : '<div class="stat">') +
    '<span class="stat-label">' + esc(label) + '</span><span class="stat-num' + (attrs && attrs.md ? ' is-md' : '') + '"' + (attrs && attrs.count ? ' data-count="' + Number(value) + '"' : '') + (attrs && attrs.live ? ' data-live="' + attrs.live + '"' : '') + '>' + esc(value) + '</span>' +
    '<span class="stat-sub">' + esc(or(sub, '')) + '</span>' + (href ? '</a>' : '</div>');
  const table = (head, rows, cls, foot) => '<div class="tbl-wrap" tabindex="0"><table class="tbl' + (cls ? ' ' + cls : '') + '"><thead><tr>' +
    head.map((h) => '<th scope="col"' + (h[1] ? ' class="' + h[1] + '"' : '') + '>' + esc(h[0]) + '</th>').join('') + '</tr></thead><tbody>' + rows.join('') + '</tbody>' +
    (foot ? '<tfoot>' + foot + '</tfoot>' : '') + '</table></div>';

  /* ---------- Overview ---------- */
  const share = (v) => (v > 0 && v < 0.01 ? (v * 100).toFixed(1) + '%' : pct(v));
  const stepIndex = (id) => D.pipeline.findIndex((p) => p.id === id);

  /* The steps one booking really took, read from its status and tier. */
  function bookingPath(b) {
    const ids = ['intake', 'dedupe'];
    if (b.status !== 'duplicate') {
      ids.push('extract', 'validate');
      if (b.tier === 'large') ids.push('escalate');
      ids.push(b.status === 'review' ? 'approve' : 'tms');
    }
    return ids.map(stepIndex).filter((i) => i >= 0);
  }

  function tierSplitHtml() {
    const rows = D.cost.today;
    const steps = sum(rows, (r) => r.steps);
    const body = rows.map((r) => {
      const v = steps ? (Number(r.steps) || 0) / steps : 0;
      return '<tr class="tier-' + esc(r.tier) + '"><td>' + tierMark(r.tier) + '</td>' +
        '<td><span class="conf"><span class="meter"><span class="meter-fill" style="--v:' + (v > 0 ? Math.max(v, 0.015) : 0) + ';background:var(--tc)"></span></span><span>' + share(v) + '</span></span></td>' +
        '<td class="num">' + num(r.steps) + '</td><td class="num">' + num(r.tokens) + '</td><td class="num">' + aud(r.aud) + '</td></tr>';
    });
    const foot = '<tr><td>Total</td><td></td><td class="num">' + num(steps) + '</td><td class="num">' + num(sum(rows, (r) => r.tokens)) + '</td><td class="num">' + aud(sum(rows, (r) => r.aud)) + '</td></tr>';
    return table([['Step done by'], ['Share of steps'], ['Steps', 'num'], ['Tokens', 'num'], ['Cost', 'num']], body, 'wide', foot);
  }

  const FEED_MAX = 10;
  const feedRow = (f, fresh) => '<li class="feed-row' + (fresh ? ' is-new' : '') + '"><span class="feed-time">' + esc(f.time) + '</span><span>' + esc(f.text) + '</span>' + tierMark(f.tier) + '</li>';

  function pushFeed() {
    const list = $('feed-list');
    if (!list || !D.feedIncoming.length) return;
    const src = D.feedIncoming[state.feedAt % D.feedIncoming.length];
    state.feedAt++;
    const item = { time: clockNow(), tier: src.tier, text: src.text };
    state.feed.unshift(item);
    state.feed.length = Math.min(state.feed.length, FEED_MAX);
    list.insertAdjacentHTML('afterbegin', feedRow(item, true));
    const h = list.firstElementChild.offsetHeight;
    while (list.children.length > FEED_MAX) list.lastElementChild.remove();
    if (!reduced.matches) list.animate([{ transform: 'translateY(' + -h + 'px)' }, { transform: 'none' }], { duration: 420, easing: EASE });
  }

  let pipeToggle = null;
  function runPipeline() {
    const steps = Array.from($('pipe-steps').children);
    const token = $('pipe-token');
    const cap = $('pipe-caption');
    const btn = $('pipe-btn');
    let trip = 0;
    let pending = [];
    const wait = (fn, ms) => { pending.push(later(fn, ms)); };
    const halt = () => { pending.forEach(stop); pending = []; };

    function paint(path, reachedCount) {
      const reached = path.slice(0, reachedCount);
      const here = reached[reached.length - 1];
      steps.forEach((el, i) => {
        el.classList.toggle('on', i === here);
        el.classList.toggle('done', i !== here && reached.includes(i));
        el.classList.toggle('skip', i < here && !reached.includes(i));
      });
    }
    function place(i, mode) {
      const el = steps[i];
      if (!el) return;
      token.className = 'pipe-token show' + (mode ? ' ' + mode : '');
      token.style.transform = 'translate(' + el.offsetLeft + 'px,' + el.offsetTop + 'px)';
    }
    function captionStart(b) {
      cap.innerHTML = '<strong>' + esc(b.id) + '</strong><span>' + esc(b.customer) + '</span>';
    }
    function captionEnd(b, path) {
      const last = path[path.length - 1];
      const skipped = D.pipeline.filter((p, i) => i < last && !path.includes(i)).map((p) => p.label);
      cap.insertAdjacentHTML('beforeend', status('booking', b.status, C.bookingStatus) +
        (skipped.length ? '<span class="sub">Skipped: ' + esc(skipped.join(', ')) + '</span>' : ''));
    }
    function showStill() {
      const b = D.bookings[trip % D.bookings.length];
      if (!b) return;
      const path = bookingPath(b);
      token.className = 'pipe-token';
      paint(path, path.length);
      captionStart(b);
      captionEnd(b, path);
    }
    function start() {
      const b = D.bookings[trip % D.bookings.length];
      if (!b) return;
      trip++;
      const path = bookingPath(b);
      $('pipe-token-id').textContent = or(b.id, '');
      captionStart(b);
      paint(path, 1);
      place(path[0], 'jump');
      let t = 500;
      path.slice(1).forEach((target, k) => {
        const hop = target - path[k] > 1;
        const travel = hop ? 900 : 620;
        wait(() => place(target, hop ? 'hop' : ''), t);
        wait(() => paint(path, k + 2), t + travel);
        t += travel + 190;
      });
      wait(() => captionEnd(b, path), t);
      wait(() => { token.className = 'pipe-token'; }, t + 1400);
      wait(() => { paint([], 0); start(); }, t + 1700);
    }
    function label() {
      if (!btn) return;
      btn.innerHTML = icon(state.playing ? 'pause' : 'play') + esc(state.playing ? C.buttons.pause : C.buttons.play);
    }
    pipeToggle = () => {
      state.playing = !state.playing;
      halt();
      label();
      if (state.playing) { trip = Math.max(0, trip - 1); paint([], 0); start(); }
    };
    label();
    if (reduced.matches || !state.playing) showStill(); else start();
  }

  function viewOverview(main) {
    const total = D.bookings.length;
    const noPerson = D.bookings.filter((b) => (b.status === 'auto' || b.status === 'escalated') && b.tier !== 'person');
    const c = counts();
    const attention = D.runs.filter((r) => r.status !== 'ok');
    const missing = dockets.filter((p) => p.status === 'missing');
    const mismatched = invoiceIssues;
    const todayRows = D.cost.today;
    const steps = sum(todayRows, (r) => r.steps);
    const ruleSteps = sum(todayRows.filter((r) => r.tier === 'rule'), (r) => r.steps);

    main.innerHTML =
      '<section aria-label="Today in numbers"><div class="stats" style="--n:6">' +
        stat('Bookings in', total, plural(c.bookings, 'needs', 'need') + ' review', '#/bookings', { count: true }) +
        stat('Booked without a person', noPerson.length, total ? pct(noPerson.length / total) + ' of bookings' : '', '#/bookings', { count: true }) +
        stat('Approvals waiting', c.approvals, 'of ' + D.approvals.length + ' raised today', '#/approvals', { count: true, live: 'approvals' }) +
        stat('Runs needing attention', attention.length, 'of ' + D.runs.length + ' runs not on time', '#/runs', { count: true }) +
        stat('PODs missing', missing.length, missing.length ? 'Docket ' + missing.map((p) => p.docket).join(', ') : 'Sequence complete', '#/pods', { count: true }) +
        stat('Invoices not matching', mismatched.length, 'of ' + D.invoices.length + ' invoices', '#/invoices', { count: true }) +
      '</div></section>' +
      '<div class="ov"><div class="stack">' +
        section(C.headings.pipeline,
          '<div class="panel"><div class="pipe"><div class="pipe-track"><ol class="pipe-steps" id="pipe-steps" style="--n:' + D.pipeline.length + '">' +
            D.pipeline.map((p) => '<li class="pipe-step tier-' + esc(p.tier) + '"><span class="pipe-node"></span><span class="pipe-label">' + esc(p.label) + '</span>' + tierMark(p.tier) +
              (has(p.note) ? '<span class="pipe-note">' + esc(p.note) + '</span>' : '') + '<span class="pipe-skip">Skipped this time</span></li>').join('') +
          '</ol><div class="pipe-token" id="pipe-token" aria-hidden="true"><span class="pipe-token-id" id="pipe-token-id"></span><span class="pipe-token-in"></span></div></div></div>' +
          '<div class="pipe-caption" id="pipe-caption"></div></div>',
          reduced.matches ? '' : '<button class="btn" type="button" id="pipe-btn" data-act="pipe-toggle"></button>',
          'Each booking takes the cheapest path that works. The large model and a person are only called when needed.') +
        section(C.headings.tierSplit, tierSplitHtml(), '<span class="st st-info">' + icon('code') + esc(share(steps ? ruleSteps / steps : 0) + ' of steps. ' + C.headings.noModel) + '</span>') +
      '</div>' +
      section(C.headings.feed, '<div class="panel feed"><ul id="feed-list" aria-live="off">' + state.feed.map((f) => feedRow(f, false)).join('') + '</ul></div>') +
      '</div>';

    countUp(main);
    runPipeline();
    every(pushFeed, 5000);
  }

  /* ---------- Bookings ---------- */
  const FIELD_LABEL = { pickup: 'Pickup', delivery: 'Delivery', date: 'Date', window: 'Window', pallets: 'Pallets', weightKg: 'Weight (kg)', tempClass: 'Temperature', reference: 'Reference' };
  const UNSURE = ['Not stated', 'Not clear', 'None'];

  const PAGE = 12;
  function bookingRows() {
    const q = state.query.trim().toLowerCase();
    return D.bookings.filter((b) => (state.filter === 'all' || b.status === 'review') &&
      (!q || [b.id, b.customer, b.subject].join(' ').toLowerCase().includes(q)));
  }
  function bookingRowsHtml() {
    const rows = bookingRows();
    if (!rows.length) {
      const msg = state.query ? C.empty.search : C.empty.bookingsReview;
      return '<tr><td colspan="7"><div class="empty">' + icon('ok') + '<p>' + esc(msg) + '</p></div></td></tr>';
    }
    const pages = Math.ceil(rows.length / PAGE);
    state.page = Math.min(state.page || 0, pages - 1);
    return rows.slice(state.page * PAGE, state.page * PAGE + PAGE).map((b) => '<tr class="row-click' + (b.status === 'review' ? ' is-warn' : '') + '" data-act="open-booking" data-id="' + esc(b.id) + '">' +
      '<td class="nowrap"><button class="row-btn" type="button" data-act="open-booking" data-id="' + esc(b.id) + '">' + esc(b.id) + '</button><span class="sub">' + esc(b.receivedAt) + '</span></td>' +
      '<td>' + esc(b.customer) + '<span class="sub">' + esc(b.subject) + '</span></td>' +
      '<td>' + status('booking', b.status, C.bookingStatus) + '</td>' +
      '<td>' + conf(b.confidence, b.confidence < state.values.accept) + '</td>' +
      '<td>' + tierMark(b.tier) + '</td>' +
      '<td class="num">' + num(b.tokens) + '</td><td class="num">' + aud(b.costAud) + '</td></tr>').join('');
  }
  function paintBookings() {
    const body = $('booking-rows');
    if (body) body.innerHTML = bookingRowsHtml();
    const pager = $('booking-pager');
    if (pager) {
      const n = bookingRows().length;
      const from = state.page * PAGE;
      pager.hidden = n <= PAGE;
      pager.innerHTML = '<span>' + (from + 1) + ' to ' + Math.min(from + PAGE, n) + ' of ' + n + '</span><span class="pager-btns">' +
        '<button class="btn" type="button" data-act="page" data-v="-1"' + (from === 0 ? ' disabled' : '') + '>Prev</button>' +
        '<button class="btn" type="button" data-act="page" data-v="1"' + (from + PAGE >= n ? ' disabled' : '') + '>Next</button></span>';
    }
    document.querySelectorAll('[data-act="filter"]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.v === state.filter)));
  }
  function viewBookings(main) {
    const tokens = sum(D.bookings, (b) => b.tokens);
    const cost = sum(D.bookings, (b) => b.costAud);
    main.innerHTML =
      '<section aria-label="Bookings in numbers"><div class="stats" style="--n:4">' +
        stat('Bookings in today', D.bookings.length, plural(D.bookings.filter((b) => b.status === 'duplicate').length, 'duplicate', 'duplicates') + ' ignored', null, { count: true }) +
        stat(C.bookingStatus.review, reviewBookings.length, 'Waiting for a person', null, { count: true }) +
        stat('Tokens used', num(tokens), 'Across all bookings', null, { md: true }) +
        stat('Model cost', aud(cost), plural(D.bookings.filter((b) => b.tier === 'large').length, 'booking', 'bookings') + ' sent to the large model', null, { md: true }) +
      '</div></section>' +
      section('All bookings',
        table([['Booking'], ['Customer and subject'], ['Status'], ['Confidence'], ['Done by'], ['Tokens', 'num'], ['Cost', 'num']], ['<!--rows-->'], 'wide').replace('<tbody><!--rows-->', '<tbody id="booking-rows">') + '<nav class="pager" id="booking-pager" aria-label="Booking pages" hidden></nav>',
        '<div class="toolbar"><div class="seg" role="group" aria-label="Filter bookings">' +
          '<button type="button" data-act="filter" data-v="all">All ' + D.bookings.length + '</button>' +
          '<button type="button" data-act="filter" data-v="review">' + esc(C.bookingStatus.review) + ' ' + reviewBookings.length + '</button></div>' +
          '<label class="search">' + icon('search') + '<span class="vh">Search bookings</span><input type="search" id="booking-q" placeholder="Search customer or booking" value="' + esc(state.query) + '"></label></div>',
        'Select a booking to see the email beside the fields that were read from it.');
    paintBookings();
    countUp(main);
  }
  function openBooking(id, trigger) {
    const b = D.bookings.find((x) => x.id === id);
    if (!b) return;
    document.querySelectorAll('tr.is-open').forEach((r) => r.classList.remove('is-open'));
    const row = document.querySelector('tr[data-id="' + CSS.escape(id) + '"]');
    if (row) row.classList.add('is-open');
    const fields = Object.keys(FIELD_LABEL).map((k) => {
      const v = b.fields ? b.fields[k] : null;
      const unsure = !has(v) || UNSURE.includes(v);
      return '<dt>' + FIELD_LABEL[k] + '</dt><dd' + (unsure ? ' class="is-unsure"' : '') + '>' + esc(has(v) ? (typeof v === 'number' ? num(v) : v) : NOT_STATED) + '</dd>';
    }).join('');
    openDrawer({
      kicker: '<span>' + esc(b.id) + '</span><span>Received ' + esc(b.receivedAt) + '</span>',
      title: b.subject,
      body: (has(b.issue) ? '<div class="d-sec"><div class="callout">' + icon('warn') + '<span><strong>' + esc(or(C.bookingStatus[b.status], '')) + '</strong>' + esc(b.issue) + '</span></div></div>' : '') +
        '<div class="d-sec d-cols"><div><p class="d-label">Email from ' + esc(b.customer) + '</p><p class="email">' + esc(b.email) + '</p></div>' +
        '<div><p class="d-label">Fields read</p><dl class="dl">' + fields + '</dl></div></div>' +
        '<div class="d-sec"><p class="d-label">How it was handled</p><dl class="dl">' +
          '<dt>Status</dt><dd>' + status('booking', b.status, C.bookingStatus) + '</dd>' +
          '<dt>Done by</dt><dd>' + tierMark(b.tier) + '</dd>' +
          '<dt>Confidence</dt><dd>' + conf(b.confidence, b.confidence < state.values.accept) + '</dd>' +
          '<dt>Tokens</dt><dd>' + num(b.tokens) + '</dd>' +
          '<dt>Cost</dt><dd>' + aud(b.costAud) + '</dd></dl></div>',
    }, trigger);
  }

  /* ---------- Runs ---------- */
  function viewRuns(main) {
    const limit = dwellLimit();
    const rows = D.runs.map((r) => {
      const long = (Number(r.dwellMin) || 0) >= limit;
      return '<tr class="' + (r.status === 'alert' ? 'is-flag' : r.status === 'late' ? 'is-warn' : '') + '">' +
        '<td class="nowrap"><span class="strong">' + esc(r.id) + '</span><span class="sub">' + esc(r.kind) + '</span></td>' +
        '<td>' + esc(r.lane) + '</td>' +
        '<td>' + esc(r.vehicle) + '<span class="sub">' + esc(r.driver) + '</span></td>' +
        '<td><span class="conf">' + meter(r.progress) + '<span>' + pct(r.progress) + '</span></span></td>' +
        '<td class="num">' + num(r.stopsDone) + ' of ' + num(r.stopsTotal) + '</td>' +
        '<td class="num">' + esc(r.eta) + '</td>' +
        '<td>' + status('run', r.status, C.runStatus) + '<span class="sub">' + esc(r.statusNote) + '</span></td>' +
        '<td class="num">' + (long ? st('warn', num(r.dwellMin) + ' min') : num(r.dwellMin) + ' min') + '</td>' +
        '<td>' + (r.paperworkReady ? st('ok', 'Ready') : st('warn', 'Not ready')) + '</td></tr>';
    });
    const rs = D.runStops;
    const run = D.runs.find((r) => r.id === rs.runId) || {};
    const stops = rs.stops.map((s) => {
      const word = s.state === 'here' ? 'At this stop now' : s.state === 'next' ? 'Not reached' : 'Done';
      return '<li class="stop is-' + esc(s.state) + '"><span class="stop-node">' + esc(s.n) + '</span>' +
        '<div><span class="stop-place">' + esc(s.place) + '</span><div class="stop-meta"><span>' + esc(word) + '</span>' +
          (has(s.arrived) ? '<span>Arrived ' + esc(s.arrived) + '</span>' : '') + (has(s.left) ? '<span>Left ' + esc(s.left) + '</span>' : '') + '</div>' +
          (has(s.flag) ? st('warn', s.flag) : '') + '</div>' +
        '<span class="stop-dwell">' + (has(s.dwellMin) ? num(s.dwellMin) + ' min' + (s.state === 'here' ? ' so far' : '') : '') + '</span></li>';
    }).join('');
    main.innerHTML =
      '<section aria-label="Runs in numbers"><div class="stats" style="--n:4">' +
        stat('Runs on the road', D.runs.length, plural(sum(D.runs, (r) => r.stopsTotal), 'stop', 'stops') + ' planned', null, { count: true }) +
        stat(C.runStatus.alert, D.runs.filter((r) => r.status === 'alert').length, 'Temperature or sensor', null, { count: true }) +
        stat(C.runStatus.late, D.runs.filter((r) => r.status === 'late').length, 'Against the plan', null, { count: true }) +
        stat('Dwell over ' + limit + ' min', D.runs.filter((r) => (Number(r.dwellMin) || 0) >= limit).length, 'At the current stop', null, { count: true }) +
      '</div></section>' +
      section('All runs', table([['Run'], ['Lane'], ['Vehicle and driver'], ['Progress'], ['Stops', 'num'], ['ETA', 'num'], ['Status'], ['Dwell', 'num'], ['Paperwork']], rows, 'wide')) +
      section('Stops on ' + rs.runId, '<div class="panel"><ol class="stops">' + stops + '</ol></div>', status('run', run.status, C.runStatus),
        or(run.lane, '') + ', ' + or(run.vehicle, '') + ', ' + or(run.driver, '') + '. Dwell over ' + limit + ' min is flagged.');
    countUp(main);
  }

  /* ---------- Cold chain ---------- */
  const READ_START = mins('08:45'); /* first reading, from the comment on reefers in data.js */
  const READ_STEP = 5;
  const readTime = (i) => hhmm(READ_START + i * READ_STEP);

  function reeferChart(r) {
    const W = 560, H = 220, L = 46, R = 92, T = 12, B = 34;
    const s = r.series;
    const n = s.length;
    const vals = s.filter(has).concat([r.limitMin, r.limitMax].filter(has));
    const lo = Math.floor(Math.min.apply(null, vals) - 1);
    const hi = Math.ceil(Math.max.apply(null, vals) + 1);
    const x = (i) => L + (i * (W - L - R)) / (n - 1);
    const y = (v) => T + ((hi - v) * (H - T - B)) / (hi - lo);
    const f = (v) => v.toFixed(1);
    let out = '';
    const tickStep = Math.max(1, Math.ceil((hi - lo) / 4));
    for (let v = Math.ceil(lo / tickStep) * tickStep; v <= hi; v += tickStep) {
      out += '<line class="c-grid" x1="' + L + '" x2="' + (W - R) + '" y1="' + f(y(v)) + '" y2="' + f(y(v)) + '"/><text class="c-tick" x="' + (L - 8) + '" y="' + f(y(v) + 4) + '" text-anchor="end">' + v + '</text>';
    }
    out += '<text class="c-tick" x="' + (L - 8) + '" y="' + (T - 2) + '" text-anchor="end">°C</text>';
    for (let i = 0; i < n; i += 6) out += '<text class="c-tick" x="' + f(x(i)) + '" y="' + (H - B + 18) + '" text-anchor="middle">' + readTime(i) + '</text>';
    out += '<text class="c-tick" x="' + (W - R) + '" y="' + (H - 2) + '" text-anchor="end">Time, ' + esc(D.meta.timezone) + '</text>';
    out += '<line class="c-axis" x1="' + L + '" x2="' + (W - R) + '" y1="' + (H - B) + '" y2="' + (H - B) + '"/>';
    if (r.breach) {
      const bx = x(r.breach.startIndex), bw = x(r.breach.endIndex) - bx;
      out += '<rect class="c-breach" x="' + f(bx) + '" y="' + T + '" width="' + f(bw) + '" height="' + (H - T - B) + '"/>' +
        '<text class="c-label" x="' + f(bx + bw / 2) + '" y="' + (T + 12) + '" text-anchor="middle">' + num(r.breach.minutes) + ' min out of range</text>';
    }
    const gaps = [];
    s.forEach((v, i) => { if (!has(v)) { const g = gaps[gaps.length - 1]; if (g && g[1] === i - 1) g[1] = i; else gaps.push([i, i]); } });
    gaps.forEach((g) => {
      const gx = x(Math.max(0, g[0] - 1));
      const gw = x(g[1]) - gx;
      out += '<rect class="c-gap" x="' + f(gx) + '" y="' + T + '" width="' + f(gw) + '" height="' + (H - T - B) + '"/>' +
        '<text class="c-label" x="' + f(gx + gw) + '" y="' + (T + 12) + '" text-anchor="end">No signal</text>';
    });
    [['limitMax', 'Max'], ['limitMin', 'Min']].forEach((k) => {
      if (!has(r[k[0]])) return;
      const ly = y(r[k[0]]);
      out += '<line class="c-limit" x1="' + L + '" x2="' + (W - R) + '" y1="' + f(ly) + '" y2="' + f(ly) + '"/><text class="c-label" x="' + (W - R + 6) + '" y="' + f(ly + 4) + '">' + k[1] + ' ' + r[k[0]] + ' °C</text>';
    });
    const line = (from, to) => {
      let d = '', pen = false;
      for (let i = from; i <= to; i++) {
        if (!has(s[i])) { pen = false; continue; }
        d += (pen ? 'L' : 'M') + f(x(i)) + ' ' + f(y(s[i]));
        pen = true;
      }
      return d;
    };
    out += '<path class="c-line" d="' + line(0, n - 1) + '"/>';
    if (r.breach) out += '<path class="c-line c-line-bad" d="' + line(Math.max(0, r.breach.startIndex - 1), r.breach.endIndex) + '"/>';
    let last = n - 1;
    while (last > 0 && !has(s[last])) last--;
    const lx = f(x(last)), ly = f(y(s[last]));
    if (r.status === 'silent') out += '<circle class="c-dot c-dot-off" cx="' + lx + '" cy="' + ly + '" r="4"/>';
    else out += (reduced.matches ? '' : '<circle class="c-pulse" cx="' + lx + '" cy="' + ly + '" r="4"/>') + '<circle class="c-dot" cx="' + lx + '" cy="' + ly + '" r="4"/>';
    out += '<line class="c-cross" x1="0" x2="0" y1="' + T + '" y2="' + (H - B) + '"/>';
    return '<div class="chart" data-unit="' + esc(r.unit) + '"><svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + esc(r.unit + ' temperature from ' + readTime(0) + ' to ' + readTime(n - 1)) + '" data-l="' + L + '" data-r="' + R + '" data-w="' + W + '">' + out + '</svg>' +
      '<p class="chart-read" aria-live="polite">Point at the line to read a value.</p></div>';
  }

  function readChart(e) {
    const svg = e.target.closest && e.target.closest('.chart svg[data-w]');
    if (!svg) return;
    const chart = svg.parentNode;
    const r = D.reefers.find((u) => u.unit === chart.dataset.unit);
    if (!r) return;
    const box = svg.getBoundingClientRect();
    const W = Number(svg.dataset.w), L = Number(svg.dataset.l), R = Number(svg.dataset.r);
    const n = r.series.length;
    const px = ((e.clientX - box.left) / box.width) * W;
    const i = Math.max(0, Math.min(n - 1, Math.round(((px - L) / (W - L - R)) * (n - 1))));
    const cx = (L + (i * (W - L - R)) / (n - 1)).toFixed(1);
    const cross = svg.querySelector('.c-cross');
    cross.setAttribute('x1', cx);
    cross.setAttribute('x2', cx);
    chart.classList.add('is-reading');
    chart.querySelector('.chart-read').innerHTML = '<strong>' + readTime(i) + '</strong> ' + esc(deg(r.series[i]));
  }

  function viewColdChain(main) {
    const cards = D.reefers.map((r) => {
      let last = r.series.length - 1;
      while (last > 0 && !has(r.series[last])) last--;
      const run = D.runs.find((x) => x.id === r.run);
      const limitText = [has(r.limitMin) ? 'not below ' + r.limitMin + ' °C' : '', has(r.limitMax) ? 'not above ' + r.limitMax + ' °C' : ''].filter(Boolean).join(', ');
      const extra = r.breach ? 'Peak ' + deg(r.breach.peak) + ' for ' + num(r.breach.minutes) + ' min' : r.status === 'silent' ? 'Nothing received for ' + num(r.silentMin) + ' min' : 'Setpoint ' + deg(r.setpoint);
      const readings = r.series.map((v, i) => '<tr><td>' + readTime(i) + '</td><td class="num">' + esc(deg(v)) + '</td></tr>').join('');
      return '<article class="panel reefer"><div class="reefer-head"><div><h2 class="reefer-unit">' + esc(r.unit) + ' on ' + esc(r.run) + '</h2><span class="sub">' + esc(r.cargo) + (run ? ', ' + esc(run.driver) : '') + '. Keep ' + esc(limitText) + '.</span></div>' +
        status('reefer', r.status, C.reeferStatus) + '</div>' +
        '<p class="reefer-now">' + esc(deg(r.series[last])) + '<small>at ' + readTime(last) + '. ' + esc(extra) + '</small></p>' +
        reeferChart(r) +
        '<details class="readings"><summary>All ' + r.series.length + ' readings</summary>' + table([['Time'], ['Reading', 'num']], [readings]) + '</details></article>';
    }).join('');
    main.innerHTML =
      '<section aria-label="Cold chain in numbers"><div class="stats" style="--n:3">' +
        stat('Units reporting', D.reefers.length, 'One reading every ' + READ_STEP + ' min', null, { count: true }) +
        stat(C.reeferStatus.breach, D.reefers.filter((r) => r.status === 'breach').length, 'Excursion opened', null, { count: true }) +
        stat(C.reeferStatus.silent, D.reefers.filter((r) => r.status === 'silent').length, 'Alert after ' + state.values.heartbeat + ' min of silence', null, { count: true }) +
      '</div></section>' +
      '<div class="reefers">' + cards + '</div>';
    countUp(main);
  }

  /* ---------- PODs ---------- */
  function viewPods(main) {
    const cells = dockets.map((p) => '<li class="docket' + (p.status === 'missing' ? ' is-missing' : '') + '"><span class="docket-n">' + esc(p.docket) + '</span>' +
      status('pod', p.status, C.podStatus) + (has(p.ocrConfidence) ? conf(p.ocrConfidence, p.ocrConfidence < state.values.podRead) : '<span class="sub">No scan</span>') + '</li>').join('');
    const rows = podIssues.map((p) => '<tr class="' + (p.status === 'mismatch' ? 'is-warn' : 'is-flag') + '"><td class="strong">' + esc(p.docket) + '</td>' +
      '<td>' + esc(or(p.run, 'Not known')) + '<span class="sub">' + esc(or(p.customer, '')) + '</span></td>' +
      '<td>' + status('pod', p.status, C.podStatus) + '</td>' +
      '<td>' + (has(p.ocrConfidence) ? conf(p.ocrConfidence, p.ocrConfidence < state.values.podRead) : '') + '</td>' +
      '<td>' + esc(or(p.note, p.status === 'missing' ? 'Not in the sequence. Nothing received from the driver.' : '')) + '</td></tr>');
    const by = (k) => dockets.filter((p) => p.status === k).length;
    const range = D.pods.expectedRange;
    main.innerHTML =
      '<section aria-label="PODs in numbers"><div class="stats" style="--n:4">' +
        stat(C.podStatus.matched, by('matched'), 'of ' + dockets.length + ' expected', null, { count: true }) +
        stat(C.podStatus.missing, by('missing'), 'Found from the gap in the sequence', null, { count: true }) +
        stat(C.podStatus.unreadable, by('unreadable'), 'Sent to a person', null, { count: true }) +
        stat(C.podStatus.mismatch, by('mismatch'), 'Against the booking', null, { count: true }) +
      '</div></section>' +
      section('Docket sequence', '<ol class="dockets" style="--n:' + dockets.length + '">' + cells + '</ol>', null,
        'Dockets ' + range[0] + ' to ' + range[1] + '. A gap in the numbers is a missing POD. The bar is the scan reading confidence.') +
      section('Dockets that need a look', table([['Docket'], ['Run'], ['Status'], ['Scan confidence'], ['What was found']], rows, 'wide'));
    countUp(main);
  }

  /* ---------- Invoices ---------- */
  function viewInvoices(main) {
    const rows = D.invoices.map((i) => '<tr class="' + (i.status === 'mismatch' ? 'is-flag' : i.status === 'matched' ? '' : 'is-warn') + '">' +
      '<td class="nowrap strong">' + esc(or(i.id, 'None')) + '</td><td>' + esc(i.customer) + '</td><td>' + esc(i.run) + '</td>' +
      '<td class="num">' + aud(i.amountAud) + '</td><td>' + status('invoice', i.status, C.invoiceStatus) + '</td>' +
      '<td class="num">' + (has(i.diffAud) ? aud(i.diffAud) : '') + '</td><td>' + esc(or(i.note, '')) + '</td></tr>');
    const raised = D.invoices.filter((i) => has(i.id));
    const at = (k) => D.invoices.filter((i) => i.status === k);
    const foot = '<tr><td colspan="3">Total of ' + raised.length + ' invoices raised</td><td class="num">' + aud(sum(raised, (i) => i.amountAud)) + '</td><td></td><td class="num">' + aud(sum(D.invoices, (i) => i.diffAud)) + '</td><td></td></tr>';
    main.innerHTML =
      '<section aria-label="Invoices in numbers"><div class="stats" style="--n:4">' +
        stat(C.invoiceStatus.matched, at('matched').length, aud(sum(at('matched'), (i) => i.amountAud)), null, { count: true }) +
        stat(C.invoiceStatus.mismatch, at('mismatch').length, aud(sum(at('mismatch'), (i) => i.diffAud)) + ' difference', null, { count: true }) +
        stat(C.invoiceStatus.blocked, at('blocked').length, aud(sum(at('blocked'), (i) => i.amountAud)) + ' on hold', null, { count: true }) +
        stat(C.invoiceStatus.missing, at('missing').length, aud(sum(at('missing'), (i) => i.amountAud)) + ' not billed', null, { count: true }) +
      '</div></section>' +
      section('Each invoice against its run', table([['Invoice'], ['Customer'], ['Run'], ['Amount', 'num'], ['Status'], ['Difference', 'num'], ['Note']], rows, 'wide', foot), null,
        'Rules compare each invoice with the signed POD and the rate card. No model is used.');
    countUp(main);
  }

  /* ---------- Approvals ---------- */
  const apById = (id) => D.approvals.find((a) => a.id === id);
  const draftOf = (a) => or(state.drafts[a.id], a.proposed && a.proposed.draft);
  function apItem(a) {
    return '<li class="ap" data-id="' + esc(a.id) + '"><div><button class="ap-open" type="button" data-act="open-ap" data-id="' + esc(a.id) + '">' +
      '<span class="ap-meta"><span class="strong">' + esc(a.kind) + '</span><span>' + esc(a.id) + '</span><span>' + esc(a.related) + '</span><span>Raised ' + esc(a.createdAt) + '</span><span>Confidence ' + pct(a.confidence) + '</span></span>' +
      '<span class="ap-title">' + esc(a.title) + '</span><span class="ap-sum">' + esc(a.summary) + '</span></button>' +
      '<div class="ap-foot"><span>Proposed: <span class="strong">' + esc(a.proposed && a.proposed.action) + '</span></span>' + tierPath(a.tierPath) + '</div></div>' +
      '<div class="ap-acts"><button class="btn" type="button" data-act="reject" data-id="' + esc(a.id) + '">' + icon('x') + esc(C.buttons.reject) + '</button>' +
      '<button class="btn btn-primary" type="button" data-act="approve" data-id="' + esc(a.id) + '">' + icon('ok') + esc(C.buttons.approve) + '</button></div></li>';
  }
  const emptyQueue = () => '<div class="queue"><div class="empty">' + icon('ok') + '<p>' + esc(C.empty.approvals) + '</p></div></div>';
  const queuedApprovals = () => state.queue.map(apById).filter(Boolean);
  // The two figures beside the count follow the queue, so a cleared item stops counting as money at stake.
  function apFigures() {
    const box = $('queue-box');
    const nums = box ? box.closest('main').querySelectorAll('.stat-num') : [];
    if (nums.length < 3) return;
    nums[1].textContent = String(queuedApprovals().filter((a) => (a.tierPath || []).includes('large')).length);
    nums[2].textContent = aud(sum(queuedApprovals(), (a) => a.amountAud));
  }
  function paintQueue() {
    const box = $('queue-box');
    if (!box) return;
    apFigures();
    box.innerHTML = state.queue.length ? '<ol class="queue" id="ap-list">' + state.queue.map((id) => apItem(apById(id))).join('') + '</ol>' : emptyQueue();
  }
  function viewApprovals(main) {
    main.innerHTML =
      '<section aria-label="Approvals in numbers"><div class="stats" style="--n:3">' +
        stat('Waiting for a person', state.queue.length, 'of ' + D.approvals.length + ' raised today', null, { live: 'approvals' }) +
        stat('Sent to the large model first', queuedApprovals().filter((a) => (a.tierPath || []).includes('large')).length, 'Before a person saw them', null, { count: true }) +
        stat('Money at stake', aud(sum(queuedApprovals(), (a) => a.amountAud)), 'Credit notes proposed', null, { md: true }) +
      '</div></section>' +
      section('Queue', '<div id="queue-box"></div>', null, 'Nothing here is sent or booked until a person approves it. Open an item to read the evidence and the draft.');
    paintQueue();
    countUp(main);
  }
  function openApproval(id, trigger) {
    const a = apById(id);
    if (!a) return;
    const editing = !!state.editing[id];
    openDrawer({
      kicker: '<span>' + esc(a.kind) + '</span><span>' + esc(a.id) + '</span><span>' + esc(a.related) + '</span><span>Raised ' + esc(a.createdAt) + '</span>',
      title: a.title,
      body: '<div class="d-sec"><p class="d-label">What happened</p><p>' + esc(a.summary) + '</p></div>' +
        '<div class="d-sec"><p class="d-label">Evidence</p><ul class="ev">' + (a.evidence || []).map((e) => '<li>' + icon('fileCheck') + esc(e) + '</li>').join('') + '</ul></div>' +
        '<div class="d-sec"><p class="d-label">Path through the steps</p>' + tierPath(a.tierPath) + '<p class="sub">Confidence ' + pct(a.confidence) + '</p></div>' +
        '<div class="d-sec"><p class="d-label">Proposed: ' + esc(a.proposed && a.proposed.action) + '</p>' +
          (editing ? '<label class="vh" for="draft-text">Draft text</label><textarea class="draft" id="draft-text" data-id="' + esc(id) + '">' + esc(draftOf(a)) + '</textarea>'
            : '<p class="draft email">' + esc(draftOf(a)) + '</p>') +
          '<button class="btn btn-quiet" type="button" data-act="edit" data-id="' + esc(id) + '">' + icon('pencil') + esc(editing ? 'Done editing' : C.buttons.edit) + '</button></div>',
      foot: state.queue.includes(id)
        ? '<button class="btn" type="button" data-act="reject" data-id="' + esc(id) + '">' + icon('x') + esc(C.buttons.reject) + '</button><button class="btn btn-primary" type="button" data-act="approve" data-id="' + esc(id) + '">' + icon('ok') + esc(C.buttons.approve) + '</button>'
        : '',
    }, trigger);
  }
  function decide(id, verdict) {
    const at = state.queue.indexOf(id);
    if (at < 0) return;
    closeDrawer(true);
    state.queue.splice(at, 1);
    syncCounts();
    apFigures();
    const list = $('ap-list');
    const row = list && list.querySelector('.ap[data-id="' + CSS.escape(id) + '"]');
    const finish = () => {
      if (!state.queue.length) { paintQueue(); return; }
      if (row && list.contains(row)) flip(list, () => row.remove());
    };
    if (row && !reduced.matches) {
      row.style.pointerEvents = 'none';
      row.animate([{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'translateX(' + (verdict === 'approve' ? 32 : -32) + 'px)' }], { duration: 240, easing: EASE, fill: 'forwards' }).onfinish = finish;
    } else finish();
    toast(verdict === 'approve' ? C.toasts.approved : C.toasts.rejected, () => {
      if (state.queue.includes(id)) return;
      state.queue.splice(Math.min(at, state.queue.length), 0, id);
      syncCounts();
      paintQueue();
      const back = document.querySelector('.ap[data-id="' + CSS.escape(id) + '"]');
      if (back && !reduced.matches) back.animate([{ opacity: 0, transform: 'translateY(-10px)' }, { opacity: 1, transform: 'none' }], { duration: 320, easing: EASE });
      toast(C.toasts.undone);
    });
  }

  /* ---------- Compliance ---------- */
  const FLAG_MIN = 15;
  function viewCompliance(main) {
    const docRows = compliance.map((c) => '<tr class="' + (c.status === 'expired' ? 'is-flag' : c.status === 'soon' ? 'is-warn' : '') + '">' +
      '<td>' + esc(c.item) + '</td><td>' + esc(c.holder) + '</td><td class="nowrap">' + esc(c.expiry) + '</td>' +
      '<td class="num">' + (!has(c.expiresInDays) ? NOT_STATED : c.expiresInDays < 0 ? plural(-c.expiresInDays, 'day', 'days') + ' ago' : 'In ' + plural(c.expiresInDays, 'day', 'days')) + '</td>' +
      '<td>' + status('compliance', c.status, C.complianceStatus) + '</td></tr>');
    const drivers = D.drivers.map((d) => {
      const a = mins(d.ignitionOn), b = mins(d.timesheetStart);
      const diff = has(a) && has(b) ? b - a : null;
      return Object.assign({}, d, { diff: diff, flag: has(diff) && Math.abs(diff) >= FLAG_MIN });
    });
    const drvRows = drivers.map((d) => '<tr class="' + (d.flag ? 'is-warn' : '') + '"><td>' + esc(d.name) + '</td><td>' + esc(d.vehicle) + '</td>' +
      '<td class="num">' + esc(d.plannedStart) + '</td><td class="num">' + esc(d.ignitionOn) + '</td><td class="num">' + esc(d.timesheetStart) + '</td>' +
      '<td class="num">' + (has(d.diff) ? Math.abs(d.diff) + ' min' : NOT_STATED) + '<span class="sub">' + (!has(d.diff) || d.diff === 0 ? 'Same time' : d.diff > 0 ? 'Truck started first' : 'Timesheet started first') + '</span></td>' +
      '<td>' + (d.flag ? st('warn', 'Check with supervisor') : st('ok', 'Within ' + FLAG_MIN + ' min')) + '</td><td class="num">' + esc(d.hoursToday) + ' h</td></tr>');
    const n = (k) => compliance.filter((c) => c.status === k).length;
    main.innerHTML =
      '<section aria-label="Compliance in numbers"><div class="stats" style="--n:4">' +
        stat(C.complianceStatus.expired, n('expired'), 'Must be renewed now', null, { count: true }) +
        stat(C.complianceStatus.soon, n('soon'), 'Renewal to book', null, { count: true }) +
        stat(C.complianceStatus.upcoming, n('upcoming'), 'On the list', null, { count: true }) +
        stat('Start times to check', drivers.filter((d) => d.flag).length, 'Truck and timesheet ' + FLAG_MIN + ' min or more apart', null, { count: true }) +
      '</div></section>' +
      section('Documents, most urgent first', table([['Document'], ['Holder'], ['Expires'], ['When', 'num'], ['Status']], docRows, 'wide')) +
      section('Driver start times', table([['Driver'], ['Vehicle'], ['Planned', 'num'], ['Ignition on', 'num'], ['Timesheet start', 'num'], ['Difference', 'num'], ['Check'], ['Hours today', 'num']], drvRows, 'wide'), null,
        'The ignition log and the timesheet should agree. A gap of ' + FLAG_MIN + ' min or more is flagged.');
    countUp(main);
  }

  /* ---------- Cost and models ---------- */
  function weekChart() {
    const wk = D.cost.week;
    const W = 520, H = 200, L = 56, R = 8, T = 20, B = 30;
    const max = Math.max.apply(null, wk.map((d) => Number(d.aud) || 0).concat([0.5]));
    const top = Math.ceil(max * 2) / 2;
    const slot = (W - L - R) / wk.length;
    const y = (v) => T + ((top - v) * (H - T - B)) / top;
    let out = '';
    [0, top / 2, top].forEach((v) => {
      out += '<line class="c-grid" x1="' + L + '" x2="' + (W - R) + '" y1="' + y(v).toFixed(1) + '" y2="' + y(v).toFixed(1) + '"/><text class="c-tick" x="' + (L - 8) + '" y="' + (y(v) + 4).toFixed(1) + '" text-anchor="end">' + aud(v) + '</text>';
    });
    wk.forEach((d, i) => {
      const v = Number(d.aud) || 0;
      const bw = Math.min(44, slot * 0.55);
      const bx = L + slot * i + (slot - bw) / 2;
      const isToday = i === wk.length - 1;
      out += '<rect class="c-col' + (isToday ? ' c-col-now' : '') + '" style="animation-delay:' + (200 + i * 50) + 'ms" x="' + bx.toFixed(1) + '" y="' + y(v).toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + (H - B - y(v)).toFixed(1) + '"/>' +
        '<text class="c-label" x="' + (bx + bw / 2).toFixed(1) + '" y="' + (y(v) - 6).toFixed(1) + '" text-anchor="middle">' + aud(v) + '</text>' +
        '<text class="c-tick" x="' + (bx + bw / 2).toFixed(1) + '" y="' + (H - 8) + '" text-anchor="middle">' + esc(d.day) + (isToday ? ', today' : '') + '</text>';
    });
    out += '<line class="c-axis" x1="' + L + '" x2="' + (W - R) + '" y1="' + (H - B) + '" y2="' + (H - B) + '"/>';
    return '<div class="panel reefer"><div class="chart"><svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="Model cost per day this week, in ' + esc(D.meta.currency) + '">' + out + '</svg></div></div>';
  }
  function viewCost(main) {
    const today = D.cost.today;
    const spent = sum(today, (r) => r.aud);
    const base = Number(D.cost.allLargeBaselineAud) || 0;
    const steps = sum(today, (r) => r.steps);
    const weekTotal = sum(D.cost.week, (d) => d.aud);
    const bar = (label, v, max, val, mute) => '<div class="bar-row"><span>' + esc(label) + '</span><span class="bar-track"><span class="bar' + (mute ? ' is-mute' : '') + '" style="--v:' + (max ? v / max : 0) + '"></span><span class="bar-val">' + esc(val) + '</span></span></div>';
    const evalRows = D.cost.evalSample.map((m) => '<tr><td class="strong">' + esc(m.model) + '</td><td>' + conf(m.accuracy) + '</td><td class="num">' + num(m.tokensPerEmail) + '</td><td class="num">' + esc(m.secondsPerEmail) + ' s</td><td class="num">' + aud(m.audPer1000) + '</td></tr>');
    const modelRows = D.cost.models.map((m) => '<tr><td class="strong">' + esc(m.name) + '</td><td>' + esc(m.where) + '</td><td>' + esc(m.job) + '</td><td>' + esc(m.licence) + '</td></tr>');
    const ps = D.cost.promptStyles;
    const psMax = Math.max.apply(null, ps.map((p) => p.tokens));
    const psMin = Math.min.apply(null, ps.map((p) => p.tokens));
    main.innerHTML =
      '<section aria-label="Cost in numbers"><div class="stats" style="--n:4">' +
        stat('Steps today', num(steps), 'All four steps', null, { md: true }) +
        stat('Tokens today', num(sum(today, (r) => r.tokens)), 'Local and large model', null, { md: true }) +
        stat('Model cost today', aud(spent), 'Large model only. The local one runs on our machine.', null, { md: true }) +
        stat('This week', aud(weekTotal), D.cost.week.length + ' working days', null, { md: true }) +
      '</div></section>' +
      section(C.headings.baseline, '<div class="panel"><div class="lede-wrap"><p class="lede">' + aud(spent) + ' spent today against ' + aud(base) + '</p>' +
        '<p class="sub">' + (base ? share(spent / base) + ' of the cost if all ' + num(steps) + ' steps used the large model.' : '') + '</p></div>' +
        '<div class="bars">' + bar('Today, cheapest step first', spent, base, aud(spent)) + bar('Every step on the large model', base, base, aud(base), true) + '</div></div>', null, D.cost.note) +
      section(C.headings.tierSplit, tierSplitHtml()) +
      '<div class="grid-2">' +
        section('Model cost this week', weekChart()) +
        section(C.headings.promptStyles, '<div class="panel"><div class="bars">' + ps.map((p) => bar(p.style, p.tokens, psMax, num(p.tokens) + ' tokens', p.tokens !== psMin)).join('') + '</div></div>') +
      '</div>' +
      section('Models in use', table([['Model'], ['Runs on'], ['Job'], ['Licence']], modelRows, 'wide')) +
      section(C.headings.evalTable, table([['Model'], ['Accuracy'], ['Tokens per email', 'num'], ['Time per email', 'num'], ['Cost per 1,000 emails', 'num']], evalRows, 'wide'));
  }

  /* ---------- Settings ---------- */
  const decimals = (t) => (String(t.step).split('.')[1] || '').length;
  const fmtSetting = (t, v) => Number(v).toFixed(decimals(t));
  function setRow(t) {
    const v = state.values[t.id];
    return '<div class="set-row"><label for="set-' + esc(t.id) + '">' + esc(t.label) + '</label>' +
      '<input type="range" data-set="' + esc(t.id) + '" min="' + t.min + '" max="' + t.max + '" step="' + t.step + '" value="' + v + '" aria-label="' + esc(t.label) + '">' +
      '<span class="set-num"><input type="number" id="set-' + esc(t.id) + '" data-set="' + esc(t.id) + '" min="' + t.min + '" max="' + t.max + '" step="' + t.step + '" value="' + fmtSetting(t, v) + '"><span class="set-unit">' + esc(or(t.unit, '')) + '</span></span></div>';
  }
  function viewSettings(main) {
    const toggles = S.toggles.map((t) => {
      const on = state.toggles[t.id];
      return '<div class="switch-row"><span class="switch-label" id="sw-' + esc(t.id) + '">' + esc(t.label) + '</span><span class="switch-side">' +
        (t.locked ? icon('lock') + '<span>Locked</span>' : '<span>' + (on ? 'On' : 'Off') + '</span>') +
        '<button class="switch" type="button" role="switch" data-act="toggle" data-id="' + esc(t.id) + '" aria-checked="' + on + '" aria-labelledby="sw-' + esc(t.id) + '"' + (t.locked ? ' aria-disabled="true"' : '') + '><span class="switch-knob"></span></button></span></div>';
    }).join('');
    const integ = S.integrations.map((i) => '<tr><td class="strong">' + esc(i.name) + '<span class="sub">' + esc(i.detail) + '</span></td><td>' + status('integration', i.state, C.integrationState) + '</td><td class="num">' + esc(i.lastSync) + '</td><td>' + esc(or(i.note, '')) + '</td></tr>');
    const people = S.people.map((p) => '<tr><td class="strong">' + esc(p.name) + '</td><td>' + esc(p.role) + '</td><td>' + esc(p.can) + '</td></tr>');
    main.innerHTML =
      '<div class="set-actions"><button class="btn btn-primary" type="button" data-act="save">' + esc(C.buttons.save) + '</button><button class="btn" type="button" data-act="reset">' + esc(C.buttons.reset) + '</button>' +
        '<span class="sub">Changes are kept while this page is open. Reset goes back to the last save.</span></div>' +
      '<div class="grid-2">' +
        section('Limits', '<div class="panel">' + S.thresholds.map(setRow).join('') + '</div>') +
        section('Routing between steps', '<div class="panel">' + S.routing.map(setRow).join('') + '</div>', null, 'Model confidence decides which step handles a piece of work.') +
      '</div>' +
      section('Safety', '<div class="panel">' + toggles + '</div>', null, 'Locked switches keep a person in charge of messages and money.') +
      section('Integrations', table([['System'], ['State'], ['Last sync', 'num'], ['Note']], integ, 'wide')) +
      section('People and roles', table([['Name'], ['Role'], ['Can']], people));
  }
  function onSetting(el, commit) {
    const t = numericSettings.find((x) => x.id === el.dataset.set);
    if (!t) return;
    const raw = Number(el.value);
    if (el.value === '' || !Number.isFinite(raw)) return;
    const v = Math.min(t.max, Math.max(t.min, raw));
    state.values[t.id] = v;
    document.querySelectorAll('[data-set="' + t.id + '"]').forEach((o) => { if (o !== el || commit) o.value = o.type === 'number' ? fmtSetting(t, v) : String(v); });
  }

  /* ---------- Read an email (calls the booking service) ---------- */
  // The one place the service address lives. docker compose serves it here; the field below can point elsewhere.
  const API_DEFAULT = 'http://127.0.0.1:8000';
  const API_KEY = 'runsheet-api';
  const apiBase = () => { try { return localStorage.getItem(API_KEY) || API_DEFAULT; } catch (e) { return API_DEFAULT; } };
  const TIER_LABEL = { parser: 'Order-form parser', 'small model': 'Local model', 'large model': 'Large model', person: 'A person', duplicate: 'Duplicate, not read again' };
  // toISOString alone gives the UTC date, which is still yesterday in the early hours of a Sydney or Surat morning.
  const today = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 10); };
  function viewRead(main) {
    const sample = D.bookings[0];
    main.innerHTML =
      '<div class="grid-2">' +
      section('The email', '<form class="panel read-form" id="read-form" novalidate>' +
        '<label class="fld"><span>Service address</span><input id="rd-api" type="url" required value="' + esc(apiBase()) + '" spellcheck="false"></label>' +
        '<label class="fld"><span>Sender</span><input id="rd-sender" type="email" required maxlength="320" value="orders@harbourfresh.example"></label>' +
        '<label class="fld"><span>Received</span><input id="rd-received" type="date" required value="' + today() + '"></label>' +
        '<label class="fld"><span>Body</span><textarea id="rd-body" class="draft" rows="8" required maxlength="20000">' + esc(sample.email) + '</textarea></label>' +
        '<div class="read-actions"><button class="btn btn-primary" type="submit" id="rd-go">' + icon('mail') + 'Read the email</button><span class="sub" id="rd-wait" aria-live="polite"></span></div>' +
      '</form>', null, 'Sends the email to POST /bookings/read on the booking service and shows what came back.') +
      section('What the service returned', '<div id="rd-out" aria-live="polite"><div class="panel read-empty"><p class="sub">Nothing read yet. Start the service with docker compose up, then press Read the email.</p></div></div>') +
      '</div>';
    $('read-form').addEventListener('submit', (e) => { e.preventDefault(); readEmail(); });
  }
  const fieldRows = (pairs) => pairs.map(([k, v]) => '<dt>' + esc(k) + '</dt><dd>' + esc(has(v) && v !== '' ? v : NOT_STATED) + '</dd>').join('');
  const longDate = (iso) => new Date(iso + 'T00:00:00Z').toLocaleDateString('en-AU', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).replace(',', '');
  const capital = (t) => (t ? t.charAt(0).toUpperCase() + t.slice(1) : t);
  const noFailures = '<p class="read-ok">' + icon('ok') + '<span>No checks failed.</span></p>';
  function showReading(r) {
    const b = r.booking;
    const tin = r.usage.reduce((n, u) => n + u.tokens_in, 0), tout = r.usage.reduce((n, u) => n + u.tokens_out, 0);
    const secs = r.usage.reduce((n, u) => n + u.seconds, 0);
    const checks = r.failed_checks.length ? '<ul class="read-checks">' + r.failed_checks.map((c) => '<li>' + icon('warn') + '<span>' + esc(c) + '</span></li>').join('') + '</ul>' : noFailures;
    $('rd-out').innerHTML = '<div class="panel read-result"><dl class="read-fields">' +
      fieldRows([['Settled by', TIER_LABEL[r.settled_by] || r.settled_by]]) +
      fieldRows(r.usage.length ? [['Tokens', num(tin) + ' in, ' + num(tout) + ' out'], ['Model time', secs.toFixed(1) + ' s']] : [['Tokens', '0, no model was called']]) +
      '</dl>' +
      (b ? '<dl class="read-fields read-booking">' + fieldRows([['Customer', b.customer], ['Pickup', b.pickup_suburb], ['Delivery', b.delivery_suburb], ['Date', longDate(b.delivery_date)], ['Pallets', String(b.pallets)], ['Temperature', capital(b.temperature_class)], ['Reference', b.reference]]) + '</dl>'
        : '<p class="read-none">No booking was made. ' + (r.settled_by === 'duplicate' ? 'The service has read this email before, so it was not read again.' : 'The email goes to a person.') + '</p>') +
      '<h3 class="read-h">Failed checks</h3>' + checks + '</div>';
  }
  const notice = (iconName, text) => '<div class="notice" role="alert">' + icon(iconName) + '<p>' + esc(text) + '</p></div>';
  function showSample(why) {
    const s = D.bookings[0];
    $('rd-out').innerHTML = notice('wifiOff', why + ' Showing the sample reading of booking ' + s.id + ' instead. Start the service with docker compose up and try again.') +
      '<div class="panel read-result"><dl class="read-fields">' + fieldRows([['Settled by', 'Local model, sample data']]) + '</dl>' +
      '<dl class="read-fields read-booking">' + fieldRows([['Customer', s.customer], ['Pickup', s.fields.pickup], ['Delivery', s.fields.delivery], ['Date', s.fields.date], ['Pallets', String(s.fields.pallets)], ['Temperature', s.fields.tempClass], ['Reference', s.fields.reference]]) + '</dl>' +
      '<h3 class="read-h">Failed checks</h3>' + noFailures + '</div>';
  }
  async function readEmail() {
    const form = $('read-form');
    if (!form.reportValidity()) return;
    const base = $('rd-api').value.trim().replace(/\/+$/, '');
    try { if (base === API_DEFAULT) localStorage.removeItem(API_KEY); else localStorage.setItem(API_KEY, base); } catch (e) { /* storage blocked: the address lasts for this visit */ }
    const go = $('rd-go'), wait = $('rd-wait');
    go.disabled = true;
    wait.textContent = 'Reading. The local model can take up to a minute on a laptop.';
    const body = JSON.stringify({ sender: $('rd-sender').value.trim(), body: $('rd-body').value, received: $('rd-received').value });
    try {
      // A short health check first, so a missing service is reported in seconds, not after the model timeout.
      const up = await fetch(base + '/healthz', { signal: AbortSignal.timeout(4000) }).then((r) => r.ok, () => false);
      if (!up) { showSample('The booking service at ' + base + ' did not answer.'); return; }
      const res = await fetch(base + '/bookings/read', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: body, signal: AbortSignal.timeout(150000) });
      if (!res.ok) {
        const detail = await res.json().then((j) => (Array.isArray(j.detail) ? j.detail.map((d) => d.msg).join('; ') : j.detail), () => '');
        // The service is up and refused this email, so a sample reading would hide the reason.
        $('rd-out').innerHTML = notice('warn', 'The service answered with status ' + res.status + (detail ? ': ' + detail + '.' : '.') + ' Nothing was booked.');
        return;
      }
      showReading(await res.json());
    } catch (err) {
      showSample(err && err.name === 'TimeoutError' ? 'The service took longer than 150 seconds.' : 'The booking service at ' + base + ' could not be reached.');
    } finally {
      go.disabled = false;
      wait.textContent = '';
    }
  }

  /* ---------- The booking desk on the live service: Today's inbox, Review, Manual review ---------- */
  // These pages show only what the service returns. With the service down they say so and show nothing made up.
  const LIVE_ROUTES = ['inbox', 'review', 'manual', 'read'];
  const SERVICE_WORD = { local: 'Local run', linehaul: 'Linehaul run', storage: 'Storage', cross_dock: 'Cross-dock' };
  const LABEL_WORD = Object.assign({
    new_booking: 'New booking', booking_change: 'Booking change', cancellation: 'Cancellation', inquiry: 'Inquiry',
    tracking_eta: 'Tracking / ETA', time_slot: 'Time slot', warehouse: 'Warehouse', confirmation_or_old_thread: 'Confirmation, old thread', other: 'Other',
  }, SERVICE_WORD);
  const EMAIL_STATUS = { booked: ['ok', 'Booked, waiting for approval'], updated: ['info', 'Booking updated'], cancelled: ['mute', 'Booking cancelled'], filed: ['ok', 'Filed for the team'], review: ['warn', 'Manual review'] };
  const BOOKING_STATUS = { pending: ['warn', 'Waiting for you'], approved: ['ok', 'Approved'], rejected: ['danger', 'Rejected, removed from the TMS'], cancelled: ['mute', 'Cancelled by the customer'] };
  const FIELD_WORD = { pickup_suburb: 'Pickup', delivery_suburb: 'Delivery', delivery_date: 'Date', pallets: 'Pallets', temperature_class: 'Temperature' };
  const desk = { day: '', days: [], running: false, last: null, pending: 0, manual: 0 };
  const labelTag = (label) => '<span class="tag">' + esc(or(LABEL_WORD[label], label)) + '</span>';
  const pair = (map, key) => st((map[key] || ['mute'])[0], or((map[key] || [])[1], key));
  const hm = (iso) => or(iso, '').slice(11, 16);
  const shortDay = (iso) => (has(iso) ? longDate(iso.slice(0, 10)) : '');

  async function api(path, options) {
    const res = await fetch(apiBase() + path, Object.assign({ signal: AbortSignal.timeout(10000) }, options));
    if (!res.ok) {
      const detail = await res.json().then((j) => j.detail, () => '');
      throw new Error('The service answered with status ' + res.status + (detail ? ': ' + detail : ''));
    }
    return res.json();
  }
  const serviceDown = (err) => notice('wifiOff', (err && err.message && err.message.startsWith('The service') ? err.message + '.' : 'The booking service at ' + apiBase() + ' did not answer.') +
    ' Start it with docker compose up, then reload this page. Nothing on this page is sample data.');

  /* The day picker every desk page shares. The first visit asks the service which days the mailbox holds. */
  const dayPicker = () => '<label class="day-pick"><span>Day</span><select id="desk-day">' +
    desk.days.map((d) => '<option value="' + esc(d) + '"' + (d === desk.day ? ' selected' : '') + '>' + esc(longDate(d)) + '</option>').join('') + '</select></label>';
  async function loadDays() {
    if (desk.days.length) return;
    const found = await api('/inbox/days');
    desk.days = found.days.slice().reverse();
    desk.day = desk.day || or(found.today, or(desk.days[0], today()));
  }
  async function deskView(main, title, note, paint, extra) {
    main.innerHTML = '<p class="sub desk-wait">Asking the booking service…</p>';
    try {
      await loadDays();
    } catch (err) { main.innerHTML = serviceDown(err); return; }
    main.innerHTML = section(title, '<div id="desk-body" aria-live="polite"></div>', '<div class="toolbar">' + dayPicker() + (extra || '') + '</div>', note);
    await paint();
    refreshCounts();
  }

  /* Today's inbox */
  function viewInbox(main) {
    deskView(main, 'Every email of the day', 'Oldest first. Each email gets a label, then the desk acts: books it, changes the booking it is about, files it for its team, or puts it on the manual review list with the reason.',
      paintInbox, '<button class="btn btn-primary" type="button" data-act="run-day" id="run-btn"' + (desk.running ? ' disabled' : '') + '>' + icon('play') + 'Run today’s emails</button>');
  }
  async function paintInbox() {
    const body = $('desk-body');
    if (!body) return;
    let rows;
    try { rows = await api('/inbox/labels?day=' + encodeURIComponent(desk.day)); } catch (err) { body.innerHTML = serviceDown(err); return; }
    const by = (s) => rows.filter((r) => r.status === s).length;
    const last = desk.last && desk.last.day === desk.day ? desk.last.summary : null;
    body.innerHTML =
      '<div class="stats" style="--n:6">' +
        stat('Emails read', rows.length, desk.running ? 'Run in progress' : (rows.length ? 'On ' + longDate(desk.day) : 'Not run yet'), null) +
        stat('New bookings', by('booked'), 'Put in the TMS for the manager', '#/review') +
        stat('Updated', by('updated'), 'Changes made to an existing booking', '#/review') +
        stat('Cancelled', by('cancelled'), 'Cancelled in the TMS', '#/review') +
        stat('Not a booking', by('filed'), 'Filed for customer service, warehouse or linehaul', null) +
        stat('Manual review', by('review'), 'Needs a person, with the reason', '#/manual') +
      '</div>' +
      (last ? '<p class="run-note">' + icon('clock') + '<span>Last run: ' + plural(last.emails, 'email', 'emails') + ' in ' + last.seconds.toFixed(0) + ' s. ' +
        plural(last.rules_only, 'email was', 'emails were') + ' settled by rules alone, ' + plural(last.model_calls, 'model call', 'model calls') + ', ' +
        num(last.tokens_in + last.tokens_out) + ' tokens. ' + plural(last.duplicates, 'duplicate', 'duplicates') + ' skipped.</span></p>' : '') +
      (rows.length ? table([['Time'], ['From and subject'], ['Label'], ['Team'], ['What happened'], ['Why']],
        rows.map((r) => '<tr' + (r.status === 'review' ? ' class="is-warn"' : '') + '><td class="nowrap">' + esc(hm(r.received)) + '</td>' +
          '<td>' + esc(r.sender) + '<span class="sub">' + esc(or(r.subject, '(no subject)')) + '</span></td>' +
          '<td>' + labelTag(r.label) + '</td><td class="nowrap">' + esc(r.team) + '</td><td>' + pair(EMAIL_STATUS, r.status) + '</td>' +
          '<td><span class="sub">' + esc(r.reason) + '</span></td></tr>'), 'wide')
        : '<div class="panel empty">' + icon('inbox') + '<p>No email of this day has been read yet. Press Run today’s emails.</p></div>');
  }
  async function runDay() {
    if (desk.running) return;
    desk.running = true;
    const btn = $('run-btn');
    if (btn) btn.disabled = true;
    paintInbox();
    // The run takes minutes on a laptop; the table fills in as each email is committed.
    const poll = every(paintInbox, 2500);
    try {
      const summary = await api('/inbox/run', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ date: desk.day }), signal: AbortSignal.timeout(3600000) });
      desk.last = { day: desk.day, summary: summary };
      toast('Read ' + plural(summary.emails, 'email', 'emails') + ': ' + summary.created + ' booked, ' + summary.updated + ' updated, ' + summary.manual_review + ' to manual review.');
    } catch (err) {
      const box = $('desk-body');
      if (box) box.insertAdjacentHTML('afterbegin', serviceDown(err));
    } finally {
      desk.running = false;
      stop(poll);
      const again = $('run-btn');
      if (again) again.disabled = false;
      paintInbox();
      refreshCounts();
    }
  }

  /* Review: today's TMS entries, each field tagged with where it came from */
  function viewReview(main) {
    deskView(main, 'Today’s TMS entries', 'Each booking is already in the TMS as pending. Approve keeps it; Reject takes it out of the TMS and puts the email on the manual review list. The small tag on a field says where its value came from: the email, the customer’s usual lane, or the customer profile.', paintReview);
  }
  const tagged = (value, source) => esc(value) + (source ? ' <span class="src src-' + esc(source) + '">' + esc(source) + '</span>' : '');
  function reviewCard(b) {
    const src = JSON.parse(or(b.field_sources, '{}'));
    const change = b.change ? JSON.parse(b.change) : null;
    const place = (suburb, state, postcode) => esc(suburb) + ' <span class="sub-inline">' + esc(or(state, '?')) + ' ' + esc(or(postcode, '')) + '</span>';
    const shown = (k, v) => (k === 'delivery_date' && has(v) ? longDate(v) : v);
    const changes = change ? '<ul class="changes">' + Object.keys(change.new).map((k) => '<li><span>' + esc(or(FIELD_WORD[k], k)) + '</span> <s>' + esc(shown(k, change.old[k])) + '</s> ' + icon('chevR') + ' <b>' + esc(shown(k, change.new[k])) + '</b></li>').join('') + '</ul>' : '';
    const actions = b.status === 'pending'
      ? '<div class="card-actions"><button class="btn btn-primary" type="button" data-act="desk-approve" data-id="' + esc(b.id) + '">' + icon('ok') + 'Approve</button>' +
        '<button class="btn" type="button" data-act="desk-reject" data-id="' + esc(b.id) + '">' + icon('x') + 'Reject</button></div>'
      : '';
    return '<article class="panel bk-card" id="bk-' + esc(b.id) + '">' +
      '<header class="bk-head"><div><h3>' + esc(b.customer) + '</h3><span class="sub">Booking ' + esc(b.id) + (b.version > 1 ? ', version ' + esc(b.version) + ', updated by email' : '') + (b.reference ? ', ref ' + esc(b.reference) : '') + '</span></div>' +
        '<div class="bk-tags">' + labelTag(b.service_type) + ' ' + tagged('', src.service).trim() + pair(BOOKING_STATUS, b.status) + '</div></header>' +
      '<p class="bk-route">' + place(b.pickup_suburb, b.pickup_state, b.pickup_postcode) + tagged('', src.pickup_suburb) + ' ' + icon('chevR') + ' ' +
        place(b.delivery_suburb, b.delivery_state, b.delivery_postcode) + tagged('', src.delivery_suburb) + '</p>' +
      '<dl class="read-fields bk-fields">' +
        '<dt>Date</dt><dd>' + tagged(longDate(b.delivery_date), src.delivery_day) + '</dd>' +
        '<dt>Pallets</dt><dd>' + tagged(String(b.pallets), src.pallets) + '</dd>' +
        '<dt>Temperature</dt><dd>' + tagged(capital(b.temperature_class), src.temperature_class) + '</dd>' +
      '</dl>' + changes + actions + '</article>';
  }
  async function paintReview() {
    const body = $('desk-body');
    if (!body) return;
    let rows;
    try { rows = await api('/review/today?day=' + encodeURIComponent(desk.day)); } catch (err) { body.innerHTML = serviceDown(err); return; }
    const pending = rows.filter((b) => b.status === 'pending');
    body.innerHTML = '<div class="stats" style="--n:4">' +
        stat('Waiting for you', pending.length, 'New or changed today', null) +
        stat('Approved', rows.filter((b) => b.status === 'approved').length, 'Kept in the TMS', null) +
        stat('Rejected', rows.filter((b) => b.status === 'rejected').length, 'Taken out of the TMS', '#/manual') +
        stat('Cancelled', rows.filter((b) => b.status === 'cancelled').length, 'By the customer', null) +
      '</div>' +
      (rows.length ? '<div class="bk-grid">' + rows.map(reviewCard).join('') + '</div>'
        : '<div class="panel empty">' + icon('ok') + '<p>No booking was made or changed on this day.</p></div>');
  }
  async function decideBooking(id, verdict) {
    const card = $('bk-' + id);
    if (card) card.querySelectorAll('button').forEach((b) => { b.disabled = true; });
    try {
      await api('/bookings/' + encodeURIComponent(id) + '/' + verdict, { method: 'POST' });
      toast(verdict === 'approve' ? 'Booking ' + id + ' approved. It stays in the TMS.' : 'Booking ' + id + ' rejected. It is out of the TMS and on the manual review list.');
    } catch (err) {
      toast(err.message);
    }
    await paintReview();
    refreshCounts();
  }

  /* Manual review */
  function viewManual(main) {
    deskView(main, 'Emails a person needs to look at', 'Each one says why it was not acted on: a field missing, a conflict with the customer profile, a change that matched no booking, a model that was not sure, or a booking the manager rejected.', paintManual);
  }
  async function paintManual() {
    const body = $('desk-body');
    if (!body) return;
    let rows;
    try { rows = await api('/review/manual?day=' + encodeURIComponent(desk.day)); } catch (err) { body.innerHTML = serviceDown(err); return; }
    body.innerHTML = rows.length
      ? table([['Time'], ['From and subject'], ['Label'], ['Why it is here'], ['Email']],
        rows.map((r) => '<tr><td class="nowrap">' + esc(hm(r.received)) + '<span class="sub">' + esc(shortDay(r.received)) + '</span></td>' +
          '<td>' + esc(r.sender) + '<span class="sub">' + esc(or(r.subject, '(no subject)')) + '</span></td>' +
          '<td>' + labelTag(r.label) + '</td><td>' + st('warn', r.reason) + '</td>' +
          '<td><details class="mail"><summary>Show the email</summary><pre>' + esc(r.body) + '</pre></details></td></tr>'), 'wide')
      : '<div class="panel empty">' + icon('ok') + '<p>Nothing waits for a person on this day.</p></div>';
  }

  /* Badges for the desk pages come from the service; they stay at zero when it is down. */
  async function refreshCounts() {
    if (!desk.day) return;
    try {
      const [rows, manual] = await Promise.all([api('/review/today?day=' + desk.day), api('/review/manual?day=' + desk.day)]);
      desk.pending = rows.filter((b) => b.status === 'pending').length;
      desk.manual = manual.length;
      syncCounts();
    } catch (err) { /* the page itself already shows that the service is down */ }
  }

  /* ---------- Router ---------- */
  const VIEWS = { inbox: viewInbox, review: viewReview, manual: viewManual, overview: viewOverview, bookings: viewBookings, read: viewRead, runs: viewRuns, 'cold-chain': viewColdChain, pods: viewPods, invoices: viewInvoices, approvals: viewApprovals, compliance: viewCompliance, cost: viewCost, settings: viewSettings };
  /* Slide the side-nav marker to the active link; transform only. */
  function moveNavInd() {
    const a = document.querySelector('#nav a[aria-current="page"]');
    const ind = $('nav-ind');
    if (!a || !ind) return;
    ind.style.transform = 'translateY(' + (a.offsetTop + 8) + 'px) scaleY(' + ((a.offsetHeight - 16) / 24) + ')';
    ind.hidden = false;
  }
  function route() {
    if (current && document.startViewTransition && !reduced.matches) {
      document.documentElement.classList.add('vt-view');
      const vt = document.startViewTransition(paintRoute);
      vt.finished.finally(() => document.documentElement.classList.remove('vt-view'));
      return;
    }
    paintRoute();
  }
  function paintRoute() {
    const want = location.hash.replace(/^#\/?/, '');
    const r = VIEWS[want] ? want : 'inbox';
    const first = !current;
    leaveView();
    closeDrawer(true);
    closeSheet();
    hideToast();
    current = r;
    const nav = C.nav.find((n) => n.route === r);
    $('view-title').textContent = or(nav && nav.label, '');
    $('chip').textContent = LIVE_ROUTES.includes(r) ? 'Live booking service' : or(D.meta.sampleNote, '');
    document.title = or(nav && nav.label, '') + ', ' + or(D.meta.product, '');
    document.querySelectorAll('a[data-route]').forEach((a) => { if (a.dataset.route === r) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
    const main = $('main');
    main.innerHTML = '';
    VIEWS[r](main);
    syncCounts();
    moveNavInd();
    if (!first) { window.scrollTo(0, 0); main.focus({ preventScroll: true }); }
  }

  /* ---------- Events, delegated once ---------- */
  document.addEventListener('click', (e) => {
    const el = e.target.closest('[data-act]');
    if (!el) return;
    const id = el.dataset.id;
    switch (el.dataset.act) {
      case 'pipe-toggle': if (pipeToggle) pipeToggle(); break;
      case 'filter': state.filter = el.dataset.v; state.page = 0; paintBookings(); break;
      case 'page': state.page = Math.max(0, (state.page || 0) + Number(el.dataset.v)); paintBookings(); break;
      case 'open-booking': openBooking(id, el.tagName === 'BUTTON' ? el : el.querySelector('button')); break;
      case 'open-ap': openApproval(id, el); break;
      case 'approve': decide(id, 'approve'); break;
      case 'reject': decide(id, 'reject'); break;
      case 'edit': {
        const back = drawerReturn;
        state.editing[id] = !state.editing[id];
        openApproval(id, back);
        if (state.editing[id]) $('draft-text').focus();
        break;
      }
      case 'toggle': {
        const t = S.toggles.find((x) => x.id === id);
        if (!t || t.locked) break;
        state.toggles[id] = !state.toggles[id];
        el.setAttribute('aria-checked', String(state.toggles[id]));
        el.previousElementSibling.textContent = state.toggles[id] ? 'On' : 'Off';
        break;
      }
      case 'save': state.saved = clone({ values: state.values, toggles: state.toggles }); toast(C.toasts.saved); break;
      case 'reset': loadSettings(state.saved); route(); break;
      case 'run-day': runDay(); break;
      case 'desk-approve': decideBooking(id, 'approve'); break;
      case 'desk-reject': decideBooking(id, 'reject'); break;
      default: break;
    }
  });
  document.addEventListener('input', (e) => {
    const el = e.target;
    if (el.id === 'booking-q') { state.query = el.value; state.page = 0; paintBookings(); }
    else if (el.id === 'draft-text') state.drafts[el.dataset.id] = el.value;
    else if (el.dataset && el.dataset.set) onSetting(el, false);
  });
  document.addEventListener('change', (e) => {
    if (e.target.id === 'desk-day') { desk.day = e.target.value; route(); return; }
    if (e.target.dataset && e.target.dataset.set) onSetting(e.target, true);
  });
  document.addEventListener('pointermove', readChart);
  document.addEventListener('pointerout', (e) => {
    const c = e.target.closest && e.target.closest('.chart');
    if (c && !c.contains(e.relatedTarget)) c.classList.remove('is-reading');
  });

  buildShell();
  window.addEventListener('resize', moveNavInd);
  document.getElementById('rail-toggle').addEventListener('click', moveNavInd);
  setInterval(() => { clockSec++; paintClock(); }, 1000);
  paintClock();
  window.addEventListener('hashchange', route);
  if (!VIEWS[location.hash.replace(/^#\/?/, '')]) history.replaceState(null, '', '#/inbox');
  route();
})();
