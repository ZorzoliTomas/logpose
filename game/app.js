/* Log Pose — juego de adivinar personajes de One Piece.
   Datos: data/game_characters.json (generado por scripts/build_game_data.py). */
(() => {
  'use strict';

  const DATA_URL = 'data/game_characters.json';
  const EPOCH = new Date(2026, 11, 1);           // día 1 del modo diario
  const HINT_AT = [4, 7, 10];                     // intentos para desbloquear cada pista
  const STORE = 'logpose:v1:';

  // Apodos para el buscador: cómo se los conoce en castellano o por su epíteto.
  const ALIASES = {
    'monkey-d-luffy': ['Luffy', 'Sombrero de Paja', 'Mugiwara'],
    'roronoa-zoro': ['Zoro', 'Cazador de piratas'],
    'nico-robin': ['Robin', 'Miss All Sunday'],
    'tony-tony-chopper': ['Chopper'],
    'franky': ['Cutty Flam'],
    'usopp': ['Sogeking'],
    'sanji': ['Vinsmoke Sanji', 'Pierna Negra'],
    'jinbe': ['Jinbei', 'Jimbei'],
    'trafalgar-d-water-law': ['Law', 'Trafalgar Law'],
    'portgas-d-ace': ['Ace', 'Puño de Fuego'],
    'gol-d-roger': ['Roger', 'Gold Roger', 'Rey de los Piratas'],
    'edward-newgate': ['Barbablanca', 'Whitebeard'],
    'marshall-d-teach': ['Barbanegra', 'Blackbeard', 'Teach'],
    'charlotte-linlin': ['Big Mom'],
    'kaidou': ['Kaido'],
    'shanks': ['Akagami', 'Pelirrojo'],
    'sakazuki': ['Akainu'],
    'borsalino': ['Kizaru'],
    'kuzan': ['Aokiji'],
    'issho': ['Fujitora'],
    'aramaki': ['Ryokugyu'],
    'monkey-d-garp': ['Garp'],
    'monkey-d-dragon': ['Dragon'],
    'bentham': ['Mr. 2', 'Bon Clay', 'Bon Kurei'],
    'galdino': ['Mr. 3'],
    'daz-bonez': ['Mr. 1'],
    'crocodile': ['Mr. 0', 'Sir Crocodile'],
    'babe': ['Mr. 4'],
    'gem': ['Mr. 5'],
    'mr-9': ['Mister 9'],
    'marianne': ['Miss Goldenweek'],
    'zala': ['Miss Doublefinger'],
    'donquixote-rosinante': ['Corazón', 'Corazon', 'Rosinante'],
    'donquixote-doflamingo': ['Doflamingo', 'Joker'],
    'kikunojo': ['Kiku'],
    'kouzuki-oden': ['Oden', 'Kozuki Oden'],
    'kouzuki-momonosuke': ['Momonosuke', 'Momo'],
    'kouzuki-hiyori': ['Hiyori', 'Komurasaki'],
    'kin-emon': ['Kinemon'],
    'nerona-imu': ['Imu'],
    'silvers-rayleigh': ['Rayleigh', 'Rey Oscuro'],
    'dracule-mihawk': ['Mihawk', 'Ojos de Halcón'],
    'boa-hancock': ['Hancock', 'Emperatriz Pirata'],
    'bartholomew-kuma': ['Kuma'],
    'jewelry-bonney': ['Bonney'],
    'emporio-ivankov': ['Ivankov', 'Iva'],
    'kurozumi-orochi': ['Orochi'],
    'charlotte-katakuri': ['Katakuri'],
    'eustass-kid': ['Kid', 'Captain Kid'],
    'nefertari-vivi': ['Vivi', 'Miss Wednesday'],
    'rob-lucci': ['Lucci'],
    'jaguar-d-saul': ['Saul'],
    'rocks-d-xebec': ['Rocks', 'Xebec'],
    'jaygarcia-saturn': ['Saturn'],
    'polo-marco': ['Marco', 'Marco el Fénix'],
    'buggy': ['Buggy el Payaso'],
    'koby': ['Coby'],
  };

  // ---------------------------------------------------------------- utilidades
  const $ = (s, el = document) => el.querySelector(s);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const norm = s => String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
    .replace(/ou/g, 'o').replace(/uu/g, 'u').replace(/[^a-z0-9 ]+/g, ' ').replace(/\s+/g, ' ').trim();
  const load = (k, d) => { try { return JSON.parse(localStorage.getItem(STORE + k)) ?? d; } catch { return d; } };
  const save = (k, v) => localStorage.setItem(STORE + k, JSON.stringify(v));
  const todayKey = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
  const dayNumber = () => { const d = new Date(); d.setHours(0, 0, 0, 0); return Math.round((d - EPOCH) / 864e5) + 1; };
  function hash(str) { let h = 2166136261; for (const c of str) { h ^= c.codePointAt(0); h = Math.imul(h, 16777619); } return h >>> 0; }
  const fmtNum = n => n.toLocaleString('es-AR');
  function toast(msg) {
    const t = document.createElement('div'); t.className = 'toast'; t.textContent = msg;
    document.body.appendChild(t); setTimeout(() => t.remove(), 2200);
  }

  // ---------------------------------------------------------------- estado
  let ALL = [], BY_ID = new Map(), ARCS = [];
  // Dificultades: cada nivel suma a los del anterior (el campo `tier` lo calcula
  // scripts/rank_characters.py según cuánto aparece cada personaje).
  const LEVELS = [
    { id: 1, name: 'Grumete', desc: 'Los más conocidos: Mugiwaras, Yonkou, almirantes y villanos principales.' },
    { id: 2, name: 'Pirata', desc: 'Suma a los personajes importantes de cada arco.' },
    { id: 3, name: 'Supernova', desc: 'Suma secundarios con pocas apariciones.' },
    { id: 4, name: 'Yonkou', desc: 'Todos los personajes, hasta los que salen en un par de viñetas.' },
  ];
  let settings = Object.assign({ animeOnly: false, level: 2 }, load('settings', {}));
  let mode = 'daily';
  let game = null;   // { mode, key, targetId, guesses:[ids], status:'playing'|'won'|'lost', hints:[bool] }
  let suggestionIdx = -1, currentSuggestions = [];

  const level = () => LEVELS.find(l => l.id === settings.level) || LEVELS[1];
  const guessable = () => ALL.filter(c => !settings.animeOnly || c.inAnime);
  const poolFor = lv => ALL.filter(c => c.canBeAnswer && (c.tier ?? 4) <= lv && (!settings.animeOnly || c.inAnime));
  const answerPool = () => poolFor(level().id).sort((a, b) => a.id.localeCompare(b.id));
  const poolKey = () => `${settings.animeOnly ? 'anime' : 'all'}:${level().id}`;

  // Antes de las dificultades las claves no tenían nivel: eran partidas con todos (Yonkou).
  function migrateOldKeys() {
    const old = new RegExp(`^${STORE}((?:daily:[^:]+|stats|free):(?:all|anime))$`);
    Object.keys(localStorage).forEach(k => {
      const m = k.match(old);
      if (!m) return;
      if (localStorage.getItem(`${k}:4`) === null) {
        const v = JSON.parse(localStorage.getItem(k));
        if (v && v.key) v.key = `${m[1]}:4`;
        localStorage.setItem(`${k}:4`, JSON.stringify(v));
      }
      localStorage.removeItem(k);
    });
  }

  // ---------------------------------------------------------------- comparación
  const zoanFamily = t => t.startsWith('Zoan') ? 'Zoan' : t;
  const setEq = (a, b) => a.length === b.length && a.every(x => b.includes(x));
  const overlap = (a, b) => a.some(x => b.includes(x));

  function compare(t, g) {
    const T = t.clues, G = g.clues;
    const out = {};
    out.gender = T.gender === G.gender ? 'ok' : 'no';
    out.race = (!T.race || !G.race) ? 'unk' : T.race === G.race ? 'ok' : 'no';

    const tAff = T.affiliations.map(a => a.name), gAff = G.affiliations.map(a => a.name);
    out.affiliation = (T.affiliation || null) === (G.affiliation || null) ? 'ok'
      : overlap(tAff, gAff) ? 'partial' : 'no';

    out.region = (!T.region || !G.region) ? 'unk' : T.region === G.region ? 'ok'
      : T.regionGroup === G.regionGroup ? 'partial' : 'no';

    const tf = T.devilFruit, gf = G.devilFruit;
    out.fruit = setEq(tf, gf) ? 'ok'
      : (tf.length && gf.length && overlap(tf.map(zoanFamily), gf.map(zoanFamily))) ? 'partial' : 'no';

    out.haki = setEq(T.haki, G.haki) ? 'ok' : overlap(T.haki, G.haki) ? 'partial' : 'no';

    const tb = T.bountyKnown ? (T.bounty ?? 0) : null, gb = G.bountyKnown ? (G.bounty ?? 0) : null;
    if (tb === null || gb === null) out.bounty = ['unk'];
    else if (tb === gb) out.bounty = ['ok'];
    else out.bounty = ['no', tb > gb ? 'up' : 'down'];

    if (!T.debutChapter || !G.debutChapter) out.debut = ['unk'];
    else if (T.debutChapter === G.debutChapter) out.debut = ['ok'];
    else out.debut = [T.debutArc === G.debutArc ? 'partial' : 'no', T.debutChapter > G.debutChapter ? 'up' : 'down'];
    return out;
  }

  // ---------------------------------------------------------------- textos de celdas
  function bountyText(k) {
    if (!k.bountyKnown) return { v: '?', s: 'desconocida' };
    if (!k.bounty) return { v: 'Ninguna' };
    const b = k.bounty;
    const est = k.bountyEstimated ? (k.bountyCrossGuild ? ' (según rango)' : ' (mínimo)') : '';
    if (k.bountyCrossGuild && b >= 1e8) {
      const sym = b >= 1e9 ? '♛'.repeat(Math.round(b / 1e9)) : '★'.repeat(Math.round(b / 1e8));
      return { v: sym, s: `฿${fmtNum(b / 1e6)} M · Cross Guild${est}` };
    }
    const v = b >= 1e6 ? `฿${fmtNum(b / 1e6)} M` : `฿${fmtNum(b)}`;
    return { v, s: (k.bountyCrossGuild ? 'Cross Guild' : '') + est };
  }

  function cellsFor(c, res) {
    const k = c.clues;
    const b = bountyText(k);
    return [
      ['Género', res.gender, k.gender],
      ['Raza', res.race, k.race || '?'],
      ['Afiliación', res.affiliation, (k.affiliation || 'Ninguna'), k.affiliationFormer ? 'ex miembro' : ''],
      ['Región', res.region, k.region || '?'],
      ['Fruta del diablo', res.fruit, k.devilFruit.length ? k.devilFruit.join(' + ') : 'Ninguna'],
      ['Haki', res.haki, k.haki.length ? k.haki.join(', ') : 'Ninguno'],
      ['Recompensa', res.bounty[0], b.v, b.s, res.bounty[1]],
      ['Debut', res.debut[0], k.debutChapter ? `Cap. ${k.debutChapter}` : '?', k.debutArc || '', res.debut[1]],
    ];
  }

  const MARK = { ok: '✓', partial: '≈', no: '✕', unk: '?' };
  const STATUS_TXT = { ok: 'correcto', partial: 'parcial', no: 'incorrecto', unk: 'sin datos' };

  function imgHtml(c, cls = '') {
    return c.image
      ? `<img class="${cls}" src="${esc(c.image)}" alt="" loading="lazy">`
      : `<div class="ph ${cls}">${esc(c.name.slice(0, 1))}</div>`;
  }

  function renderRow(g, res, animate, isWin) {
    const row = document.createElement('div');
    row.className = 'grid';
    row.setAttribute('role', 'row');
    let html = `<div class="cell who${isWin ? ' win' : ''}" title="${esc(g.name)}">${imgHtml(g)}<span class="n">${esc(g.name)}</span></div>`;
    cellsFor(g, res).forEach(([label, st, v, sub, arrow], i) => {
      const delay = animate ? `style="animation-delay:${(i + 1) * 110}ms"` : 'style="animation:none"';
      const arrowHtml = arrow ? `<span class="arrow">${arrow === 'up' ? '▲' : '▼'}</span>` : '';
      const aria = `${label}: ${v}${sub ? ' ' + sub : ''}, ${STATUS_TXT[st]}${arrow ? (arrow === 'up' ? ', la respuesta es mayor' : ', la respuesta es menor') : ''}`;
      html += `<div class="cell ${st}" ${delay} aria-label="${esc(aria)}" title="${esc(label)}">${arrowHtml}
        <span class="mark" aria-hidden="true">${MARK[st]}</span><span class="v">${esc(v)}</span>${sub ? `<small>${esc(sub)}</small>` : ''}</div>`;
    });
    row.innerHTML = html;
    if (!animate) row.querySelector('.who').style.animation = 'none';
    return row;
  }

  // ---------------------------------------------------------------- partida
  function newGame(m) {
    const pool = answerPool();
    if (m === 'daily') {
      const key = `daily:${todayKey()}:${poolKey()}`;
      const saved = load(key, null);
      if (saved && BY_ID.has(saved.targetId)) return saved;
      const target = pool[hash(`${todayKey()}|${poolKey()}|log-pose`) % pool.length];
      return { mode: 'daily', key, targetId: target.id, guesses: [], status: 'playing', hints: [false, false, false] };
    }
    const key = `free:${poolKey()}`;
    const saved = load(key, null);
    if (saved && saved.status === 'playing' && BY_ID.has(saved.targetId)) return saved;
    const target = pool[Math.floor(Math.random() * pool.length)];
    return { mode: 'free', key, targetId: target.id, guesses: [], status: 'playing', hints: [false, false, false] };
  }

  function persist() { save(game.key, game); }

  function startMode(m, fresh = false) {
    mode = m;
    document.querySelectorAll('.mode').forEach(b => b.classList.toggle('active', b.dataset.mode === m));
    if (fresh && m === 'free') localStorage.removeItem(STORE + `free:${poolKey()}`);
    game = newGame(m);
    persist();
    renderAll();
  }

  function renderAll() {
    const target = BY_ID.get(game.targetId);
    const rows = $('#rows');
    rows.innerHTML = '';
    [...game.guesses].reverse().forEach(id => {
      const g = BY_ID.get(id);
      rows.appendChild(renderRow(g, compare(target, g), false, id === game.targetId));
    });
    renderInfo();
    renderHints();
    renderResult();
  }

  function renderLevels() {
    const box = $('#levels');
    box.innerHTML = LEVELS.map(l => {
      const on = l.id === level().id;
      const bars = [1, 2, 3, 4].map(i => `<span class="${i <= l.id ? 'on' : ''}"></span>`).join('');
      return `<button type="button" class="level lv${l.id}" role="radio" aria-checked="${on}" data-level="${l.id}"
          aria-label="${esc(l.name)}, ${fmtNum(poolFor(l.id).length)} personajes"><span class="bars" aria-hidden="true">${bars}</span>${esc(l.name)}
          <span class="cnt">${fmtNum(poolFor(l.id).length)} personajes</span></button>`;
    }).join('');
    $('#levelDesc').textContent = level().desc;
  }

  function renderInfo() {
    renderLevels();
    const pool = answerPool().length;
    const where = settings.animeOnly ? 'del anime' : 'canon';
    const chip = `<span class="lv-chip lv${level().id}">${esc(level().name)}</span>`;
    $('#modeInfo').innerHTML = mode === 'daily'
      ? `${chip} Personaje del día <b>#${dayNumber()}</b> · entre <b>${fmtNum(pool)}</b> personajes ${where}`
      : `${chip} Modo libre · entre <b>${fmtNum(pool)}</b> personajes ${where}`;
    const n = game.guesses.length;
    $('#attempts').textContent = n ? `${n} intento${n === 1 ? '' : 's'}` : 'Probá con cualquier personaje para empezar';
    const playing = game.status === 'playing';
    $('#btnGiveUp').hidden = !(playing && n > 0);
    $('#guessInput').disabled = !playing;
    $('#search').hidden = !playing;
  }

  function guess(id) {
    if (game.status !== 'playing' || game.guesses.includes(id)) return;
    const target = BY_ID.get(game.targetId), g = BY_ID.get(id);
    game.guesses.push(id);
    const won = id === game.targetId;
    $('#rows').prepend(renderRow(g, compare(target, g), true, won));
    if (won) finish('won');
    persist();
    renderInfo();
    renderHints();
    if (won) setTimeout(renderResult, 1100); else renderResult();
  }

  function finish(status) {
    game.status = status;
    if (game.mode === 'daily') {
      const st = load(`stats:${poolKey()}`, { played: 0, wins: 0, streak: 0, maxStreak: 0, totalGuesses: 0, lastWin: null });
      st.played++;
      if (status === 'won') {
        const y = new Date(); y.setDate(y.getDate() - 1);
        const yKey = `${y.getFullYear()}-${String(y.getMonth() + 1).padStart(2, '0')}-${String(y.getDate()).padStart(2, '0')}`;
        st.streak = st.lastWin === yKey ? st.streak + 1 : 1;
        st.maxStreak = Math.max(st.maxStreak, st.streak);
        st.wins++; st.totalGuesses += game.guesses.length; st.lastWin = todayKey();
      } else st.streak = 0;
      save(`stats:${poolKey()}`, st);
    }
    persist();
  }

  // ---------------------------------------------------------------- pistas
  function hintContent(i, t) {
    const k = t.clues;
    if (i === 0) {
      if (k.devilFruitNames.length) return esc(k.devilFruitNames.join(' + '));
      if (k.devilFruit.length) return `Tiene una fruta ${esc(k.devilFruit.join(' + '))}, pero no se sabe cuál`;
      return 'No comió ninguna fruta';
    }
    if (i === 1) return t.image ? '<canvas width="72" height="72" data-pixel></canvas>' : 'No hay imagen';
    const words = t.name.split(' ').length;
    return `Empieza con «<b>${esc(t.name[0])}</b>» · ${words} palabra${words > 1 ? 's' : ''}`;
  }

  function pixelate(canvas, url) {
    const img = new Image();
    img.onload = () => {
      const s = 9, tmp = document.createElement('canvas');
      tmp.width = s; tmp.height = s;
      tmp.getContext('2d').drawImage(img, 0, 0, s, s);
      const ctx = canvas.getContext('2d');
      ctx.imageSmoothingEnabled = false;
      ctx.drawImage(tmp, 0, 0, canvas.width, canvas.height);
    };
    img.src = url;
  }

  function renderHints() {
    const t = BY_ID.get(game.targetId), n = game.guesses.length;
    const titles = ['Fruta del diablo', 'Cara pixelada', 'Nombre'];
    const box = $('#hints');
    box.innerHTML = '';
    titles.forEach((title, i) => {
      const unlocked = n >= HINT_AT[i];
      const open = game.hints[i] || game.status !== 'playing';   // al terminar se muestran todas
      const el = document.createElement(open ? 'div' : 'button');
      el.className = 'hint' + (open ? ' open' : unlocked ? ' ready' : '');
      if (open) el.innerHTML = `<b>${title}</b><span>${hintContent(i, t)}</span>`;
      else if (unlocked) {
        el.type = 'button';
        el.innerHTML = `<b>${title}</b><span>Tocá para ver la pista</span>`;
        el.addEventListener('click', () => { game.hints[i] = true; persist(); renderHints(); });
      } else {
        el.disabled = true;
        const left = HINT_AT[i] - n;
        el.innerHTML = `<b>${title}</b><span>En ${left} intento${left === 1 ? '' : 's'}</span>`;
      }
      box.appendChild(el);
    });
    const cv = box.querySelector('canvas[data-pixel]');
    if (cv) pixelate(cv, t.image);
  }

  // ---------------------------------------------------------------- resultado
  let countdownTimer = null;
  function renderResult() {
    const box = $('#result');
    clearInterval(countdownTimer);
    if (game.status === 'playing') { box.hidden = true; return; }
    const t = BY_ID.get(game.targetId), n = game.guesses.length;
    const won = game.status === 'won';
    box.innerHTML = `
      ${t.image ? `<img class="portrait" src="${esc(t.image)}" alt="">` : ''}
      <h2>${won ? '¡Bien ahí!' : 'Era'} ${won ? `Era <span>${esc(t.name)}</span>` : esc(t.name)}</h2>
      <p>${won ? `Lo encontraste en <b>${n}</b> intento${n === 1 ? '' : 's'}.` : 'Esta vez se te escapó.'}
         ${t.clues.debutChapter ? `Debutó en el capítulo ${t.clues.debutChapter} (${esc(t.clues.debutArc)})` : ''}${t.chapters ? ` y aparece en ${fmtNum(t.chapters)} capítulo${t.chapters === 1 ? '' : 's'}.` : t.clues.debutChapter ? '.' : ''}</p>
      <div class="btns">
        <a class="btn alt" href="${esc(t.wikiUrl)}" target="_blank" rel="noopener">Leer sobre ${esc(t.name)} en la wiki ↗</a>
        ${game.mode === 'daily'
          ? `<button class="btn alt" id="btnShare" type="button">Copiar resultado</button>
             <button class="btn" id="btnGoFree" type="button">Jugar modo libre</button>`
          : `<button class="btn" id="btnAgain" type="button">Otro personaje</button>`}
      </div>
      ${game.mode === 'daily' ? '<p>Próximo personaje en <span class="countdown" id="countdown"></span></p>' : ''}`;
    box.hidden = false;
    $('#btnShare')?.addEventListener('click', share);
    $('#btnGoFree')?.addEventListener('click', () => startMode('free'));
    $('#btnAgain')?.addEventListener('click', () => startMode('free', true));
    if (game.mode === 'daily') {
      const tick = () => {
        const now = new Date(), next = new Date(now); next.setHours(24, 0, 0, 0);
        const s = Math.max(0, Math.floor((next - now) / 1000));
        const el = $('#countdown');
        if (el) el.textContent = [s / 3600, (s % 3600) / 60, s % 60].map(x => String(Math.floor(x)).padStart(2, '0')).join(':');
        if (s === 0) location.reload();
      };
      tick(); countdownTimer = setInterval(tick, 1000);
    }
  }

  // Texto compacto para compartir: un cuadradito por intento según qué tan cerca estuvo
  // (🟥 lejos, 🟧 algo, 🟨 cerca, 🟩 el correcto), sin revelar al personaje.
  const SITE_URL = 'https://zorzolitomas.github.io/logpose/';
  function shareText() {
    const t = BY_ID.get(game.targetId), n = game.guesses.length;
    const squares = game.guesses.map(id => {
      if (id === game.targetId) return '🟩';
      const r = compare(t, BY_ID.get(id));
      const vals = [r.gender, r.race, r.affiliation, r.region, r.fruit, r.haki, r.bounty[0], r.debut[0]];
      const score = vals.reduce((s, v) => s + (v === 'ok' ? 1 : v === 'partial' ? 0.5 : 0), 0);
      return score >= 5 ? '🟨' : score >= 3 ? '🟧' : '🟥';
    });
    // Partidas muy largas: los primeros y el final, para que entre en una línea.
    const trail = squares.length > 12 ? [...squares.slice(0, 10), '…', squares[squares.length - 1]] : squares;
    const used = game.hints.filter(Boolean).length;
    const tries = `${n} intento${n === 1 ? '' : 's'}`;
    const result = game.status === 'won'
      ? `✅ ${tries} · ${used ? `${used} pista${used === 1 ? '' : 's'}` : 'sin pistas'}`
      : `❌ Me rendí tras ${tries}`;
    return [`🧭 Log Pose #${dayNumber()} · ${level().name}`, result, trail.join(''), SITE_URL].join('\n');
  }

  function share() {
    const text = shareText();
    const fallback = () => {
      // Sin permiso para el portapapeles: copiar a la vieja usanza.
      const ta = document.createElement('textarea');
      ta.value = text; ta.setAttribute('readonly', ''); ta.style.cssText = 'position:fixed;opacity:0';
      document.body.appendChild(ta); ta.select();
      let ok = false; try { ok = document.execCommand('copy'); } catch { /* nada */ }
      ta.remove();
      if (ok) toast('Resultado copiado');
      else window.prompt('Copiá tu resultado:', text);
    };
    if (navigator.clipboard?.writeText) navigator.clipboard.writeText(text).then(() => toast('Resultado copiado'), fallback);
    else fallback();
  }

  // ---------------------------------------------------------------- buscador
  let INDEX = [];
  function buildIndex() {
    INDEX = ALL.map(c => ({ c, keys: [norm(c.name), ...(ALIASES[c.id] || []).map(norm)], aliases: ALIASES[c.id] || [] }));
  }

  function search(q) {
    const nq = norm(q);
    if (!nq) return [];
    const words = nq.split(' ');
    const allowed = new Set(guessable().map(c => c.id));
    const res = [];
    for (const { c, keys, aliases } of INDEX) {
      if (!allowed.has(c.id) || game.guesses.includes(c.id)) continue;
      let best = 0, via = null;
      keys.forEach((k, i) => {
        let s = 0;
        const kw = k.split(' ');
        if (k === nq) s = 6;                                   // nombre o apodo exacto
        else if (kw.includes(nq)) s = 5;                        // una palabra exacta («kuma»)
        else if (k.startsWith(nq)) s = 4;
        else if (words.every(w => kw.some(x => x.startsWith(w)))) s = 3;
        else if (k.includes(nq)) s = 1;
        if (s > best) { best = s; via = i === 0 ? null : aliases[i - 1]; }
      });
      // Si el nombre real ya coincide, no hace falta mostrar el apodo.
      if (via && (keys[0].startsWith(nq) || words.every(w => keys[0].split(' ').some(kw => kw.startsWith(w))))) via = null;
      if (best) res.push({ c, s: best, via });
    }
    res.sort((a, b) => b.s - a.s || (b.c.canBeAnswer - a.c.canBeAnswer) || a.c.name.length - b.c.name.length || a.c.name.localeCompare(b.c.name));
    return res.slice(0, 8);
  }

  function renderSuggestions(list) {
    const ul = $('#suggestions');
    currentSuggestions = list;
    suggestionIdx = list.length ? 0 : -1;
    if (!$('#guessInput').value.trim()) { ul.hidden = true; return; }
    ul.innerHTML = list.length
      ? list.map(({ c, via }, i) => `<li role="option" data-id="${esc(c.id)}" aria-selected="${i === 0}">
          ${imgHtml(c)}<span><span class="s-name">${esc(c.name)}</span>${via ? `<br><span class="s-alias">${esc(via)}</span>` : ''}</span></li>`).join('')
      : '<li class="empty">No encontré a nadie con ese nombre</li>';
    ul.hidden = false;
  }

  function moveSelection(d) {
    if (!currentSuggestions.length) return;
    suggestionIdx = (suggestionIdx + d + currentSuggestions.length) % currentSuggestions.length;
    $('#suggestions').querySelectorAll('li[data-id]').forEach((li, i) => {
      li.setAttribute('aria-selected', i === suggestionIdx);
      if (i === suggestionIdx) li.scrollIntoView({ block: 'nearest' });
    });
  }

  function pick(id) {
    $('#guessInput').value = '';
    $('#suggestions').hidden = true;
    guess(id);
    $('#guessInput').focus();
  }

  // ---------------------------------------------------------------- diálogos
  function openStats() {
    const st = load(`stats:${poolKey()}`, { played: 0, wins: 0, streak: 0, maxStreak: 0, totalGuesses: 0 });
    const avg = st.wins ? (st.totalGuesses / st.wins).toFixed(1).replace('.', ',') : '–';
    $('#statsBody').innerHTML = [
      [st.played, 'Jugadas'], [st.wins, 'Ganadas'], [st.streak, 'Racha'], [avg, 'Intentos prom.'],
    ].map(([n, l]) => `<div><div class="num">${n}</div><div class="lbl">${l}</div></div>`).join('')
      + `<p class="muted" style="grid-column:1/-1">Dificultad <span class="lv-chip lv${level().id}">${esc(level().name)}</span>${settings.animeOnly ? ' (sin spoilers)' : ''} · Racha máxima: ${st.maxStreak}.</p>`;
    $('#dlgStats').showModal();
  }

  function openSettings() {
    $('#optAnimeOnly').checked = settings.animeOnly;
    const inLevel = c => c.canBeAnswer && (c.tier ?? 4) <= level().id;
    const all = ALL.filter(inLevel).length, anime = ALL.filter(c => inLevel(c) && c.inAnime).length;
    $('#poolInfo').textContent = `En ${level().name}: ${fmtNum(all)} posibles respuestas · Sin spoilers: ${fmtNum(anime)}.`;
    $('#dlgSettings').showModal();
  }

  // ---------------------------------------------------------------- inicio
  function wire() {
    const input = $('#guessInput');
    input.addEventListener('input', () => renderSuggestions(search(input.value)));
    input.addEventListener('keydown', e => {
      if (e.key === 'ArrowDown') { e.preventDefault(); moveSelection(1); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); moveSelection(-1); }
      else if (e.key === 'Enter') { e.preventDefault(); if (suggestionIdx >= 0) pick(currentSuggestions[suggestionIdx].c.id); }
      else if (e.key === 'Escape') $('#suggestions').hidden = true;
    });
    $('#suggestions').addEventListener('mousedown', e => {
      const li = e.target.closest('li[data-id]');
      if (li) { e.preventDefault(); pick(li.dataset.id); }
    });
    document.addEventListener('click', e => { if (!e.target.closest('#search')) $('#suggestions').hidden = true; });
    document.querySelectorAll('.mode').forEach(b => b.addEventListener('click', () => startMode(b.dataset.mode)));
    $('#levels').addEventListener('click', e => {
      const b = e.target.closest('[data-level]');
      if (!b || Number(b.dataset.level) === settings.level) return;
      settings.level = Number(b.dataset.level); save('settings', settings);
      startMode(mode);
    });
    // Rendirse pide un segundo toque para confirmar (sin ventanas emergentes).
    let giveUpTimer = null;
    $('#btnGiveUp').addEventListener('click', e => {
      const btn = e.currentTarget;
      if (!btn.dataset.armed) {
        btn.dataset.armed = '1'; btn.textContent = '¿Seguro? Tocá otra vez';
        giveUpTimer = setTimeout(() => { delete btn.dataset.armed; btn.textContent = 'Rendirse'; }, 3500);
        return;
      }
      clearTimeout(giveUpTimer); delete btn.dataset.armed; btn.textContent = 'Rendirse';
      finish('lost'); renderInfo(); renderHints(); renderResult();
    });
    $('#btnHelp').addEventListener('click', () => $('#dlgHelp').showModal());
    $('#btnStats').addEventListener('click', openStats);
    $('#btnSettings').addEventListener('click', openSettings);
    $('#optAnimeOnly').addEventListener('change', e => {
      settings.animeOnly = e.target.checked; save('settings', settings); startMode(mode);
    });
  }

  fetch(DATA_URL, { cache: 'no-cache' }).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(data => {
    ALL = data.characters;
    ARCS = data.arcs;
    BY_ID = new Map(ALL.map(c => [c.id, c]));
    buildIndex();
    wire();
    if (!load('seenHelp', false)) { save('seenHelp', true); $('#dlgHelp').showModal(); }
    migrateOldKeys();
    startMode('daily');
    $('#guessInput').focus();
  }).catch(err => {
    $('#modeInfo').textContent = 'No pude cargar los personajes. Abrí la página con el servidor local (ver README).';
    console.error(err);
  });
})();
