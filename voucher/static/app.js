'use strict';

const byId = id => document.getElementById(id);
const defaults = {capacity:'20', contrast:'u_minus_r', method:'overall_dr', cost:'0.5'};
const state = {...defaults};
const presets = {
  primary:     {capacity:'20', contrast:'u_minus_r',      method:'overall_dr', cost:'0.5'},
  vs_random:   {capacity:'20', contrast:'u_minus_random', method:'overall_dr', cost:'0.5'},
  cost_stress: {capacity:'20', contrast:'u_minus_r',      method:'overall_dr', cost:'2'},
  expand_40:   {capacity:'40', contrast:'u_minus_r',      method:'overall_dr', cost:'0.5'}
};
const labels = {overall:'Chung', pair:'Cặp f43/44', logit:'Logistic X'};
const policyNames = {U:'U · Mức tăng', R:'R · Phản hồi', random:'Ngẫu nhiên'};
const keys = ['overall_ipw','pair_ipw','logit_ipw','overall_dr','pair_dr','logit_dr'];
const directions = {
  u_minus_r: '← Nghiêng về R   |   0   |   Nghiêng về U →',
  u_minus_random: '← Kém hơn ngẫu nhiên   |   0   |   Tốt hơn ngẫu nhiên →',
  r_minus_random: '← Kém hơn ngẫu nhiên   |   0   |   Tốt hơn ngẫu nhiên →'
};
const integer = n => n.toLocaleString('vi-VN');
const fmt = (n, digits=2) => n.toFixed(digits).replace('.', ',').replace('-', '−');
const sign = (n, digits=2) => (n > 0 ? '+' : '') + fmt(n, digits);
const interval = x => x ? '[' + x.map(v => sign(v)).join(' đến ') + ']' : 'Chưa có khoảng';
const label = key => {
  const [model, estimator] = key.split('_');
  return estimator.toUpperCase() + ' · ' + labels[model];
};
let data;
let pending;
const embedded = byId('cases') ? JSON.parse(byId('cases').textContent) : null;

function activate() {
  for (const group of ['capacity','contrast','cost']) {
    for (const btn of byId(group).querySelectorAll('button')) {
      btn.setAttribute('aria-pressed', String(btn.dataset.value === state[group]));
    }
  }
  byId('method').value = state.method;
  for (const btn of byId('presets').querySelectorAll('button')) {
    const target = presets[btn.dataset.preset];
    const match = Object.keys(target).every(k => target[k] === state[k]);
    btn.setAttribute('aria-pressed', String(match));
  }
}

function smartScale(vals) {
  const rawMin = Math.min(0, ...vals);
  const rawMax = Math.max(0, ...vals);
  const span = Math.max(10, rawMax - rawMin);
  const step = span <= 25 ? 5 : (span <= 55 ? 10 : (span <= 110 ? 20 : 25));
  let lo = Math.floor(rawMin / step) * step;
  let hi = Math.ceil(rawMax / step) * step;
  if (lo === 0) lo = -step;
  if (hi === 0) hi = step;
  const ticks = [];
  for (let v = lo; v <= hi + 1e-9; v += step) ticks.push(Math.round(v * 10) / 10);
  return {lo, hi, ticks};
}

function drawPrimaryViz() {
  const p = data.primary;
  const lo = -10, hi = 20;
  const x = v => (4 + ((v - lo) / (hi - lo)) * 92).toFixed(2) + '%';
  const ticks = [-10, 0, 10, 20];
  const grid = ticks.map(t =>
    '<line x1="' + x(t) + '" x2="' + x(t) + '" y1="10%" y2="55%" stroke="' +
    (t === 0 ? '#475569' : '#e2ddd3') + '" stroke-width="' + (t === 0 ? '1.6' : '1') +
    '" stroke-dasharray="' + (t === 0 ? '3 2.5' : 'none') + '"/>' +
    '<text x="' + x(t) + '" y="94%" text-anchor="middle">' + (t > 0 ? '+' + t : fmt(t, 0)) + '</text>'
  ).join('');
  byId('d20-viz').innerHTML = '<svg>' + grid +
    '<line x1="' + x(p.ci[0]) + '" x2="' + x(p.ci[1]) + '" y1="33%" y2="33%" stroke="#9e6312" stroke-width="2.4" stroke-linecap="round"/>' +
    '<line x1="' + x(p.ci[0]) + '" x2="' + x(p.ci[0]) + '" y1="20%" y2="46%" stroke="#9e6312" stroke-width="2"/>' +
    '<line x1="' + x(p.ci[1]) + '" x2="' + x(p.ci[1]) + '" y1="20%" y2="46%" stroke="#9e6312" stroke-width="2"/>' +
    '<circle cx="' + x(p.point) + '" cy="33%" r="4.8" fill="#ffffff" stroke="#9e6312" stroke-width="2.4"/>' +
    '</svg>';
}

function drawSplitBar() {
  const cur = data.current;
  const swapPct = cur.slots > 0 ? (100 * cur.swaps / cur.slots) : 0;
  const commonPct = Math.max(0, 100 - swapPct);
  byId('swap-share').textContent = '(' + fmt(swapPct, 1) + '%)';
  byId('split-bar').innerHTML = '<svg viewBox="0 0 100 8" preserveAspectRatio="none">' +
    '<rect x="0" y="1" width="' + commonPct.toFixed(2) + '" height="6" rx="1.5" fill="#cbd5e1"/>' +
    '<rect x="' + commonPct.toFixed(2) + '" y="1" width="' + swapPct.toFixed(2) + '" height="6" rx="1.5" fill="#0e6655"/>' +
    '</svg>';
}

function plot() {
  const series = keys.map(k => data.methods[k][state.contrast]);
  const {lo, hi, ticks} = smartScale(series.flatMap(x => [x.point, x.ci[0], x.ci[1]]));
  const x = n => (4 + ((n - lo) / (hi - lo)) * 92).toFixed(2) + '%';
  const stroke = (p, q, y, end, color, w, dash='') =>
    '<line x1="' + x(p) + '" x2="' + x(q) + '" y1="' + y + '%" y2="' + end + '%" stroke="' +
    color + '" stroke-width="' + w + '" stroke-dasharray="' + dash + '"/>';
  const grid = ticks.map(n => stroke(n, n, 0, 100, n ? '#ebe6dd' : '#475569', n ? 1 : 1.6,
    n ? 'none' : '3.5 3')).join('');
  byId('direction-cue').textContent = directions[state.contrast];

  const renderRow = (i) => {
    const key = keys[i];
    const {point, ci: [a, b]} = series[i];
    const crosses = a <= 0 && b >= 0;
    const isDr = i >= 3;
    const isSel = key === state.method;
    const cls = 'estimate ' + (isDr ? 'dr' : 'ipw') + (isSel ? ' selected' : '');
    const dot = crosses
      ? '<circle cx="' + x(point) + '" cy="50%" r="4.6" fill="#ffffff" stroke="currentColor" stroke-width="2.4"/>'
      : '<circle cx="' + x(point) + '" cy="50%" r="5" fill="currentColor" stroke="#ffffff" stroke-width="1.3"/>';
    return '<div class="' + cls + '" data-method="' + key + '" role="button" tabindex="0" aria-pressed="' +
      String(isSel) + '"><b>' + label(key) + '</b>' +
      '<svg aria-hidden="true">' + grid + stroke(a, b, 50, 50, 'currentColor', 2.2) +
      stroke(a, a, 35, 65, 'currentColor', 1.8) + stroke(b, b, 35, 65, 'currentColor', 1.8) +
      dot + '</svg><span class="num"><b>' + sign(point) + '</b><small>' +
      interval([a, b]) + '</small></span></div>';
  };

  const ipwRows = [0, 1, 2].map(renderRow).join('');
  const drRows = [3, 4, 5].map(renderRow).join('');
  const axis = ticks.map(n => '<text x="' + x(n) + '" y="68%" text-anchor="middle">' +
    (n > 0 ? '+' + fmt(n, 0) : fmt(n, 0)) + '</text>').join('');

  byId('forest').innerHTML =
    '<div class="group-label ipw-group">IPW · Tái trọng số xác suất phân nhóm</div>' + ipwRows +
    '<div class="group-label dr-group">DR (AIPW) · Kết hợp hồi quy phản hồi</div>' + drRows +
    '<div class="axis"><span>Phương pháp</span><svg aria-hidden="true">' + axis + '</svg><span>Điểm &amp; khoảng 95%</span></div>';

  const positive = series.filter(s => s.ci[0] > 0).length;
  const negative = series.filter(s => s.ci[1] < 0).length;
  const crosses = 6 - positive - negative;
  const readingEl = byId('reading');
  readingEl.textContent = [
    positive && (positive + '/6 khoảng nằm hoàn toàn trên 0'),
    negative && (negative + '/6 khoảng nằm hoàn toàn dưới 0'),
    crosses && (crosses + '/6 khoảng chứa 0')
  ].filter(Boolean).join(' · ') + '. Các cách tính cùng dùng một mẫu đánh giá.';
  readingEl.className = 'explain ' + (positive === 6 ? 'is-positive' : (negative === 6 ? 'is-negative' : 'is-uncertain'));

  const raw = data.current;
  byId('observed').textContent = 'Đối chiếu thô U − R ở ' + state.capacity + '% là ' +
    sign(raw.observed.point) + ' trên 10.000 dòng, tương ứng ' +
    sign(raw.per_swap.point) + ' trên 10.000 suất đổi.';
}

function classifyNet(row) {
  if (row.interval) {
    if (row.interval[0] > 0) return {valClass:'plus-clear', pillClass:'pos', pillText:'CI > 0', stroke:'#0e6655', hollow:false};
    if (row.interval[1] < 0) return {valClass:'minus-clear', pillClass:'neg', pillText:'CI < 0', stroke:'#b44b2a', hollow:false};
    return {valClass: row.net >= 0 ? 'plus-uncertain' : 'minus-uncertain', pillClass:'mid', pillText:'cắt 0', stroke:'#9e6312', hollow:true};
  }
  return {valClass: row.net > 0 ? 'plus-clear' : 'minus-clear', pillClass: row.net > 0 ? 'pos' : 'neg', pillText:'',
    stroke: row.net > 0 ? '#0e6655' : '#b44b2a', hollow:false};
}

function drawBreakEven(u) {
  const costPct = Number(state.cost);
  const maxAxis = 2.0;
  const px = v => (4 + (Math.min(maxAxis, Math.max(0, v)) / maxAxis) * 92).toFixed(2) + '%';
  const bePct = u.break_even_ratio === null ? null : 100 * u.break_even_ratio;
  const beClamped = bePct === null ? 0 : Math.min(maxAxis, bePct);
  const ticks = [0, 0.5, 1, 1.5, 2];
  const tickMarks = ticks.map(t =>
    '<line x1="' + px(t) + '" x2="' + px(t) + '" y1="42%" y2="58%" stroke="#b8b0a3" stroke-width="1"/>' +
    '<text x="' + px(t) + '" y="90%" text-anchor="middle">' + fmt(t, t % 1 === 0 ? 0 : 1) + '%</text>'
  ).join('');
  const safeZone = bePct !== null
    ? '<rect x="' + px(0) + '" y="36%" width="' + ((beClamped / maxAxis) * 92).toFixed(2) +
      '%" height="14%" rx="2" fill="#d5ebe5"/>'
    : '';
  const beAnchor = beClamped > 1.45 ? 'end' : (beClamped < 0.45 ? 'start' : 'middle');
  const beLine = bePct !== null
    ? '<line x1="' + px(beClamped) + '" x2="' + px(beClamped) + '" y1="22%" y2="62%" stroke="#0e6655" stroke-width="2" stroke-dasharray="2.5 2"/>' +
      '<text x="' + px(beClamped) + '" y="16%" text-anchor="' + beAnchor + '" fill="#0e6655">Hòa vốn ' + fmt(bePct, 2) + '%</text>'
    : '<text x="50%" y="18%" text-anchor="middle">Chưa có mức hòa vốn dương</text>';
  const curColor = (bePct !== null && costPct < bePct) ? '#0e6655' : '#b44b2a';
  const curDot = '<circle cx="' + px(costPct) + '" cy="43%" r="4.8" fill="' + curColor + '" stroke="#ffffff" stroke-width="1.5"/>';
  byId('breakeven-viz').innerHTML = '<svg>' +
    '<rect x="4%" y="36%" width="92%" height="14%" rx="2" fill="#ebe6dd"/>' +
    safeZone + tickMarks + beLine + curDot + '</svg>';
}

function price() {
  const methods = data.methods[state.method].policies;
  const u = methods.U;
  const entries = Object.entries(policyNames);
  const scaleVals = entries.flatMap(([k]) => {
    const r = methods[k];
    return r.interval ? [r.net, r.interval[0], r.interval[1]] : [r.net];
  });
  const {lo, hi, ticks} = smartScale(scaleVals);
  const nx = v => (4 + ((v - lo) / (hi - lo)) * 92).toFixed(2) + '%';
  const zeroX = nx(0);

  const rowsHtml = entries.map(([key, name]) => {
    const row = methods[key];
    const tone = classifyNet(row);
    const pill = tone.pillText ? '<span class="ci-pill ' + tone.pillClass + '">' + tone.pillText + '</span>' : '';
    const ciLine = row.interval
      ? '<line x1="' + nx(row.interval[0]) + '" x2="' + nx(row.interval[1]) + '" y1="50%" y2="50%" stroke="' + tone.stroke + '" stroke-width="2"/>' +
        '<line x1="' + nx(row.interval[0]) + '" x2="' + nx(row.interval[0]) + '" y1="24%" y2="76%" stroke="' + tone.stroke + '" stroke-width="1.6"/>' +
        '<line x1="' + nx(row.interval[1]) + '" x2="' + nx(row.interval[1]) + '" y1="24%" y2="76%" stroke="' + tone.stroke + '" stroke-width="1.6"/>'
      : '';
    const ptDot = tone.hollow
      ? '<circle cx="' + nx(row.net) + '" cy="50%" r="3.8" fill="#ffffff" stroke="' + tone.stroke + '" stroke-width="2.1"/>'
      : '<circle cx="' + nx(row.net) + '" cy="50%" r="4.1" fill="' + tone.stroke + '" stroke="#ffffff" stroke-width="1.1"/>';
    const barSvg = '<div class="price-bar" aria-hidden="true"><svg>' +
      '<line x1="4%" x2="96%" y1="50%" y2="50%" stroke="#e5e0d6" stroke-width="1"/>' +
      '<line x1="' + zeroX + '" x2="' + zeroX + '" y1="8%" y2="92%" stroke="#475569" stroke-width="1.3" stroke-dasharray="2.5 2"/>' +
      ciLine + ptDot + '</svg></div>';
    return '<div class="price' + (key === 'U' ? ' is-focus' : '') + '">' +
      '<span class="price-name">' + name + pill + '</span>' +
      '<span class="price-val"><b class="' + tone.valClass + '">' + sign(row.net) + '</b>' +
      '<small>' + interval(row.interval) + '</small></span>' + barSvg + '</div>';
  }).join('');

  const netTicks = ticks.filter((_, idx) => ticks.length <= 6 || idx % 2 === 0 || _ === 0);
  const netAxis = '<div class="net-axis" aria-hidden="true"><svg>' +
    netTicks.map(t => '<text x="' + nx(t) + '" y="76%" text-anchor="middle">' +
      (t > 0 ? '+' + fmt(t, 0) : fmt(t, 0)) + '</text>').join('') + '</svg></div>';

  byId('net').innerHTML = rowsHtml + netAxis;

  drawBreakEven(u);

  const cpiText = u.cost_per_incremental === null ? 'Không xác định' : fmt(u.cost_per_incremental, 3);
  byId('metrics-strip').innerHTML =
    '<div class="metric-cell"><span>U vs Không phân</span><strong>' + sign(u.gain) + '</strong></div>' +
    '<div class="metric-cell"><span>Chi phí giả định</span><strong>' + fmt(u.spend) + '</strong></div>' +
    '<div class="metric-cell"><span>Phí / phản hồi tăng thêm</span><strong>' + cpiText + '</strong></div>';

  byId('calculation').textContent = 'Trên 10.000 dòng, U có ' +
    sign(u.gain) + ' phản hồi so với không phân và chi phí giả định ' + fmt(u.spend) +
    ' đơn vị. Số trong ngoặc là khoảng mô tả 95%.';

  const econEl = byId('economy-note');
  if (u.break_even_ratio === null) {
    econEl.textContent = 'U chưa có điểm hòa vốn dương trong kịch bản này.';
    econEl.className = 'explain is-negative';
  } else {
    const tone = classifyNet(u);
    econEl.textContent = 'U hòa vốn theo ước lượng điểm ở mức ' + fmt(100 * u.break_even_ratio, 3) +
      '%. Đây là giả định tính theo suất phân. Chưa có chi phí thực.';
    econEl.className = 'explain ' + (tone.pillClass === 'pos' ? 'is-positive' : (tone.pillClass === 'neg' ? 'is-negative' : 'is-uncertain'));
  }
}

function draw() {
  activate();
  byId('d20').textContent = sign(data.primary.point);
  byId('d20-ci').textContent = interval(data.primary.ci);
  drawPrimaryViz();
  for (const key of ['slots','common','swaps']) byId(key).textContent = integer(data.current[key]);
  drawSplitBar();
  plot();
  price();
  byId('source').textContent = 'Lazada · F · ' + integer(data.n) + ' dòng';
  byId('runtime-mode').textContent = embedded ? 'Chế độ ngoại tuyến (20 kịch bản)' : 'API cục bộ (chỉ đọc)';
  byId('announce').textContent = 'Hạn mức ' + state.capacity + '%. ' +
    byId('reading').textContent + ' Giá trị ròng của U ' + sign(data.methods[state.method].policies.U.net);
}

async function refresh() {
  pending?.abort();
  const controller = new AbortController();
  pending = controller;
  const timeout = setTimeout(() => controller.abort(), 10000);
  byId('loading').hidden = !!data;
  byId('failure').hidden = true;
  byId('analysis').setAttribute('aria-busy', 'true');
  byId('method').disabled = true;
  try {
    let result;
    if (embedded) {
      result = embedded[state.capacity + '/' + state.cost];
    } else {
      const params = new URLSearchParams({capacity:state.capacity, value:'1', cost:String(Number(state.cost)/100)});
      const res = await fetch('/api/v1/scenario?' + params, {signal:controller.signal});
      if (!res.ok) throw new Error();
      result = await res.json();
    }
    if (pending !== controller) return;
    data = result;
    draw();
    byId('analysis').hidden = false;
  } catch {
    if (pending !== controller) return;
    data = null;
    byId('analysis').hidden = true;
    byId('failure').hidden = false;
  } finally {
    clearTimeout(timeout);
    if (pending === controller) {
      pending = null;
      byId('method').disabled = false;
      byId('loading').hidden = true;
      byId('analysis').setAttribute('aria-busy', 'false');
    }
  }
}

keys.forEach(k => byId('method').add(new Option(label(k), k)));
for (const group of ['capacity','contrast','cost']) {
  byId(group).addEventListener('click', event => {
    const choice = event.target.closest('button');
    if (!choice) return;
    state[group] = choice.dataset.value;
    if (group === 'contrast' && !pending) draw();
    else refresh();
  });
}
byId('presets').addEventListener('click', event => {
  const choice = event.target.closest('button');
  if (!choice) return;
  const target = presets[choice.dataset.preset];
  if (!target) return;
  const needFetch = target.capacity !== state.capacity || target.cost !== state.cost;
  Object.assign(state, target);
  if (needFetch || !data) refresh();
  // While loading, data still belongs to the last completed request.
  else if (!pending) draw();
});
byId('method').addEventListener('change', event => {
  state.method = event.target.value;
  if (!pending) draw();
});
const selectRow = el => {
  if (!el || pending) return;
  const m = el.dataset.method;
  if (!m) return;
  if (m !== state.method) {
    state.method = m;
    draw();
  }
  // draw() replaces the selected row, including the element that had focus.
  byId('forest').querySelector('.estimate[aria-pressed="true"]').focus();
};
byId('forest').addEventListener('click', event => selectRow(event.target.closest('.estimate')));
byId('forest').addEventListener('keydown', event => {
  const row = event.target.closest('.estimate');
  if (!row) return;
  if (event.key === 'Enter' || event.key === ' ') {
    event.preventDefault();
    selectRow(row);
  } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    event.preventDefault();
    const idx = keys.indexOf(row.dataset.method);
    const nextIdx = (idx + (event.key === 'ArrowDown' ? 1 : -1) + keys.length) % keys.length;
    const nextEl = byId('forest').querySelector('.estimate[data-method="' + keys[nextIdx] + '"]');
    selectRow(nextEl);
  }
});
byId('guide').addEventListener('click', () => { byId('methods').open = true; });
byId('reset').addEventListener('click', () => { Object.assign(state, defaults); refresh(); });
byId('retry').addEventListener('click', refresh);
refresh();
