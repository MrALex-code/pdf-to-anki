'use strict';
const $ = id => document.getElementById(id);
const MAX_DRAFT_BYTES = 4 * 1024 * 1024;
const state = {token: null, file: null, cards: [], index: 0, pages: 0, mode: 'offline', name: '', busy: false, maxPdfBytes: 20 * 1024 * 1024};
const mode = () => document.querySelector('input[name="mode"]:checked').value;
const model = () => $('model').value.trim();
const included = () => state.cards.filter(card => !card.skipped);
const key = s => s.trim().replace(/\s+/gu, ' ').toLocaleLowerCase('fr');
function duplicates(cards) {
  const counts = new Map();
  for (const card of cards) counts.set(key(card.question), (counts.get(key(card.question)) || 0) + 1);
  return [...counts.values()].filter(count => count > 1).length;
}
function issue(cards) {
  if (!cards.length) return 'Aucune carte sélectionnée.';
  if (cards.some(card => !card.question.trim() || !card.answer.trim())) return 'Complète les rectos et versos vides ou ignore les cartes concernées.';
  const count = duplicates(cards);
  return count ? `${count} groupe(s) de rectos identiques : distingue-les ou ignore les cartes concernées avant l'export.` : '';
}
function message(text = '', error = false) {
  const target = error ? $('error') : $('status');
  const other = error ? $('status') : $('error');
  other.hidden = true;
  target.textContent = text;
  target.hidden = !text;
}
function syncNavigation(screen) {
  document.querySelectorAll('nav button[data-screen]').forEach(button => {
    if (button.dataset.screen === screen) button.setAttribute('aria-current', 'step');
    else button.removeAttribute('aria-current');
    button.disabled = state.busy || (button.dataset.screen !== 'import' && !state.cards.length);
  });
  document.querySelectorAll('[data-step]').forEach(step => {
    if (step.dataset.step === screen) step.setAttribute('aria-current', 'step');
    else step.removeAttribute('aria-current');
  });
}
function show(screen) {
  if (state.busy || (screen !== 'import' && !state.cards.length)) return;
  document.querySelectorAll('.screen').forEach(section => { section.hidden = section.id !== screen; });
  syncNavigation(screen);
  if (screen === 'review') renderCard();
  if (screen === 'export') renderCounts();
  $(screen + '-title').focus();
}
function renderCounts() {
  const cards = included();
  const warning = issue(cards);
  $('included-count').textContent = String(cards.length);
  $('skipped-count').textContent = String(state.cards.length - cards.length);
  $('duplicate-warning').textContent = warning;
  $('duplicate-warning').hidden = !warning;
  $('export-warning').textContent = warning;
  $('export-warning').hidden = !warning;
  $('export-count').textContent = `${cards.length} carte(s) sélectionnée(s) · ${state.cards.length - cards.length} ignorée(s)`;
  for (const name of ['download-anki', 'download-md']) $(name).disabled = !!warning || state.busy;
  $('prepare-export').disabled = !state.cards.length || state.busy;
  $('save-draft').hidden = !state.cards.length;
  $('save-draft').disabled = state.busy;
}
function renderCard() {
  $('document-name').textContent = state.name;
  $('document-meta').textContent = `${state.pages} page(s)`;
  $('generation-mode').textContent = state.mode === 'ollama' ? 'Ollama' : 'Hors ligne';
  const card = state.cards[state.index];
  $('editor').hidden = !card;
  $('empty-review').hidden = !!card;
  if (card) {
    $('page-reference').textContent = [card.section, card.page ? `Début de section · p. ${card.page}` : 'Page non déterminée'].filter(Boolean).join(' — ');
    $('question').value = card.question;
    $('answer').value = card.answer;
    $('card-position').textContent = `Carte ${state.index + 1} sur ${state.cards.length}`;
    $('previous').disabled = state.index === 0;
    $('next').disabled = state.index >= state.cards.length - 1;
    $('skip').textContent = card.skipped ? 'Réintégrer' : 'Ignorer';
    $('skip').setAttribute('aria-pressed', String(card.skipped));
    $('skipped-label').hidden = !card.skipped;
    $('answer-panel').hidden = false;
    $('toggle-answer').textContent = 'Masquer la réponse';
    $('toggle-answer').setAttribute('aria-expanded', 'true');
  }
  renderCounts();
}
function refreshImport() {
  const ollama = mode() === 'ollama';
  $('model-field').hidden = !ollama;
  $('generate').disabled = !state.token || !state.file || state.file.size > state.maxPdfBytes || state.busy || (ollama && !model());
}
function setBusy(value) {
  state.busy = value;
  $('pdf').disabled = value;
  $('draft-file').disabled = value;
  document.querySelectorAll('input[name="mode"]').forEach(input => { input.disabled = value; });
  $('model').disabled = value;
  syncNavigation(document.querySelector('.screen:not([hidden])').id);
  refreshImport();
  renderCounts();
}
async function post(path, body, contentType, extras = {}) {
  const response = await fetch(path, {method:'POST', headers:{'Content-Type':contentType, 'X-CSRF-Token':state.token, ...extras}, body, credentials:'same-origin', cache:'no-store'});
  if (!response.ok) {
    let error = 'Action impossible. Vérifie que Cartéclat est toujours ouvert.';
    try { error = (await response.json()).error || error; } catch (_) { /* no sensitive content */ }
    throw new Error(error);
  }
  return response;
}
$('pdf').addEventListener('change', event => {
  state.file = event.target.files[0] || null;
  $('selected-file').textContent = state.file ? `${state.file.name} · ${(state.file.size / 1048576).toFixed(2)} Mio` : 'Aucun document sélectionné.';
  if (state.file && state.file.size > state.maxPdfBytes) message('Le PDF dépasse la limite de 20 Mio.',true);
  else message();
  refreshImport();
});
document.querySelectorAll('input[name="mode"]').forEach(input => input.addEventListener('change', refreshImport));
$('model').addEventListener('input',refreshImport);
$('generate').addEventListener('click', async () => {
  if (!state.file || state.busy) return;
  if (state.cards.length && !window.confirm('Remplacer les cartes de cet atelier par une nouvelle génération ?')) return;
  const chosenFile = state.file;
  const extra = mode() === 'ollama' ? {'X-Ollama-Model': model()} : {};
  setBusy(true);
  message(mode() === 'ollama' ? 'Génération en cours… Le serveur Ollama local choisi est sollicité.' : 'Génération en cours… Le traitement reste sur ton ordinateur.');
  try {
    const result = await (await post('/api/generate', chosenFile, 'application/pdf', extra)).json();
    state.cards = result.cards.map(card => ({...card, skipped:false}));
    state.pages = result.pages;
    state.mode = result.mode;
    state.name = chosenFile.name;
    state.index = 0;
    message(`${state.cards.length} carte(s) générée(s). Relis-les avant l’export.`);
    setBusy(false);
    show('review');
  } catch (error) { message(error.message || 'Impossible de générer les cartes.', true); }
  finally { setBusy(false); }
});
document.querySelectorAll('button[data-screen]').forEach(button => button.addEventListener('click', () => { if (!state.busy) { message(); show(button.dataset.screen); } }));
$('previous').addEventListener('click', () => { if (state.index > 0) { state.index--; renderCard(); if ($('previous').disabled) $('next').focus(); } });
$('next').addEventListener('click', () => { if (state.index < state.cards.length - 1) { state.index++; renderCard(); if ($('next').disabled) $('previous').focus(); } });
for (const field of ['question', 'answer']) $(field).addEventListener('input', () => { if (state.cards[state.index]) { state.cards[state.index][field] = $(field).value; renderCounts(); } });
$('toggle-answer').addEventListener('click', () => {
  const hide = !$('answer-panel').hidden;
  $('answer-panel').hidden = hide;
  $('toggle-answer').setAttribute('aria-expanded', String(!hide));
  $('toggle-answer').textContent = hide ? 'Afficher la réponse' : 'Masquer la réponse';
});
$('skip').addEventListener('click', () => { const card = state.cards[state.index]; if (card) { card.skipped = !card.skipped; renderCard(); } });
$('delete').addEventListener('click', () => {
  if (!state.cards[state.index] || !window.confirm('Supprimer définitivement cette carte de l’atelier ?')) return;
  state.cards.splice(state.index, 1);
  state.index = Math.max(0, Math.min(state.index, state.cards.length - 1));
  renderCard();
  syncNavigation('review');
  if (!state.cards.length) $('empty-review').focus();
});
function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url; link.download = filename;
  document.body.append(link); link.click(); link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function exactFields(value, fields) {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
    && Object.keys(value).length === fields.length && fields.every(field => Object.hasOwn(value, field));
}
function draftText(value, limit) {
  return typeof value === 'string' && !/[\u0000\uD800-\uDFFF]/u.test(value) && value.length <= limit * 2 && [...value].length <= limit;
}
function validDraft(value) {
  const integer = (n, min, max) => Number.isInteger(n) && n >= min && n <= max;
  return exactFields(value, ['format','version','name','pages','mode','index','cards'])
    && value.format === 'carteclat-draft' && value.version === 1
    && draftText(value.name, 500) && !!value.name.trim() && integer(value.pages, 1, 150)
    && ['offline','ollama'].includes(value.mode) && Array.isArray(value.cards)
    && integer(value.cards.length, 1, 500) && integer(value.index, 0, value.cards.length - 1)
    && value.cards.every(card => exactFields(card, ['question','answer','section','page','skipped'])
      && draftText(card.question, 4000) && draftText(card.answer, 20000) && draftText(card.section, 500)
      && (card.page === null || integer(card.page, 1, value.pages)) && typeof card.skipped === 'boolean');
}
$('save-draft').addEventListener('click', () => {
  if (state.busy || !state.cards.length) return;
  const value = {format:'carteclat-draft', version:1, name:state.name, pages:state.pages, mode:state.mode, index:state.index,
    cards:state.cards.map(({question,answer,section,page,skipped}) => ({question,answer,section,page,skipped}))};
  if (!validDraft(value)) return message('Certaines données du brouillon sont invalides.',true);
  const blob = new Blob([JSON.stringify(value)], {type:'application/json'});
  if (blob.size > MAX_DRAFT_BYTES) return message('Le brouillon dépasse 4 Mio. Réduis le nombre de cartes.',true);
  downloadBlob(blob, 'carteclat-brouillon.json');
  message('Brouillon téléchargé. Il contient tes cartes en clair, sans PDF : conserve-le dans un endroit privé.');
});
$('draft-file').addEventListener('change', async event => {
  const input = event.target, file = input.files[0];
  if (!file || state.busy) return;
  message(); setBusy(true);
  try {
    if (file.size > MAX_DRAFT_BYTES) throw new Error('Le brouillon dépasse 4 Mio.');
    let value;
    try { value = JSON.parse(new TextDecoder('utf-8', {fatal:true}).decode(await file.arrayBuffer())); } catch (_) { throw new Error('Ce brouillon JSON est illisible.'); }
    if (!validDraft(value)) throw new Error('Ce fichier n’est pas un brouillon Cartéclat valide.');
    if (state.cards.length && !window.confirm('Remplacer les cartes de cet atelier par ce brouillon ?')) return;
    state.cards = value.cards; state.name = value.name; state.pages = value.pages;
    state.mode = value.mode; state.index = value.index; state.file = null;
    $('pdf').value = ''; $('selected-file').textContent = 'Aucun document sélectionné.';
    setBusy(false); show('review');
    message('Brouillon restauré. Tu peux reprendre tes modifications ou exporter les cartes.');
  } catch (error) { message(error.message || 'Impossible de relire ce brouillon.',true); }
  finally { input.value = ''; setBusy(false); }
});
async function download(format) {
  const cards = included();
  if (state.busy || issue(cards)) return;
  setBusy(true);
  try {
    const response = await post('/api/export', JSON.stringify({format, cards:cards.map(({question,answer,section}) => ({question,answer,section}))}), 'application/json');
    downloadBlob(await response.blob(), format === 'anki' ? 'cartes.csv' : 'cartes.md');
    message('Export préparé. Vérifie le fichier dans tes téléchargements.');
  } catch (error) { message(error.message || 'Impossible d’exporter les cartes.',true); }
  finally { setBusy(false); }
}
$('download-anki').addEventListener('click', () => download('anki'));
$('download-md').addEventListener('click', () => download('md'));
fetch('/api/session', {cache:'no-store', credentials:'same-origin'}).then(response => {
  if (!response.ok) throw new Error();
  return response.json();
}).then(session => { state.token = session.token; state.maxPdfBytes = session.maxPdfBytes; refreshImport(); }).catch(() => message('Impossible de joindre Cartéclat. Relance la commande locale.',true));
