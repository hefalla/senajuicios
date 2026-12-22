/* ══════════════════════════════════════════════════════════════════
   Revisión de Juicios Evaluativos — SENA
   Frontend conectado a Flask APIs + SSE + Nivelación al 70 %
   ══════════════════════════════════════════════════════════════════ */

const SVG = {
  chevDown: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>',
  chevUp: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="18 15 12 9 6 15"/></svg>',
  clock: '<svg class="ic-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>',
  check: '<svg class="ic-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>',
  warn: '<svg class="ic-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
  alert: '<svg class="ic-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>',
  trendUp: '<svg class="ic-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/></svg>',
  copy: '<svg class="ic-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>',
  arrowRight: '<svg class="ic-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/></svg>',
  circle: '<svg class="ic-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/></svg>',
  x: '<svg class="ic-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>',
  download: '<svg class="ic-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>',
  moon: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>',
  sun: '<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/></svg>'
};

const ACTIVOS_ESTADOS = ['EN FORMACION', 'CONDICIONADO'];
const ESTADO_LABELS = {
  'EN FORMACION': 'En formación',
  'CONDICIONADO': 'Condicionado',
  'APLAZADO': 'Aplazado',
  'TRASLADADO': 'Trasladado',
  'RETIRO VOLUNTARIO': 'Retiro vol.',
  'CANCELADO': 'Cancelado'
};

/* ── Estado global de la interfaz ──────────────────────────────── */
let state = {
  step: 'descargar',
  subView: 'resumen',
  serverFichas: [],
  selectedSrvFichaId: '',
  dlFichaOpen: false,
  srvFichaOpen: false,
  compDropdownOpen: false,

  // Datos cargados de la ficha activa
  fichaActiva: '',
  dbData: null,
  consultaData: null,
  rapModo: 'activos',
  apFilter: 'activos',
  compFilter: 'todas',
  selectedCompIdx: 0,
  selectedRapIdx: 0,
  informeAlcance: 'grupo',

  // SSE / tareas en curso
  ocupado: false,
  currentTaskId: null,
  currentEventSource: null,
  activeTaskKind: null, // 'descargar' | 'consultar'
  activeTaskFicha: ''
};

/* ── Utilidades ────────────────────────────────────────────────── */
function esc(str) {
  return String(str ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function showToast(msg) {
  const el = document.getElementById('toast');
  if (!el) return;
  el.textContent = msg;
  el.classList.remove('hidden');
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => el.classList.add('hidden'), 3200);
}

function copyText(text, msg) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(
      () => showToast(msg || 'Copiado al portapapeles'),
      () => _fallbackCopy(text, msg)
    );
  } else {
    _fallbackCopy(text, msg);
  }
}

function _fallbackCopy(text, msg) {
  const ta = document.createElement('textarea');
  ta.value = text;
  ta.style.position = 'fixed';
  ta.style.opacity = '0';
  document.body.appendChild(ta);
  ta.select();
  try { document.execCommand('copy'); showToast(msg || 'Copiado al portapapeles'); }
  catch { showToast('No se pudo copiar automáticamente.'); }
  document.body.removeChild(ta);
}

function estadoLabel(est) {
  return ESTADO_LABELS[est] || est;
}

/* ── Navegación de 3 Pasos y 4 Sub-vistas ──────────────────────── */
function setStep(step) {
  state.step = step;
  ['descargar', 'analizar', 'informe'].forEach(s => {
    document.getElementById('view-' + s).classList.toggle('hidden', s !== step);
    document.getElementById('step-' + s).classList.toggle('active', s === step);
  });
}

function setSubView(sv) {
  state.subView = sv;
  ['resumen', 'aprendices', 'raps', 'actividad'].forEach(k => {
    document.getElementById('sv-' + k).classList.toggle('hidden', k !== sv);
    document.getElementById('sv-btn-' + k).classList.toggle('active', k === sv);
  });
}

function filterAprendicesTo(filterKey) {
  state.apFilter = filterKey;
  setSubView('aprendices');
  renderAprendices();
}

/* ── Paso 1: Listado de fichas del servidor y desplegables ─────── */
async function cargarFichasServidor() {
  try {
    const r = await fetch('/api/fichas');
    if (!r.ok) return;
    const d = await r.json();
    state.serverFichas = d.fichas || [];
    if (state.serverFichas.length > 0 && !state.selectedSrvFichaId) {
      state.selectedSrvFichaId = state.serverFichas[0].ficha;
    }
    renderStep1Dropdowns();
  } catch {
    renderStep1Dropdowns();
  }
}

function openDlFichaDropdown() {
  state.dlFichaOpen = true;
  state.srvFichaOpen = false;
  renderStep1Dropdowns();
}

function toggleDlFichaDropdown(e) {
  if (e) e.stopPropagation();
  state.dlFichaOpen = !state.dlFichaOpen;
  state.srvFichaOpen = false;
  renderStep1Dropdowns();
}

function filterDlFichaDropdown() {
  state.dlFichaOpen = true;
  renderStep1Dropdowns();
}

function pickDlFicha(id) {
  document.getElementById('d_ficha').value = id;
  state.dlFichaOpen = false;
  renderStep1Dropdowns();
}

function toggleServerFichaDropdown(e) {
  if (e) e.stopPropagation();
  state.srvFichaOpen = !state.srvFichaOpen;
  state.dlFichaOpen = false;
  renderStep1Dropdowns();
}

function pickServerFicha(id) {
  state.selectedSrvFichaId = id;
  state.srvFichaOpen = false;
  renderStep1Dropdowns();
}

function renderStep1Dropdowns() {
  const dlMenu = document.getElementById('dl-ficha-menu');
  const dlArrow = document.getElementById('dl-ficha-arrow');
  const q = (document.getElementById('d_ficha')?.value || '').toLowerCase().trim();

  if (dlMenu && dlArrow) {
    dlArrow.innerHTML = state.dlFichaOpen ? SVG.chevUp : SVG.chevDown;
    dlMenu.classList.toggle('hidden', !state.dlFichaOpen);

    if (state.serverFichas.length === 0) {
      dlMenu.innerHTML = `<div class="dd-item"><span class="muted">No hay fichas previas en el servidor. Digite el número de ficha para descargarla.</span></div>`;
    } else {
      const matches = state.serverFichas.filter(f =>
        !q || q === f.ficha.toLowerCase() || f.ficha.includes(q) || (f.denominacion || '').toLowerCase().includes(q)
      );
      const list = matches.length > 0 ? matches : state.serverFichas;
      dlMenu.innerHTML = list.map(f => `
        <button type="button" class="dd-item ${q === f.ficha ? 'selected' : ''}" onclick="pickDlFicha('${esc(f.ficha)}')">
          <div class="dd-row">
            <strong class="font-mono">${esc(f.ficha)}</strong>
            <span class="muted">Seleccionar</span>
          </div>
          <div class="muted">${esc(f.denominacion)}</div>
        </button>
      `).join('');
    }
  }

  const srvSel = document.getElementById('srv-ficha-selected');
  const srvMenu = document.getElementById('srv-ficha-menu');
  const srvArrow = document.getElementById('srv-ficha-arrow');
  const btnConsultarSrv = document.getElementById('btn_dashboard');

  if (srvSel && srvMenu && srvArrow) {
    srvArrow.innerHTML = state.srvFichaOpen ? SVG.chevUp : SVG.chevDown;

    if (state.serverFichas.length === 0) {
      srvSel.innerHTML = `<span class="muted">Aún no hay reportes guardados en el servidor.</span>`;
      srvMenu.innerHTML = `<div class="dd-item"><span class="muted">Descargue una ficha desde SofiaPlus o cargue un archivo Excel.</span></div>`;
      if (btnConsultarSrv) btnConsultarSrv.disabled = true;
    } else {
      if (btnConsultarSrv) btnConsultarSrv.disabled = false;
      const cur = state.serverFichas.find(f => f.ficha === state.selectedSrvFichaId) || state.serverFichas[0];
      state.selectedSrvFichaId = cur.ficha;

      srvSel.innerHTML = `
        <div style="font-weight:700;font-size:0.83rem;word-break:break-word;">Ficha ${esc(cur.ficha)} · ${esc(cur.denominacion)}</div>
        <div class="text-warn" style="font-size:0.76rem;font-weight:600;margin-top:3px;display:inline-flex;align-items:center;gap:5px;">
          ${SVG.clock}<span>Descargado: ${esc(cur.fecha_hora_descarga)}</span>
        </div>
      `;

      srvMenu.innerHTML = state.serverFichas.map(f => {
        const active = f.ficha === cur.ficha;
        return `
          <button type="button" class="dd-item ${active ? 'selected' : ''}" onclick="pickServerFicha('${esc(f.ficha)}')">
            <div class="dd-row">
              <strong style="word-break:break-word;">Ficha <span class="font-mono">${esc(f.ficha)}</span> · ${esc(f.denominacion)}</strong>
              ${active ? `<span class="text-ok">${SVG.check}</span>` : ''}
            </div>
            <div class="muted" style="display:inline-flex;align-items:center;gap:5px;">
              ${SVG.clock}<span>Fecha y hora de descarga: <strong style="color:var(--texto)">${esc(f.fecha_hora_descarga)}</strong></span>
            </div>
          </button>
        `;
      }).join('');
    }
    srvMenu.classList.toggle('hidden', !state.srvFichaOpen);
  }
}

/* ── Carga de Dashboard y Subida manual de Excel ───────────────── */
async function consultarFichaServidor() {
  const ficha = state.selectedSrvFichaId;
  if (!ficha) {
    showToast('Seleccione una ficha guardada en el servidor.');
    return;
  }
  await cargarDashboardPorFicha(ficha);
}

async function cargarDashboardPorFicha(ficha) {
  const btn = document.getElementById('btn_dashboard');
  if (btn) btn.disabled = true;

  try {
    const r = await fetch(`/api/dashboard/${encodeURIComponent(ficha)}`);
    const d = await r.json();
    if (!r.ok) {
      showToast(d.error || 'No se pudo cargar el reporte de la ficha.');
      return;
    }

    state.fichaActiva = ficha;
    state.dbData = d;
    state.apFilter = 'activos';
    state.compFilter = 'todas';
    state.selectedCompIdx = 0;
    state.selectedRapIdx = 0;

    renderDashboard();
    await cargarConsultaRA(ficha);

    document.getElementById('analizar-empty').classList.add('hidden');
    document.getElementById('analizar-content').classList.remove('hidden');
    document.getElementById('informe-empty').classList.add('hidden');
    document.getElementById('informe-content').classList.remove('hidden');
    setStep('analizar');
    setSubView('resumen');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  } catch (err) {
    showToast('Error de conexión: ' + err.message);
  } finally {
    if (btn && state.serverFichas.length > 0) btn.disabled = false;
  }
}

function seleccionarYSubirArchivo() {
  document.getElementById('db_archivo').click();
}

async function subirYcargarDashboard() {
  const input = document.getElementById('db_archivo');
  const archivo = input.files[0];
  const estado = document.getElementById('db_upload_status');
  if (!archivo) return;

  // Detectar número de ficha automáticamente desde el nombre del archivo o desde el campo d_ficha
  const matchNombre = archivo.name.match(/(\d{5,9})/);
  let ficha = (matchNombre ? matchNombre[1] : '') || document.getElementById('d_ficha').value.trim() || state.selectedSrvFichaId;
  if (!ficha) {
    ficha = (window.prompt('Digite el número de ficha correspondiente a este archivo Excel:') || '').trim();
  }
  if (!ficha) {
    input.value = '';
    return;
  }

  const btn = document.getElementById('btn_dashboard_subir');
  btn.disabled = true;
  if (estado) estado.textContent = 'Subiendo ' + archivo.name + '...';

  try {
    const fd = new FormData();
    fd.append('numero_ficha', ficha);
    fd.append('archivo', archivo);

    const r = await fetch('/api/dashboard/subir', { method: 'POST', body: fd });
    const d = await r.json();
    if (!r.ok) {
      showToast(d.error || 'Error al subir el archivo Excel.');
      if (estado) estado.textContent = '';
      return;
    }

    if (estado) estado.textContent = 'Archivo cargado: ' + archivo.name;
    await cargarFichasServidor();
    state.selectedSrvFichaId = d.ficha || ficha;
    renderStep1Dropdowns();
    await cargarDashboardPorFicha(d.ficha || ficha);
    showToast('Archivo procesado correctamente.');
  } catch (err) {
    showToast('Error de red al subir: ' + err.message);
    if (estado) estado.textContent = '';
  } finally {
    btn.disabled = false;
    input.value = '';
  }
}

/* ── Renderizado del Dashboard (Paso 2) ────────────────────────── */
function renderDashboard() {
  const d = state.dbData;
  if (!d) return;
  const m = d.ficha_meta || {};
  const gr = d.grupo_resumen || {
    umbral_pct: 70,
    linea_base_raps: 0,
    total_raps_programa: 0,
    activos_atrasados: 0,
    activos_al_dia: 0,
    activos_adelantados: 0
  };

  document.getElementById('an-ficha-title').textContent =
    `Ficha ${m.ficha || state.fichaActiva} · ${m.denominacion || 'Programa SENA'}`;

  const corteTxt = m.fecha_descarga && m.fecha_descarga !== '—'
    ? `${m.fecha_descarga} · ${m.hora_descarga}`
    : `${m.fecha_reporte || '—'}${m.hora_descarga && m.hora_descarga !== '—' ? ' · ' + m.hora_descarga : ''}`;
  document.getElementById('an-ficha-meta').textContent =
    `Descarga: ${corteTxt} · ${d.aprendices_activos} aprendices activos (de ${d.total_aprendices})`;

  // Ritmo del grupo (70 %)
  const totalProg = Math.max(gr.total_raps_programa || 0, 1);
  const pctGrupo = Math.round((gr.linea_base_raps / totalProg) * 100);
  document.getElementById('res-pace-title').textContent =
    `La mayoría registra ${gr.linea_base_raps} de ${gr.total_raps_programa} resultados evaluados (${pctGrupo} %)`;
  document.getElementById('res-pace-bar').style.width = `${pctGrupo}%`;
  document.getElementById('res-umbral-lbl').textContent = `${gr.umbral_pct} %`;

  // Tarjeta 1: Por nivelar
  document.getElementById('res-atrasados-val').textContent =
    `${gr.activos_atrasados} ${gr.activos_atrasados === 1 ? 'aprendiz' : 'aprendices'} debajo del grupo`;
  document.getElementById('res-atrasados-desc').textContent =
    gr.activos_atrasados > 0
      ? `Tienen resultados pendientes que al menos el ${gr.umbral_pct} % del grupo activo ya cursó.`
      : 'Todos los aprendices activos están al día con los resultados del grupo.';

  // Tarjeta 2: No aprobados
  const nNoAprob = d.ra_no_aprobados || 0;
  document.getElementById('res-noaprob-val').textContent =
    `${nNoAprob} resultado${nNoAprob === 1 ? '' : 's'} No Aprobado${nNoAprob === 1 ? '' : 's'}`;
  const naGlobal = d.no_aprobados_global || [];
  if (naGlobal.length > 0) {
    const nombresUnicos = [...new Set(naGlobal.map(x => x.nombre))].slice(0, 3).join(', ');
    document.getElementById('res-noaprob-desc').textContent = nombresUnicos + (naGlobal.length > 3 ? '...' : '.');
  } else {
    document.getElementById('res-noaprob-desc').textContent = 'No se registran juicios No Aprobados en la ficha.';
  }

  // Tarjeta 3: Adelantados
  document.getElementById('res-adelantados-val').textContent =
    `${gr.activos_adelantados} ${gr.activos_adelantados === 1 ? 'aprendiz' : 'aprendices'} sobre el grupo`;

  // Tarjeta 4: Estado de matrícula (Dona SVG pura)
  const circ = 213.6;
  const ratioAct = d.total_aprendices > 0 ? (d.aprendices_activos / d.total_aprendices) : 0;
  document.getElementById('res-donut-arc').setAttribute('stroke-dasharray', `${(ratioAct * circ).toFixed(1)} ${circ}`);
  document.getElementById('res-donut-text').textContent = `${d.aprendices_activos}/${d.total_aprendices}`;

  const inactivosTotal = Math.max(0, d.total_aprendices - d.aprendices_activos);
  const detalleInact = Object.entries(d.estados || {})
    .filter(([k]) => !ACTIVOS_ESTADOS.includes(k))
    .map(([k, v]) => `${v} ${estadoLabel(k).toLowerCase()}`)
    .join(', ');
  document.getElementById('res-matricula-desc').innerHTML =
    `<strong>${d.aprendices_activos} en formación</strong> · ${inactivosTotal} inactivo${inactivosTotal === 1 ? '' : 's'}${detalleInact ? ' (' + esc(detalleInact) + ')' : ''}`;

  // Actualizar panel unificado del Paso 3 (Informes)
  renderInformePanel();

  renderAprendices();
  renderActividad();
}

/* ── Paso 3: Panel unificado de informes por alcance ───────────── */
function renderInformePanel() {
  const d = state.dbData;
  if (!d) return;
  const m = d.ficha_meta || {};
  const corteTxt = m.fecha_descarga && m.fecha_descarga !== '—'
    ? `${m.fecha_descarga} · ${m.hora_descarga}`
    : `${m.fecha_reporte || '—'}${m.hora_descarga && m.hora_descarga !== '—' ? ' · ' + m.hora_descarga : ''}`;

  const titleEl = document.getElementById('inf-ficha-title');
  const metaEl = document.getElementById('inf-ficha-meta');
  if (titleEl) titleEl.textContent = `Ficha ${m.ficha || state.fichaActiva} · ${m.denominacion || 'Programa SENA'}`;
  if (metaEl) metaEl.textContent = `Descarga: ${corteTxt} · ${d.aprendices_activos} aprendices activos (de ${d.total_aprendices})`;

  // Poblar selector de aprendiz ordenado alfabéticamente
  const sel = document.getElementById('inf-select-aprendiz');
  if (sel) {
    const prevVal = sel.value;
    const aps = [...(d.aprendices || [])].sort((a, b) => (a.nombre || '').localeCompare(b.nombre || '', 'es'));
    sel.innerHTML = aps.map(a =>
      `<option value="${esc(a.doc)}">${esc(a.nombre)} — Doc. ${esc(a.doc)} (${esc(estadoLabel(a.estado))})</option>`
    ).join('');
    if (prevVal && aps.some(a => a.doc === prevVal)) {
      sel.value = prevVal;
    }
  }

  actualizarContadoresInforme();
  setInformeAlcance(state.informeAlcance || 'grupo');
}

function actualizarContadoresInforme() {
  const d = state.dbData;
  if (!d) return;
  const gr = d.grupo_resumen || {};
  const soloActivos = document.getElementById('c_activos')?.checked ?? true;

  const cntGrupo = document.getElementById('inf-cnt-grupo');
  if (cntGrupo) {
    cntGrupo.textContent = soloActivos
      ? `${d.aprendices_activos} activos`
      : `${d.total_aprendices} totales`;
  }

  const cntRez = document.getElementById('inf-cnt-rezagados');
  if (cntRez) cntRez.textContent = `${gr.activos_atrasados || 0}`;

  const cntAdel = document.getElementById('inf-cnt-adelantados');
  if (cntAdel) cntAdel.textContent = `${gr.activos_adelantados || 0}`;

  const naItems = (d.no_aprobados_global || []).filter(
    it => ACTIVOS_ESTADOS.includes(it.estado)
  );
  const cntNA = document.getElementById('inf-cnt-noaprob');
  if (cntNA) cntNA.textContent = `${naItems.length}`;
}

function setInformeAlcance(alcance) {
  state.informeAlcance = alcance;
  document.querySelectorAll('#inf-scope-grid .scope-card').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.alcance === alcance);
  });

  const wrapAp = document.getElementById('inf-aprendiz-wrap');
  const wrapTipo = document.getElementById('inf-tipo-wrap');
  const wrapAct = document.getElementById('inf-activos-wrap');
  const optsBox = document.querySelector('.informe-options');

  if (wrapAp) wrapAp.classList.toggle('hidden', alcance !== 'aprendiz');
  if (wrapTipo) wrapTipo.classList.toggle('hidden', alcance === 'aprendiz');
  if (wrapAct) wrapAct.classList.toggle('hidden', alcance !== 'grupo');
  if (optsBox) optsBox.classList.toggle('hidden', alcance === 'aprendiz');

  const lblMap = {
    grupo: 'Generar informe PDF del grupo',
    aprendiz: 'Generar informe PDF del aprendiz',
    rezagados: 'Generar informe PDF de rezagados',
    adelantados: 'Generar informe PDF de adelantados',
    no_aprobados: 'Generar informe PDF de No Aprobados'
  };
  const lblEl = document.getElementById('btn_consultar_lbl');
  if (lblEl) lblEl.textContent = lblMap[alcance] || 'Generar informe PDF';
}

function copiarListadoAlcance() {
  if (!state.dbData) {
    showToast('Carga primero una ficha en el Paso 1.');
    return;
  }
  const alcance = state.informeAlcance || 'grupo';

  if (alcance === 'rezagados') {
    copyActaNivelacion();
    return;
  }

  if (alcance === 'no_aprobados') {
    const items = (state.dbData.no_aprobados_global || []).filter(
      it => ACTIVOS_ESTADOS.includes(it.estado)
    );
    if (items.length === 0) {
      showToast('No hay resultados No Aprobados en aprendices activos para copiar.');
      return;
    }
    const lines = [`Ficha ${state.fichaActiva} — Resultados No Aprobados (aprendices activos):`];
    items.forEach(it => lines.push(`- ${it.nombre} | Doc. ${it.doc} | ${it.ra}`));
    copyText(lines.join('\n'), 'Listado de No Aprobados copiado');
    return;
  }

  if (alcance === 'adelantados') {
    const adel = (state.dbData.aprendices || []).filter(
      a => ACTIVOS_ESTADOS.includes(a.estado) && getAhead(a) > 0
    );
    if (adel.length === 0) {
      showToast('No hay aprendices activos con resultados adelantados para copiar.');
      return;
    }
    const lines = [`Ficha ${state.fichaActiva} — Aprendices adelantados frente al 70 % del grupo:`];
    adel.forEach(a => {
      (a.adelantados_grupo || []).forEach(r => lines.push(`- ${a.nombre} | Doc. ${a.doc} | ${r.ra}`));
    });
    copyText(lines.join('\n'), 'Listado de adelantados copiado');
    return;
  }

  if (alcance === 'aprendiz') {
    const doc = document.getElementById('inf-select-aprendiz')?.value || '';
    if (!doc) {
      showToast('Selecciona un aprendiz para copiar su resumen.');
      return;
    }
    copyAprendiz(doc);
    return;
  }

  // Grupo completo: resumen de aprendices activos/todos
  const soloActivos = document.getElementById('c_activos')?.checked ?? true;
  const lista = (state.dbData.aprendices || []).filter(
    a => !soloActivos || ACTIVOS_ESTADOS.includes(a.estado)
  );
  const lines = [`Ficha ${state.fichaActiva} — Resumen del grupo (${lista.length} aprendices):`];
  lista.forEach(a => {
    lines.push(`- ${a.nombre} | Doc. ${a.doc} | ${a.aprobados}/${a.total_ra} aprobados (${estadoLabel(a.estado)})`);
  });
  copyText(lines.join('\n'), 'Resumen del grupo copiado');
}

/* ── Sub-vista 2B: Aprendices ──────────────────────────────────── */
function getMiss(a) { return (a.faltantes_grupo || []).length; }
function getAhead(a) { return (a.adelantados_grupo || []).length; }

function humanBadges(a) {
  if (!ACTIVOS_ESTADOS.includes(a.estado)) {
    return `<span class="pill pill-muted">${esc(estadoLabel(a.estado))}</span>`;
  }
  const miss = getMiss(a);
  const ahead = getAhead(a);
  const list = [];
  if (a.estado === 'CONDICIONADO') {
    list.push(`<span class="pill pill-warn">Condicionado</span>`);
  }
  if (miss > 0) {
    list.push(`<span class="pill pill-warn">${SVG.warn}<span>Le falta${miss > 1 ? 'n' : ''} ${miss} del grupo</span></span>`);
  }
  if (ahead > 0) {
    list.push(`<span class="pill pill-info">${SVG.trendUp}<span>+${ahead} adelantado${ahead > 1 ? 's' : ''}</span></span>`);
  }
  if (a.no_aprobados > 0) {
    list.push(`<span class="pill pill-err">${SVG.alert}<span>${a.no_aprobados} No aprob.</span></span>`);
  }
  if (list.length === 0) {
    list.push(`<span class="pill pill-ok">${SVG.check}<span>Al día con el grupo</span></span>`);
  }
  return list.join('');
}

function renderAprendices() {
  const d = state.dbData;
  if (!d) return;
  const all = d.aprendices || [];

  const nActivos = all.filter(a => ACTIVOS_ESTADOS.includes(a.estado)).length;
  const nAtrasados = all.filter(a => ACTIVOS_ESTADOS.includes(a.estado) && getMiss(a) > 0).length;
  const nNoAprob = all.filter(a => a.no_aprobados > 0).length;
  const nAdel = all.filter(a => ACTIVOS_ESTADOS.includes(a.estado) && getAhead(a) > 0).length;
  const nAlDia = all.filter(a => ACTIVOS_ESTADOS.includes(a.estado) && getMiss(a) === 0 && getAhead(a) === 0 && a.no_aprobados === 0).length;
  const nInact = all.length - nActivos;

  const chips = [
    { k: 'activos', l: `Activos (${nActivos})` },
    { k: 'atrasados', l: `Por nivelar (${nAtrasados})` },
    { k: 'no_aprob', l: `No aprobados (${nNoAprob})` },
    { k: 'adelantados', l: `Adelantados (${nAdel})` },
    { k: 'al_dia', l: `Al día (${nAlDia})` },
    { k: 'inactivos', l: `Inactivos (${nInact})` }
  ];

  document.getElementById('ap-chips').innerHTML = chips.map(c =>
    `<button type="button" class="chip-btn ${state.apFilter === c.k ? 'active' : ''}" onclick="state.apFilter='${c.k}'; renderAprendices()">${esc(c.l)}</button>`
  ).join('');

  const q = (document.getElementById('ap-search')?.value || '').toLowerCase().trim();
  const sort = document.getElementById('ap-sort')?.value || 'prioridad';

  let rows = all.filter(a => {
    const act = ACTIVOS_ESTADOS.includes(a.estado);
    if (state.apFilter === 'activos' && !act) return false;
    if (state.apFilter === 'atrasados' && (!act || getMiss(a) === 0)) return false;
    if (state.apFilter === 'no_aprob' && a.no_aprobados === 0) return false;
    if (state.apFilter === 'adelantados' && (!act || getAhead(a) === 0)) return false;
    if (state.apFilter === 'al_dia' && (!act || getMiss(a) > 0 || getAhead(a) > 0 || a.no_aprobados > 0)) return false;
    if (state.apFilter === 'inactivos' && act) return false;
    if (q && !a.nombre.toLowerCase().includes(q) && !(a.doc || '').toLowerCase().includes(q)) return false;
    return true;
  });

  rows.sort((a, b) => {
    if (sort === 'adelantados') return getAhead(b) - getAhead(a) || (b.evaluados - a.evaluados);
    if (sort === 'menor') return (a.aprobados / Math.max(a.total_ra, 1)) - (b.aprobados / Math.max(b.total_ra, 1));
    if (sort === 'nombre') return a.nombre.localeCompare(b.nombre);
    const sc = x => (getMiss(x) > 0 ? 100 + getMiss(x) : 0) + (x.no_aprobados * 50) + (getAhead(x) > 0 ? 10 : 0);
    return sc(b) - sc(a);
  });

  const out = document.getElementById('ap-list');
  if (rows.length === 0) {
    out.innerHTML = `<div class="card empty-card"><p class="muted">No se encontraron aprendices para este criterio.</p></div>`;
    return;
  }

  const gr = d.grupo_resumen || { linea_base_raps: 0, total_raps_programa: 1 };
  const basePct = Math.min(100, Math.round((gr.linea_base_raps / Math.max(gr.total_raps_programa, 1)) * 100));

  const tableHtml = `
    <div class="table-wrap">
      <table class="data-table">
        <thead>
          <tr>
            <th>Aprendiz</th>
            <th>Situación frente al grupo (base: ${gr.linea_base_raps} resultados)</th>
            <th>Avance</th>
            <th style="text-align:right;">Consulta</th>
          </tr>
        </thead>
        <tbody>
          ${rows.map(a => {
            const pct = Math.round((a.aprobados / Math.max(a.total_ra, 1)) * 100);
            const miss = getMiss(a);
            const ahead = getAhead(a);
            let cta = 'Detalle';
            if (miss > 0 && ahead > 0) cta = `Ver -${miss} / +${ahead}`;
            else if (miss > 0) cta = `Ver ${miss} faltante${miss > 1 ? 's' : ''}`;
            else if (ahead > 0) cta = `Ver +${ahead} extra${ahead > 1 ? 's' : ''}`;
            return `
              <tr class="clickable" onclick="openAprendizModal('${esc(a.doc)}')">
                <td>
                  <div class="ap-name">${esc(a.nombre)}</div>
                  <div class="ap-doc">Doc. ${esc(a.doc)}</div>
                </td>
                <td><div class="badges-wrap">${humanBadges(a)}</div></td>
                <td>
                  <div class="mini-bar-row">
                    <div class="mini-bar-track">
                      <div class="mini-bar-fill" style="width:${pct}%;background:${miss > 0 ? 'var(--alerta)' : 'var(--exito)'};"></div>
                      <div class="mini-bar-mark" style="left:${basePct}%;" title="Línea base del grupo (${basePct}%)"></div>
                    </div>
                    <span class="font-mono" style="font-weight:600;white-space:nowrap;">${a.aprobados}/${a.total_ra} (${pct}%)</span>
                  </div>
                </td>
                <td style="text-align:right;">
                  <button type="button" class="btn btn-secondary btn-sm" onclick="event.stopPropagation(); openAprendizModal('${esc(a.doc)}')">
                    <span>${cta}</span>${SVG.arrowRight}
                  </button>
                </td>
              </tr>
            `;
          }).join('')}
        </tbody>
      </table>
    </div>
  `;

  const cardsHtml = `
    <div class="ap-cards-mobile">
      ${rows.map(a => {
        const pct = Math.round((a.aprobados / Math.max(a.total_ra, 1)) * 100);
        const miss = getMiss(a);
        const ahead = getAhead(a);
        let cta = 'Ver detalle';
        if (miss > 0 && ahead > 0) cta = `Ver ${miss} faltante y +${ahead} extra`;
        else if (miss > 0) cta = `Ver faltantes (${miss})`;
        else if (ahead > 0) cta = `Ver adelantados (+${ahead})`;
        return `
          <button type="button" class="ap-card" onclick="openAprendizModal('${esc(a.doc)}')">
            <div class="ap-card-top">
              <div style="min-width:0;">
                <div class="ap-name">${esc(a.nombre)}</div>
                <div class="ap-doc">Doc. ${esc(a.doc)}</div>
              </div>
              <span class="font-mono" style="font-weight:700;flex-shrink:0;">${a.aprobados}/${a.total_ra}</span>
            </div>
            <div class="badges-wrap">${humanBadges(a)}</div>
            <div class="ap-card-bottom">
              <div class="mini-bar-track">
                <div class="mini-bar-fill" style="width:${pct}%;background:${miss > 0 ? 'var(--alerta)' : 'var(--exito)'};"></div>
                <div class="mini-bar-mark" style="left:${basePct}%;"></div>
              </div>
              <span class="cta-inline">${cta}${SVG.arrowRight}</span>
            </div>
          </button>
        `;
      }).join('')}
    </div>
  `;

  out.innerHTML = tableHtml + cardsHtml;
}

/* ── Sub-vista 2C: Por Competencia y Resultado (Selección visual) ─ */
async function cargarConsultaRA(ficha) {
  const soloActivos = state.rapModo === 'activos';
  try {
    const r = await fetch(`/api/consulta_ra/${encodeURIComponent(ficha)}?solo_activos=${soloActivos}`);
    if (!r.ok) return;
    state.consultaData = await r.json();
    state.selectedCompIdx = 0;
    state.selectedRapIdx = 0;
    renderRapSection();
  } catch { /* silent */ }
}

function setRapModo(modo) {
  state.rapModo = modo;
  document.getElementById('rap-tog-activos').classList.toggle('active', modo === 'activos');
  document.getElementById('rap-tog-todos').classList.toggle('active', modo === 'todos');
  if (state.fichaActiva) cargarConsultaRA(state.fichaActiva);
}

function toggleCompDropdown(e) {
  if (e) e.stopPropagation();
  state.compDropdownOpen = !state.compDropdownOpen;
  renderRapSection();
}

function selectCompetenciaIdx(idx) {
  state.selectedCompIdx = idx;
  state.selectedRapIdx = 0;
  state.compDropdownOpen = false;
  renderRapSection();
}

function selectRapIdx(idx) {
  state.selectedRapIdx = idx;
  renderRapSection();
}

function badgeForComp(c) {
  if (c.estado === 'sin_evaluar') {
    return `<span class="pill pill-err"><span class="dot"></span>Sin evaluar aún (0 de ${c.total_ras})</span>`;
  }
  if (c.estado === 'con_pendientes') {
    return `<span class="pill pill-warn"><span class="dot"></span>${c.ras_con_pendientes} resultado(s) con pendientes</span>`;
  }
  if (c.estado === 'en_curso') {
    return `<span class="pill pill-info"><span class="dot"></span>En curso (${c.total_ras - c.ras_sin_evaluar} de ${c.total_ras})</span>`;
  }
  return `<span class="pill pill-ok"><span class="dot"></span>Al día (${c.total_ras} de ${c.total_ras})</span>`;
}

function renderRapSection() {
  const cd = state.consultaData;
  if (!cd || !cd.competencias || cd.competencias.length === 0) return;

  const allComps = cd.competencias.map((c, idx) => ({ ...c, _idx: idx }));
  const nPend = allComps.filter(c => c.estado === 'con_pendientes').length;
  const nSin = allComps.filter(c => c.estado === 'sin_evaluar').length;
  const nOk = allComps.filter(c => c.estado === 'al_dia').length;

  const qFilters = [
    { k: 'todas', l: `Todas (${allComps.length})` },
    { k: 'con_pendientes', l: `Con pendientes (${nPend})` },
    { k: 'sin_evaluar', l: `Sin iniciar (${nSin})` },
    { k: 'al_dia', l: `Al día (${nOk})` }
  ];
  document.getElementById('comp-quick-filter').innerHTML = qFilters.map(f =>
    `<button type="button" class="chip-btn ${state.compFilter === f.k ? 'active' : ''}" onclick="state.compFilter='${f.k}'; renderRapSection()">${esc(f.l)}</button>`
  ).join('');

  const filtered = allComps.filter(c => state.compFilter === 'todas' || c.estado === state.compFilter);
  const currentComp = filtered.find(c => c._idx === state.selectedCompIdx) || filtered[0] || allComps[0];
  state.selectedCompIdx = currentComp._idx;

  // Botón selector de competencia a texto completo
  document.getElementById('comp-picker-selected').innerHTML = `
    <div style="font-weight:700;font-size:0.86rem;line-height:1.35;word-break:break-word;">${esc(currentComp.competencia)}</div>
    <div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-top:6px;">
      ${badgeForComp(currentComp)}
      <span class="muted">Instructor: ${esc(currentComp.instructor)}</span>
    </div>
  `;
  document.getElementById('comp-picker-arrow').innerHTML = state.compDropdownOpen ? SVG.chevUp : SVG.chevDown;

  // Menú desplegable visual de competencias
  const menu = document.getElementById('comp-dropdown-menu');
  menu.classList.toggle('hidden', !state.compDropdownOpen);
  menu.innerHTML = filtered.map(c => {
    const isSel = c._idx === currentComp._idx;
    return `
      <button type="button" class="dd-item ${isSel ? 'selected' : ''}" onclick="selectCompetenciaIdx(${c._idx})">
        <div class="dd-row">
          <strong style="line-height:1.35;word-break:break-word;">${esc(c.competencia)}</strong>
          ${isSel ? `<span class="text-ok" style="display:inline-flex;align-items:center;gap:3px;flex-shrink:0;">${SVG.check} Activa</span>` : ''}
        </div>
        <div class="dd-row" style="margin-top:4px;align-items:center;">
          ${badgeForComp(c)}
          <span class="muted">${c.total_ras} resultado(s)</span>
        </div>
      </button>
    `;
  }).join('');

  // Tarjetas seleccionables de Resultados de Aprendizaje
  const raps = currentComp.ras || [];
  if (state.selectedRapIdx >= raps.length) state.selectedRapIdx = 0;
  const currentRap = raps[state.selectedRapIdx];

  document.getElementById('rap-cards-selector').innerHTML = raps.map((r, i) => {
    const active = i === state.selectedRapIdx;
    const nEval = r.evaluados.length;
    const nSinEval = r.sin_evaluar.length;
    const nAprob = r.evaluados.filter(x => x.juicio === 'APROBADO').length;
    const nTot = nEval + nSinEval;

    let pill = `<span class="pill pill-ok">${nAprob} de ${nTot} aprobados</span>`;
    if (nEval === 0) pill = `<span class="pill pill-err">0 de ${nTot} evaluados</span>`;
    else if (nSinEval > 0) pill = `<span class="pill pill-warn">Faltan ${nSinEval} de ${nTot}</span>`;

    return `
      <button type="button" class="rap-select-card ${active ? 'active' : ''}" onclick="selectRapIdx(${i})">
        <div class="rap-select-head">
          <span style="display:inline-flex;align-items:center;gap:6px;font-weight:600;color:${active ? 'var(--primario)' : 'var(--texto-suave)'};">
            <span class="radio-dot"></span>
            <span>${active ? 'Resultado seleccionado' : 'Seleccionar resultado'}</span>
          </span>
          ${pill}
        </div>
        <p class="rap-select-desc">${esc(r.ra)}</p>
      </button>
    `;
  }).join('');

  // Panel de detalle del resultado seleccionado
  const aprob = currentRap.evaluados.filter(x => x.juicio === 'APROBADO').length;
  const noAprob = currentRap.evaluados.filter(x => x.juicio === 'NO APROBADO').length;
  const sinEval = currentRap.sin_evaluar.length;

  let detailHtml = `
    <div class="rap-kpis">
      <div class="rap-kpi-box">
        <div class="rap-kpi-lbl">Aprobados</div>
        <div class="rap-kpi-val text-ok">${aprob}</div>
      </div>
      <div class="rap-kpi-box">
        <div class="rap-kpi-lbl">No aprobados</div>
        <div class="rap-kpi-val text-err">${noAprob}</div>
      </div>
      <div class="rap-kpi-box">
        <div class="rap-kpi-lbl">Por evaluar</div>
        <div class="rap-kpi-val text-warn">${sinEval}</div>
      </div>
    </div>
  `;

  if (sinEval > 0) {
    detailHtml += `
      <div class="pend-box card-warn">
        <div class="pend-head">
          <span class="text-warn" style="display:inline-flex;align-items:center;gap:6px;">
            ${SVG.warn}<span>Aprendices pendientes por evaluar (${sinEval})</span>
          </span>
          <button type="button" class="btn btn-primary btn-sm" onclick="copySelectedRapPendientes()">
            ${SVG.copy}<span>Copiar pendientes</span>
          </button>
        </div>
        <div class="stack-xs">
          ${currentRap.sin_evaluar.map(p => `
            <div class="pend-item">
              <div>
                <strong>${esc(p.nombre)}</strong>
                <span class="pill pill-muted" style="margin-left:6px;">${esc(estadoLabel(p.estado))}</span>
              </div>
              <span class="ap-doc">Doc. ${esc(p.doc)}</span>
            </div>
          `).join('')}
        </div>
      </div>
    `;
  } else {
    detailHtml += `
      <div class="pend-box card-ok" style="flex-direction:row;align-items:center;gap:8px;color:var(--exito);font-weight:600;font-size:0.82rem;">
        ${SVG.check}<span>Todos los aprendices del grupo consultado tienen juicio registrado en este resultado.</span>
      </div>
    `;
  }

  if (currentRap.evaluados.length > 0) {
    detailHtml += `
      <details style="margin-top:4px;">
        <summary style="cursor:pointer;font-size:0.82rem;font-weight:600;color:var(--primario);padding:4px 0;">
          Ver listado de aprendices evaluados (${currentRap.evaluados.length})
        </summary>
        <div class="stack-xs" style="margin-top:8px;">
          ${currentRap.evaluados.map(ev => `
            <div class="pend-item">
              <div style="min-width:0;">
                <strong>${esc(ev.nombre)}</strong>
                <div class="muted">Instructor: ${esc(ev.instructor)} · ${esc(ev.fecha)}</div>
              </div>
              <span class="pill ${ev.juicio === 'APROBADO' ? 'pill-ok' : 'pill-err'}">${ev.juicio === 'APROBADO' ? 'Aprobado' : 'No aprobado'}</span>
            </div>
          `).join('')}
        </div>
      </details>
    `;
  }

  document.getElementById('rap-detail-panel').innerHTML = detailHtml;
}

function copySelectedRapPendientes() {
  const cd = state.consultaData;
  if (!cd) return;
  const comp = cd.competencias[state.selectedCompIdx];
  const rap = comp?.ras[state.selectedRapIdx];
  if (!rap || !rap.sin_evaluar.length) return;
  const lines = [`Ficha ${state.fichaActiva} — Pendientes por evaluar:`];
  rap.sin_evaluar.forEach(p => {
    lines.push(`- ${p.nombre} | Doc. ${p.doc} | ${rap.ra}`);
  });
  copyText(lines.join('\n'), 'Listado copiado (Nombre + Documento + Resultado)');
}

/* ── Sub-vista 2D: Actividad reciente ──────────────────────────── */
function renderActividad() {
  const lista = state.dbData?.ultimos_funcionarios || [];
  const out = document.getElementById('actividad-list');
  if (lista.length === 0) {
    out.innerHTML = `<div class="card empty-card"><p class="muted">No hay registros de evaluaciones con fecha en este reporte.</p></div>`;
    return;
  }
  out.innerHTML = lista.map(f => `
    <div class="act-card">
      <div class="act-head">
        <div class="act-name">${esc(f.nombre)}</div>
        <span class="pill pill-muted font-mono">${esc(f.fecha)}</span>
      </div>
      <p class="act-ra">${esc(f.ra)}</p>
    </div>
  `).join('');
}

/* ── Modales de detalle (Aprendiz / No aprobados) ──────────────── */
function openModal(eyebrowHtml, title, sub, bodyHtml, footerHtml) {
  document.getElementById('mEyebrow').innerHTML = eyebrowHtml;
  document.getElementById('mTitle').textContent = title;
  document.getElementById('mSub').textContent = sub;
  document.getElementById('mBody').innerHTML = bodyHtml;
  document.getElementById('mFooter').innerHTML = footerHtml;
  document.getElementById('appModal').classList.remove('hidden');
}

function closeModal() {
  document.getElementById('appModal').classList.add('hidden');
}

function openAprendizModal(doc) {
  const a = (state.dbData?.aprendices || []).find(x => x.doc === doc);
  if (!a) return;
  const gr = state.dbData.grupo_resumen || { umbral_pct: 70, linea_base_raps: 0 };
  const pct = Math.round((a.aprobados / Math.max(a.total_ra, 1)) * 100);
  const miss = getMiss(a);
  const ahead = getAhead(a);

  let body = '';

  if ((a.no_aprobados_detalle || []).length > 0) {
    body += `
      <div class="modal-section card-err">
        <div class="modal-section-title text-err">${SVG.alert}<span>Resultados No Aprobados (${a.no_aprobados_detalle.length})</span></div>
        ${a.no_aprobados_detalle.map(r => `
          <div class="modal-item">
            <div class="muted">${esc(r.competencia)}</div>
            <p class="modal-item-desc">${esc(r.ra)}</p>
            <div class="muted">Instructor: <strong style="color:var(--texto)">${esc(r.instructor)}</strong> · ${esc(r.fecha)}</div>
          </div>
        `).join('')}
      </div>
    `;
  }

  if (miss > 0) {
    body += `
      <div class="modal-section card-warn">
        <div class="modal-section-title text-warn">${SVG.warn}<span>Resultados pendientes frente al grupo (${miss})</span></div>
        <div class="muted">Evaluados en al menos el ${gr.umbral_pct} % de sus compañeros activos:</div>
        ${a.faltantes_grupo.map(r => `
          <div class="modal-item">
            <div class="modal-item-top">
              <span class="muted">${esc(r.competencia)}</span>
              <span class="pill pill-warn">${r.evaluados_activos} de ${r.total_activos} activos (${r.porcentaje_grupo} %)</span>
            </div>
            <p class="modal-item-desc">${esc(r.ra)}</p>
            <div class="muted">Evaluó al grupo: <strong style="color:var(--texto)">${esc(r.instructor_grupo)}</strong></div>
          </div>
        `).join('')}
      </div>
    `;
  }

  if (ahead > 0) {
    body += `
      <div class="modal-section card-info">
        <div class="modal-section-title text-info">${SVG.trendUp}<span>Resultados evaluados por encima del grupo (+${ahead})</span></div>
        <div class="muted">Resultados donde menos del ${gr.umbral_pct} % de la ficha activa cuenta con evaluación:</div>
        ${a.adelantados_grupo.map(r => `
          <div class="modal-item">
            <div class="modal-item-top">
              <span class="muted">${esc(r.competencia)}</span>
              <span class="pill pill-info">${esc(r.fecha)}</span>
            </div>
            <p class="modal-item-desc">${esc(r.ra)}</p>
            <div class="muted">${r.evaluados_activos} de ${r.total_activos} activos (${r.porcentaje_grupo} %) · Instructor: <strong style="color:var(--texto)">${esc(r.instructor)}</strong></div>
          </div>
        `).join('')}
      </div>
    `;
  }

  if (ACTIVOS_ESTADOS.includes(a.estado) && miss === 0 && ahead === 0 && a.no_aprobados === 0) {
    body += `
      <div class="modal-section card-ok" style="flex-direction:row;align-items:center;color:var(--exito);font-weight:600;">
        ${SVG.check}<span>Al día con los ${gr.linea_base_raps} resultados de la línea base del grupo.</span>
      </div>
    `;
  } else if (!ACTIVOS_ESTADOS.includes(a.estado) && a.no_aprobados === 0 && miss === 0 && ahead === 0) {
    body += `
      <div class="modal-section card-soft" style="border:1px solid var(--borde);">
        <div>Estado actual en SofiaPlus: <strong>${esc(estadoLabel(a.estado))}</strong> (${a.aprobados} de ${a.total_ra} resultados aprobados).</div>
      </div>
    `;
  }

  let footer = `<button type="button" class="btn btn-primary btn-sm" onclick="generarPdfAprendizDesdeModal('${esc(a.doc)}')">${SVG.download}<span>Generar PDF del aprendiz</span></button>`;
  if (miss > 0 || ahead > 0 || (a.no_aprobados_detalle || []).length > 0) {
    footer += `<button type="button" class="btn btn-outline-primary btn-sm" onclick="copyAprendiz('${esc(a.doc)}')">${SVG.copy}<span>Copiar resultados</span></button>`;
  }
  footer += `<button type="button" class="btn btn-secondary btn-sm" onclick="closeModal()">Cerrar</button>`;

  openModal(
    `<span class="pill pill-muted">${esc(estadoLabel(a.estado))}</span><span class="ap-doc">Doc. ${esc(a.doc)}</span>`,
    a.nombre,
    `Avance: ${a.aprobados} de ${a.total_ra} aprobados (${pct}%) · Base del grupo (${gr.umbral_pct}%): ${gr.linea_base_raps} resultados`,
    body,
    footer
  );
}

function generarPdfAprendizDesdeModal(doc) {
  const a = (state.dbData?.aprendices || []).find(x => x.doc === doc);
  const ficha = state.fichaActiva;
  if (!a || !ficha) return;

  closeModal();

  // Sincronizar Paso 3 con este aprendiz por si desea volver a consultarlo
  const sel = document.getElementById('inf-select-aprendiz');
  if (sel) sel.value = a.doc;
  setInformeAlcance('aprendiz');

  if (!prepararPanelEjecucion(`Generando PDF individual · ${a.nombre}`, 'consultar', ficha)) return;
  iniciarTarea('/api/consultar', {
    numero_ficha: ficha,
    alcance: 'aprendiz',
    doc_aprendiz: a.doc,
    tipo: 'consolidado',
    solo_activos: false
  });
}

function copyAprendiz(doc) {
  const a = (state.dbData?.aprendices || []).find(x => x.doc === doc);
  if (!a) return;
  const lines = [`Ficha ${state.fichaActiva}`];
  (a.no_aprobados_detalle || []).forEach(r => lines.push(`- [No aprobado] ${a.nombre} | Doc. ${a.doc} | ${r.ra}`));
  (a.faltantes_grupo || []).forEach(r => lines.push(`- [Faltante] ${a.nombre} | Doc. ${a.doc} | ${r.ra}`));
  (a.adelantados_grupo || []).forEach(r => lines.push(`- [Adelantado] ${a.nombre} | Doc. ${a.doc} | ${r.ra}`));
  copyText(lines.join('\n'), `Copiado: ${a.nombre} · Doc. ${a.doc}`);
}

function openNoAprobModal() {
  const items = state.dbData?.no_aprobados_global || [];
  let body = '';
  if (items.length === 0) {
    body = `<div class="modal-section card-ok" style="flex-direction:row;align-items:center;color:var(--exito);font-weight:600;">${SVG.check}<span>No hay resultados No Aprobados registrados en esta ficha.</span></div>`;
  } else {
    body = items.map(it => `
      <div class="modal-item" style="background:var(--superficie);">
        <div class="modal-item-top">
          <strong>${esc(it.nombre)}</strong>
          <span class="pill pill-muted">${esc(estadoLabel(it.estado))}</span>
        </div>
        <div class="ap-doc">Doc. ${esc(it.doc)}</div>
        <div class="text-err" style="font-weight:600;">${esc(it.competencia)}</div>
        <p class="modal-item-desc">${esc(it.ra)}</p>
        <div class="muted">Instructor: <strong style="color:var(--texto)">${esc(it.instructor)}</strong> · ${esc(it.fecha)}</div>
      </div>
    `).join('');
  }
  const footer = `
    ${items.length > 0 ? `<button type="button" class="btn btn-primary btn-sm" onclick="copyAllNoAprob()">${SVG.copy}<span>Copiar listado</span></button>` : ''}
    <button type="button" class="btn btn-secondary btn-sm" onclick="closeModal()">Cerrar</button>
  `;
  openModal(`<span class="pill pill-err">Atención prioritaria</span>`, `Resultados No Aprobados (${items.length})`, `Ficha ${state.fichaActiva}`, body, footer);
}

function copyAllNoAprob() {
  const items = state.dbData?.no_aprobados_global || [];
  if (items.length === 0) {
    showToast('No hay resultados No Aprobados para copiar.');
    return;
  }
  const lines = [`Ficha ${state.fichaActiva} — Resultados No Aprobados:`];
  items.forEach(it => lines.push(`- ${it.nombre} | Doc. ${it.doc} | ${it.ra}`));
  copyText(lines.join('\n'), 'Listado de No Aprobados copiado');
}

function copyActaNivelacion() {
  if (!state.dbData) {
    showToast('Carga primero una ficha en el Paso 2 para copiar el listado.');
    return;
  }
  const rezagados = (state.dbData.aprendices || []).filter(a => ACTIVOS_ESTADOS.includes(a.estado) && getMiss(a) > 0);
  if (rezagados.length === 0) {
    showToast('No hay aprendices activos con resultados pendientes frente al grupo.');
    return;
  }
  const lines = [`Ficha ${state.fichaActiva} — Aprendices por nivelar frente al grupo:`];
  rezagados.forEach(a => {
    a.faltantes_grupo.forEach(r => lines.push(`- ${a.nombre} | Doc. ${a.doc} | ${r.ra}`));
  });
  copyText(lines.join('\n'), 'Listado de nivelación copiado');
}

/* ── Tareas SSE (Descargar de SofiaPlus y Generar PDF) ─────────── */
function cerrarPanelEjecucion() {
  document.getElementById('executionPanel').classList.add('hidden');
}

function toggleLogBox() {
  const box = document.getElementById('logBox');
  const lbl = document.getElementById('btnToggleLogLbl');
  const hidden = box.classList.toggle('hidden');
  lbl.textContent = hidden ? 'Ver registro técnico' : 'Ocultar registro técnico';
}

function clearLog() {
  document.getElementById('logBody').innerHTML = '';
}

function addLog(level, msg) {
  const body = document.getElementById('logBody');
  const span = document.createElement('span');
  span.className = `log-line ${level || ''}`;
  span.textContent = msg;
  body.appendChild(span);
  body.appendChild(document.createElement('br'));
  body.scrollTop = body.scrollHeight;
}

function renderTaskSteps(pasos) {
  const list = document.getElementById('stepsList');
  list.innerHTML = pasos.map((label, i) => `
    <div class="step-row pendiente" id="step_${i}">
      <span class="step-icon ic-wrap">${SVG.circle}</span>
      <span>${esc(label)}</span>
    </div>
  `).join('');
}

function updateTaskStep(index, estado) {
  if (index < 0) {
    document.querySelectorAll('.step-row.en-curso').forEach(el => {
      el.className = 'step-row error';
      el.querySelector('.step-icon').innerHTML = SVG.x;
    });
    return;
  }
  const el = document.getElementById(`step_${index}`);
  if (!el) return;
  const cls = estado.replace('_', '-');
  el.className = `step-row ${cls}`;
  const map = { en_curso: SVG.clock, listo: SVG.check, error: SVG.x };
  el.querySelector('.step-icon').innerHTML = map[estado] || SVG.circle;
}

function setTaskStatus(cls, text) {
  const p = document.getElementById('statusPill');
  p.className = `status-pill ${cls}`;
  p.textContent = text;
}

function lockActionButtons(locked) {
  state.ocupado = locked;
  ['btn_descargar', 'btn_consultar'].forEach(id => {
    const b = document.getElementById(id);
    if (b) b.disabled = locked;
  });
}

function prepararPanelEjecucion(titulo, kind, ficha) {
  if (state.ocupado) {
    showToast('Ya hay un proceso en ejecución. Espera a que termine.');
    return false;
  }
  lockActionButtons(true);
  state.activeTaskKind = kind;
  state.activeTaskFicha = ficha;

  const panel = document.getElementById('executionPanel');
  panel.classList.remove('hidden');
  document.getElementById('progressTitle').textContent = titulo;
  document.getElementById('resultBanner').className = 'result-banner hidden';
  document.getElementById('btnDownload').classList.add('hidden');
  document.getElementById('spinner').classList.remove('hidden');
  setTaskStatus('running', 'EJECUTANDO');
  renderTaskSteps([]);
  addLog('titulo', '── ' + titulo);
  panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  return true;
}

async function iniciarTarea(endpoint, payload) {
  try {
    const r = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const d = await r.json();
    if (!r.ok) {
      addLog('err', d.error || 'Error iniciando el proceso');
      lockActionButtons(false);
      document.getElementById('spinner').classList.add('hidden');
      setTaskStatus('error', 'ERROR');
      showToast(d.error || 'Error al iniciar la tarea.');
      return;
    }
    state.currentTaskId = d.task_id;
    renderTaskSteps(d.pasos || []);
    conectarSSE(d.task_id);
  } catch (err) {
    addLog('err', 'Error de red: ' + err.message);
    lockActionButtons(false);
    document.getElementById('spinner').classList.add('hidden');
    setTaskStatus('error', 'ERROR');
  }
}

function conectarSSE(taskId) {
  if (state.currentEventSource) state.currentEventSource.close();
  const es = new EventSource(`/api/stream/${taskId}`);
  state.currentEventSource = es;

  es.onmessage = async (e) => {
    const ev = JSON.parse(e.data);
    if (ev.type === '_eof') {
      es.close();
      lockActionButtons(false);
      document.getElementById('spinner').classList.add('hidden');
      return;
    }
    if (ev.type === 'log') { addLog(ev.level, ev.msg); return; }
    if (ev.type === 'paso') { updateTaskStep(ev.index, ev.estado); return; }

    if (ev.type === 'archivo') {
      const btn = document.getElementById('btnDownload');
      btn.href = `/api/descargar-archivo/${taskId}`;
      btn.download = ev.nombre;
      btn.innerHTML = `${SVG.download}<span>Descargar ${esc(ev.nombre)}</span>`;
      btn.classList.remove('hidden');
      if (state.activeTaskKind === 'consultar') {
        setTimeout(() => btn.click(), 350);
      }
      return;
    }

    if (ev.type === 'fin') {
      const banner = document.getElementById('resultBanner');
      banner.className = `result-banner ${ev.exito ? 'exito' : 'error'}`;
      document.getElementById('resultIcon').innerHTML = ev.exito ? SVG.check : SVG.alert;
      document.getElementById('resultMsg').textContent = ev.msg;
      document.getElementById('progressTitle').textContent = ev.exito ? 'Proceso completado' : 'Proceso detenido';
      setTaskStatus(ev.exito ? 'done' : 'error', ev.exito ? 'LISTO' : 'ERROR');

      // Si era una descarga de SofiaPlus exitosa, actualizar lista y pasar directo al Análisis
      if (ev.exito && state.activeTaskKind === 'descargar' && state.activeTaskFicha) {
        await cargarFichasServidor();
        state.selectedSrvFichaId = state.activeTaskFicha;
        renderStep1Dropdowns();
        await cargarDashboardPorFicha(state.activeTaskFicha);
      }
    }
  };

  es.onerror = () => {
    es.close();
    lockActionButtons(false);
    document.getElementById('spinner').classList.add('hidden');
    setTaskStatus('error', 'ERROR');
    addLog('err', 'Conexión interrumpida con el servidor.');
  };
}

function iniciarDescargar() {
  const usuario = document.getElementById('d_usuario').value.trim();
  const contrasena = document.getElementById('d_contrasena').value.trim();
  const ficha = document.getElementById('d_ficha').value.trim();
  if (!usuario || !contrasena || !ficha) {
    showToast('Complete número de documento, contraseña y número de ficha.');
    return;
  }
  if (!prepararPanelEjecucion('Descargando reporte · Ficha ' + ficha, 'descargar', ficha)) return;
  iniciarTarea('/api/descargar', { usuario, contrasena, numero_ficha: ficha });
}

function iniciarConsultar() {
  const ficha = state.fichaActiva;
  if (!ficha) {
    showToast('Carga primero una ficha en el Paso 1 para generar el informe.');
    return;
  }
  const alcance = state.informeAlcance || 'grupo';
  const docAprendiz = alcance === 'aprendiz'
    ? (document.getElementById('inf-select-aprendiz')?.value || '')
    : '';
  if (alcance === 'aprendiz' && !docAprendiz) {
    showToast('Selecciona un aprendiz de la lista para generar su informe.');
    return;
  }

  const tipo = alcance === 'aprendiz'
    ? 'consolidado'
    : (document.querySelector('input[name="c_tipo"]:checked')?.value || 'consolidado');
  const soloActivos = document.getElementById('c_activos')?.checked ?? true;

  const tituloMap = {
    grupo: 'Generando informe PDF (Grupo completo)',
    aprendiz: 'Generando informe PDF individual',
    rezagados: 'Generando informe PDF (Solo rezagados)',
    adelantados: 'Generando informe PDF (Solo adelantados)',
    no_aprobados: 'Generando informe PDF (Solo No Aprobados)'
  };
  const titulo = `${tituloMap[alcance] || 'Generando informe PDF'} · Ficha ${ficha}`;
  if (!prepararPanelEjecucion(titulo, 'consultar', ficha)) return;

  iniciarTarea('/api/consultar', {
    numero_ficha: ficha,
    alcance,
    doc_aprendiz: docAprendiz,
    tipo,
    solo_activos: soloActivos
  });
}

/* ── Cierre de menús desplegables al hacer clic fuera ──────────── */
document.addEventListener('click', () => {
  let changedStep1 = false;
  if (state.dlFichaOpen) { state.dlFichaOpen = false; changedStep1 = true; }
  if (state.srvFichaOpen) { state.srvFichaOpen = false; changedStep1 = true; }
  if (changedStep1) renderStep1Dropdowns();

  if (state.compDropdownOpen) {
    state.compDropdownOpen = false;
    renderRapSection();
  }
});

/* ── Modo claro / oscuro ───────────────────────────────────────── */
function getInitialTheme() {
  try {
    const saved = localStorage.getItem('sena_juicios_theme');
    if (saved === 'dark' || saved === 'light') return saved;
  } catch { /* ignore */ }
  return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

function applyTheme(theme) {
  const isDark = theme === 'dark';
  document.documentElement.setAttribute('data-theme', isDark ? 'dark' : 'light');
  const iconEl = document.getElementById('themeToggleIcon');
  const lblEl = document.getElementById('themeToggleLbl');
  const btnEl = document.getElementById('btnThemeToggle');
  if (iconEl) iconEl.innerHTML = isDark ? SVG.sun : SVG.moon;
  if (lblEl) lblEl.textContent = isDark ? 'Claro' : 'Oscuro';
  if (btnEl) btnEl.setAttribute('title', isDark ? 'Cambiar a modo claro' : 'Cambiar a modo oscuro');
}

function toggleTheme() {
  const current = document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
  const next = current === 'dark' ? 'light' : 'dark';
  try { localStorage.setItem('sena_juicios_theme', next); } catch { /* ignore */ }
  applyTheme(next);
}

/* ── Inicialización ────────────────────────────────────────────── */
applyTheme(getInitialTheme());
renderStep1Dropdowns();
cargarFichasServidor();
