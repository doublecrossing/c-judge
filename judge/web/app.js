/* ============ C 语言在线评测 · 前端逻辑 ============ */
const $ = (s) => document.querySelector(s);
const $$ = (s) => Array.from(document.querySelectorAll(s));
const state = {
  problems: [],
  pid: null,
  running: false,
  result: null,
  ready: false,
};

const TEMPLATE = `#include <stdio.h>

int main(void)
{
    /* 在这里写你的代码 */

    return 0;
}
`;

/* ---------------- 语法着色 ---------------- */
const KEYWORDS = ['int', 'char', 'void', 'float', 'double', 'long', 'short', 'unsigned',
  'signed', 'const', 'static', 'struct', 'typedef', 'union', 'enum', 'if', 'else', 'for',
  'while', 'do', 'switch', 'case', 'default', 'break', 'continue', 'return', 'sizeof', 'extern', 'auto'];
const LIBFUNCS = ['printf', 'scanf', 'fgets', 'fputs', 'puts', 'gets', 'getchar', 'putchar',
  'strlen', 'strcmp', 'strcpy', 'strcat', 'strcspn', 'sprintf', 'sscanf', 'fopen', 'fclose',
  'fread', 'fwrite', 'malloc', 'calloc', 'free', 'qsort', 'strstr', 'strchr', 'memset',
  'sqrt', 'pow', 'fabs', 'tolower', 'toupper'];
const kwRe = '(?:' + KEYWORDS.join('|') + ')';
const fnRe = '(?:' + LIBFUNCS.join('|') + ')';

const TOKEN = new RegExp(
  '(/\\*[\\s\\S]*?\\*/|//[^\\n]*)' +          // 1 注释
  '|("(?:\\\\.|[^"\\\\])*"|\'(?:\\\\.|[^\'\\\\])*\')' + // 2 字符串/字符
  '|(^[ \\t]*#[^\\n]*)' +                     // 3 预处理
  '|(\\b' + fnRe + '\\b(?=\\s*\\())' +        // 4 库函数
  '|(\\b' + kwRe + '\\b)' +                   // 5 关键字
  '|(\\b\\d+(?:\\.\\d+)?\\b)',                // 6 数字
  'gm');

const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

function highlight(src) {
  let out = '', last = 0, m;
  TOKEN.lastIndex = 0;
  while ((m = TOKEN.exec(src)) !== null) {
    out += esc(src.slice(last, m.index));
    if (m[1]) out += `<span class="tok-com">${esc(m[1])}</span>`;
    else if (m[2]) out += `<span class="tok-str">${esc(m[2])}</span>`;
    else if (m[3]) out += `<span class="tok-pre">${esc(m[3])}</span>`;
    else if (m[4]) out += `<span class="tok-fn">${esc(m[4])}</span>`;
    else if (m[5]) out += `<span class="tok-key">${esc(m[5])}</span>`;
    else if (m[6]) out += `<span class="tok-num">${esc(m[6])}</span>`;
    last = m.index + m[0].length;
  }
  out += esc(src.slice(last));
  return out + '\n';
}

/* ---------------- 编辑器 ---------------- */
const editor = $('#editor');
const highlightEl = $('#highlight').firstElementChild;
const gutter = $('#gutter');

function refreshEditor() {
  const src = editor.value;
  highlightEl.innerHTML = highlight(src);
  const lines = src.split('\n').length;
  let g = '';
  for (let i = 1; i <= lines; i++) g += i + '\n';
  gutter.textContent = g;
  syncScroll();
  saveDraft();
}

function syncScroll() {
  $('#highlight').scrollTop = editor.scrollTop;
  $('#highlight').scrollLeft = editor.scrollLeft;
  gutter.scrollTop = editor.scrollTop;
}

editor.addEventListener('input', refreshEditor);
editor.addEventListener('scroll', syncScroll);
editor.addEventListener('keydown', (e) => {
  if (e.key === 'Tab') {
    e.preventDefault();
    const { selectionStart: s, selectionEnd: en, value } = editor;
    editor.value = value.slice(0, s) + '    ' + value.slice(en);
    editor.selectionStart = editor.selectionEnd = s + 4;
    refreshEditor();
  }
  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
    e.preventDefault();
    submit();
  }
});

function saveDraft() {
  if (!state.pid) return;
  try { localStorage.setItem('cjudge:code:' + state.pid, editor.value); } catch (_) { /* 忽略 */ }
}

function loadDraft(pid) {
  let code = null;
  try { code = localStorage.getItem('cjudge:code:' + pid); } catch (_) { /* 忽略 */ }
  editor.value = code || TEMPLATE;
  refreshEditor();
}

function gotoLine(line) {
  const lines = editor.value.split('\n');
  let pos = 0;
  for (let i = 0; i < Math.min(line - 1, lines.length); i++) pos += lines[i].length + 1;
  editor.focus();
  editor.setSelectionRange(pos, pos + (lines[line - 1] || '').length);
  const lineHeight = 20;
  editor.scrollTop = Math.max(0, (line - 4) * lineHeight);
  syncScroll();
}

/* ---------------- 移动端视图切换 ---------------- */
const MOBILE = window.matchMedia('(max-width: 860px)');
function setView(v) {
  const layout = $('#layout');
  if (!layout) return;
  layout.dataset.view = v;
  document.querySelectorAll('.mtab').forEach((b) => {
    b.classList.toggle('active', b.dataset.view === v);
  });
}

/* ---------------- 数据加载 ---------------- */
async function loadProblems() {
  const res = await fetch('/api/problems');
  const data = await res.json();
  state.problems = data.problems;
  const list = $('#problemList');
  list.innerHTML = '';
  state.problems.forEach((p, i) => {
    const el = document.createElement('div');
    el.className = 'problem-item' + (i === 0 ? ' active' : '');
    el.dataset.pid = p.id;
    el.innerHTML = `<div class="p-title">${p.title}</div>
      <div class="p-meta"><span class="p-score">${p.score} 分</span><span>${p.testCount} 个测试点</span></div>`;
    el.onclick = () => selectProblem(p.id);
    list.appendChild(el);
  });
  selectProblem(state.problems[0].id);
}

function selectProblem(pid) {
  state.pid = pid;
  const p = state.problems.find((x) => x.id === pid);
  if (!p) return;
  document.querySelectorAll('.problem-item').forEach((el) => {
    el.classList.toggle('active', el.dataset.pid === pid);
  });
  $('#problemTitle').textContent = `${p.title}`;
  $('#problemMeta').innerHTML =
    `<span class="tag">${p.score} 分</span>` + p.tags.map((t) => `<span class="tag">${t}</span>`).join('');
  $('#fileChip').textContent = p.filename;
  $('#statement').innerHTML = p.statement;
  $('#statement').scrollTop = 0;
  loadDraft(pid);
  clearResults();
  if (MOBILE.matches) setView('statement');
}

async function pollStatus() {
  const chip = $('#envChip');
  try {
    const r = await fetch('/api/status');
    const s = await r.json();
    state.ready = s.ready;
    if (s.ready) {
      chip.className = 'chip chip-ok';
      chip.textContent = '评测服务就绪';
      return true;
    }
    if (s.error) {
      chip.className = 'chip chip-bad';
      chip.textContent = '服务离线';
      chip.title = s.error;
      return true;
    }
    chip.textContent = '正在准备编译器…';
  } catch (_) {
    chip.className = 'chip chip-bad';
    chip.textContent = '服务未连接';
  }
  return false;
}

/* ---------------- 评测 ---------------- */
function clearResults() {
  $('#cases').innerHTML = '';
  $('#diagnoses').innerHTML = '';
  $('#verdictBar').classList.add('hidden');
  $('#resultEmpty').classList.remove('hidden');
  state.result = null;
}

function setRunning(on, text) {
  state.running = on;
  $('#btnSubmit').disabled = on;
  $('#btnSamples').disabled = on;
  $('#btnSubmit').textContent = on ? (text || '评测中…') : '提交评测';
}

async function run(mode) {
  if (state.running) return;
  const code = editor.value;
  if (!code.trim()) { alert('请先写一点代码再提交'); return; }
  setRunning(true, mode === 'samples' ? '运行中…' : '评测中…');
  $('#resultEmpty').classList.add('hidden');
  $('#verdictBar').classList.remove('hidden');
  $('#verdictBar').className = 'verdict-bar';
  $('#verdictBar').innerHTML = '<span class="small">正在编译并运行，请稍候…</span>';
  $('#cases').innerHTML = '';
  $('#diagnoses').innerHTML = '';

  const t0 = Date.now();
  const timer = setInterval(() => {
    const sec = Math.round((Date.now() - t0) / 1000);
    const el = $('#verdictBar').querySelector('.small');
    if (el) el.textContent = `正在编译并运行… ${sec}s（公共执行服务偶尔排队，请稍候）`;
  }, 1000);
  const ctrl = new AbortController();
  const guard = setTimeout(() => ctrl.abort(), 150000);

  try {
    const res = await fetch('/api/judge', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pid: state.pid, code, mode }),
      signal: ctrl.signal,
    });
    const data = await res.json();
    if (data.error) throw new Error(data.error);
    state.result = data;
    renderResult(data);
    if (MOBILE.matches) setView('result');
  } catch (err) {
    const aborted = err && err.name === 'AbortError';
    $('#verdictBar').className = 'verdict-bar verdict-RE';
    $('#verdictBar').innerHTML = `<span>${aborted ? '评测超时' : '评测失败'}</span>
      <span class="small">${aborted ? '公共执行服务排队太久，请稍后重试；网络正常时通常 3~5 秒' : esc(String(err.message || err))}</span>`;
  } finally {
    clearInterval(timer);
    clearTimeout(guard);
    setRunning(false);
  }
}

const submit = () => run('all');
const runSamples = () => run('samples');

/* ---------------- 结果渲染 ---------------- */
const VERDICT_TEXT = {
  AC: '全部通过', WA: '答案错误', PE: '格式错误', TLE: '运行超时',
  RE: '运行时错误', CE: '编译错误', OFFLINE: '无法连接评测服务',
  ENV: '执行服务暂时不可用',
};

function renderResult(data) {
  const bar = $('#verdictBar');
  const s = data.summary || {};
  if (data.compile && data.compile.ok === false) {
    bar.className = 'verdict-bar verdict-CE';
    bar.innerHTML = '<span>编译错误</span><span class="small">先按下面的提示修掉红色报错，再提交</span>';
  } else {
    const v = s.verdict || 'WA';
    bar.className = 'verdict-bar verdict-' + v;
    const score = s.max_score ? `得分 ${s.score} / ${s.max_score}` : '';
    const backend = s.backend ? ` · ${s.backend}` : '';
    bar.innerHTML = `<span>${VERDICT_TEXT[v] || v}</span>
      <span class="small">通过 ${s.passed} / ${s.total} 个测试点${backend}</span>
      <span class="score">${score}</span>`;
  }

  const cases = $('#cases');
  cases.innerHTML = '';
  (data.cases || []).forEach((c, idx) => {
    const card = document.createElement('div');
    card.className = 'case-card';
    card.innerHTML = `
      <div class="case-top">
        <span class="badge badge-${c.status}">${c.status}</span>
        <span class="case-name">${c.hidden ? '隐藏测试点 ' + (idx + 1) : esc(c.name)}</span>
        <span class="case-ms">${c.ms != null ? c.ms.toFixed(0) + ' ms' : ''}</span>
      </div>
      ${c.reason ? `<div class="case-reason">${esc(c.reason)}</div>` : ''}`;
    if (!c.hidden) {
      const body = document.createElement('div');
      body.className = 'case-body hidden';
      const errBlock = (c.detail && c.detail.stderr)
        ? `<div class="kv"><div class="k">程序错误输出</div><pre>${esc(c.detail.stderr)}</pre></div>` : '';
      body.innerHTML = `
        <div class="kv"><div class="k">输入</div><pre>${esc(c.input || '')}</pre></div>
        <div class="kv"><div class="k">期望输出</div><pre>${diffBlock(c.expected || '', c.detail && c.detail.line)}</pre></div>
        <div class="kv"><div class="k">实际输出</div><pre>${diffBlock(c.output || '', c.detail && c.detail.line)}</pre></div>
        ${errBlock}`;
      card.appendChild(body);
      card.onclick = () => {
        body.classList.toggle('hidden');
        card.classList.toggle('expanded', !body.classList.contains('hidden'));
      };
    }
    cases.appendChild(card);
  });

  renderDiagnoses(data.diagnoses || []);
  renderCoach(data);
  const coach = $('#coach');
  if (!coach.classList.contains('hidden')) {
    setTimeout(() => coach.scrollIntoView({ behavior: 'smooth', block: 'start' }), 120);
  }
}

function diffBlock(text, line) {
  const lines = (text || '').split('\n');
  return lines.map((ln, i) => {
    const cls = (line && i + 1 === line) ? 'diff-line' : 'ok-line';
    return `<span class="${cls}">${esc(ln) || ' '}</span>`;
  }).join('');
}

function renderDiagnoses(list) {
  const box = $('#diagnoses');
  box.innerHTML = '';
  if (!list.length) return;
  const head = document.createElement('div');
  head.className = 'side-title';
  head.style.marginTop = '4px';
  head.textContent = '诊断与建议';
  box.appendChild(head);
  list.forEach((d) => {
    const el = document.createElement('div');
    el.className = 'diag diag-' + d.severity;
    const lineBtn = d.line
      ? `<button class="diag-line" data-line="${d.line}">第 ${d.line} 行</button>` : '';
    el.innerHTML = `<div class="diag-head">
        <span class="diag-title">${esc(d.title)}</span>${lineBtn}
      </div>
      ${d.detail ? `<div class="diag-detail">${esc(d.detail)}</div>` : ''}
      ${d.fix ? `<div class="diag-fix">${esc(d.fix)}</div>` : ''}`;
    const btn = el.querySelector('.diag-line');
    if (btn) btn.onclick = () => gotoLine(Number(btn.dataset.line));
    box.appendChild(el);
  });
}


/* ---------------- 改进助手 ---------------- */
function renderCoach(data) {
  const coach = $('#coach');
  const s = data.summary || {};
  if (s.verdict === 'AC' || s.verdict === 'ENV') {
    coach.classList.add('hidden');
    return;
  }
  coach.classList.remove('hidden');
  state.improve = null;
  $('#patchResult').innerHTML = '';
  $('#patchPanel').classList.add('hidden');
  $('#guidePanel').classList.remove('hidden');
  $$('.coach-tabs .tab').forEach((b) => b.classList.toggle('active', b.dataset.tab === 'guide'));

  const steps = data.guidance || [];
  const guide = $('#guidePanel');
  guide.innerHTML = '';
  if (!steps.length) {
    guide.innerHTML = '<p class="muted">没有能自动定位的问题。建议：先用「运行样例」跑通，再对照题面的输出格式逐条手工核对。</p>';
    return;
  }
  steps.forEach((st, i) => {
    const el = document.createElement('div');
    el.className = 'gstep';
    const hints = (st.hints || []).filter(Boolean);
    el.innerHTML = `
      <div class="gstep-head">
        <span class="gstep-no">${i + 1}</span>
        <span class="gstep-title">${esc(st.title)}</span>
        ${st.line ? `<button class="diag-line" data-line="${st.line}">第 ${st.line} 行</button>` : ''}
      </div>
      ${st.why ? `<div class="gstep-why">${esc(st.why)}</div>` : ''}
      ${st.ask ? `<div class="gstep-ask">想一想：${esc(st.ask)}</div>` : ''}
      ${hints.length ? `<details class="gstep-hints"><summary>看提示（${hints.length}）</summary>${hints.map((h) => `<p>${esc(h)}</p>`).join('')}</details>` : ''}`;
    const btn = el.querySelector('.diag-line');
    if (btn) btn.onclick = () => gotoLine(Number(btn.dataset.line));
    guide.appendChild(el);
  });
}

async function generateImprove() {
  const btn = $('#btnImprove');
  const box = $('#patchResult');
  btn.disabled = true;
  btn.textContent = '生成中…（要重新判题，约 3~5 秒）';
  box.innerHTML = '<p class="muted">正在改写并重新判题验证…</p>';
  try {
    const res = await fetch('/api/improve', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pid: state.pid, code: editor.value }),
    });
    const data = await res.json();
    if (data.error) throw new Error(data.error);
    state.improve = data;
    renderImprove(data);
  } catch (err) {
    box.innerHTML = `<p class="warn-text">生成失败：${esc(String(err.message || err))}</p>`;
  } finally {
    btn.disabled = false;
    btn.textContent = '生成改进版代码';
  }
}

function renderImprove(data) {
  const box = $('#patchResult');
  if (!data.changed) {
    box.innerHTML = `<div class="patch-note">这段代码没有"能安全自动改写"的问题（比如算法思路不对），
      自动改写帮不上忙。请看「引导我改」里的步骤，或对照题面检查边界与输出格式。</div>`;
    return;
  }
  const base = data.base || {};
  const after = data.after || null;
  let verify = '';
  if (after) {
    if (data.after_mode === 'samples') {
      const passAll = (after.passed || 0) === (after.total || 0);
      verify = `<span class="verify ${passAll ? 'verify-up' : 'verify-same'}">
        改写后样例通过 ${after.passed}/${after.total}${passAll ? '（已经能跑通，可以提交测全部）' : '（还没完全跑通，继续看引导）'}</span>`;
    } else {
      const better = (after.passed || 0) > (base.passed || 0);
      const same = (after.passed || 0) === (base.passed || 0);
      verify = `<span class="verify ${better ? 'verify-up' : (same ? 'verify-same' : 'verify-down')}">
        重新判题：${base.passed}/${base.total} → ${after.passed}/${after.total}
        ${better ? '（有进步）' : same ? '（分数没变，说明还差逻辑）' : '（变差了，建议只手动采纳部分）'}</span>`;
    }
  } else if (data.after_compile_ok === false) {
    verify = '<span class="verify verify-down">改写后编译没通过，建议按逐条说明手动改</span>';
  }

  const items = (data.applied || []).map((a) =>
    `<li><b>第 ${a.line} 行</b>：${esc(a.title)}<div class="applied-why">${esc(a.why)}</div></li>`).join('');

  const diff = (data.diff || []).map((d) => {
    const t = d.t === '+' ? 'add' : (d.t === '-' ? 'del' : 'eq');
    const no = d.t === '+' ? '' : (d.old || '');
    const no2 = d.t === '-' ? '' : (d.new || '');
    return `<div class="dline d-${t}"><span class="dlno">${no}</span><span class="dlno">${no2}</span><span class="dtext">${esc(d.text) || ' '}</span></div>`;
  }).join('');

  box.innerHTML = `
    <div class="patch-summary">
      <span class="patch-badge">已改写 ${(data.applied || []).length} 处</span>
      ${verify}
    </div>
    <ul class="applied-list">${items}</ul>
    <details class="diff-wrap" open>
      <summary>改动对比（- 原来 / + 改后）</summary>
      <div class="diff">${diff}</div>
    </details>
    <div class="patch-actions">
      <button id="btnApplyImproved" class="btn btn-primary">应用到编辑器</button>
      <button id="btnCopyImproved" class="btn btn-ghost">复制代码</button>
      <span id="applyHint" class="muted"></span>
    </div>`;

  $('#btnApplyImproved').onclick = () => {
    editor.value = data.patched_code;
    refreshEditor();
    $('#applyHint').textContent = '已应用到编辑器，正在重新评测…';
    setTimeout(submit, 400);
  };
  $('#btnCopyImproved').onclick = async () => {
    try {
      await navigator.clipboard.writeText(data.patched_code);
      $('#applyHint').textContent = '已复制到剪贴板';
    } catch (_) {
      $('#applyHint').textContent = '复制失败，请手动选中代码复制';
    }
  };
}

/* ---------------- 自定义输入 ---------------- */
function openCustom() {
  $('#customModal').classList.remove('hidden');
  $('#customInput').focus();
}
function closeCustom() { $('#customModal').classList.add('hidden'); }

async function runCustom() {
  const input = $('#customInput').value;
  const out = $('#customResult');
  out.innerHTML = '<p class="muted">运行中…</p>';
  try {
    const res = await fetch('/api/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pid: state.pid, code: editor.value, input }),
    });
    const data = await res.json();
    if (data.ok === false) {
      const msgs = (data.diagnoses || []).map((d) =>
        `<li><b>${esc(d.title)}</b>${d.line ? `（第 ${d.line} 行）` : ''}：${esc(d.detail)}</li>`).join('');
      out.innerHTML = `<p class="muted">编译没通过：</p><ul>${msgs}</ul>`;
      return;
    }
    const status = data.status === 'OK' ? '运行完成' : (data.status === 'TLE' ? '超时' : '异常结束');
    out.innerHTML = `<p class="muted">${status}${data.ms ? ' · ' + data.ms.toFixed(0) + ' ms' : ''}
      ${data.reason ? ' · ' + esc(data.reason) : ''}</p>
      <pre>${esc(data.output || '（没有任何输出）')}</pre>`;
  } catch (err) {
    out.innerHTML = `<p class="muted">请求失败：${esc(String(err))}</p>`;
  }
}

/* ---------------- 事件绑定 ---------------- */
$('#btnSubmit').onclick = submit;
$('#btnSamples').onclick = runSamples;
$('#btnCustom').onclick = openCustom;
$('#customClose').onclick = closeCustom;
$('#customRun').onclick = runCustom;
$('#btnImprove').onclick = generateImprove;
$$('.coach-tabs .tab').forEach((btn) => {
  btn.onclick = () => {
    $$('.coach-tabs .tab').forEach((b) => b.classList.toggle('active', b === btn));
    const isGuide = btn.dataset.tab === 'guide';
    $('#guidePanel').classList.toggle('hidden', !isGuide);
    $('#patchPanel').classList.toggle('hidden', isGuide);
  };
});
$('#btnHelp').onclick = () => $('#helpModal').classList.remove('hidden');
$('#helpClose').onclick = () => $('#helpModal').classList.add('hidden');
$('#customModal').addEventListener('click', (e) => { if (e.target.id === 'customModal') closeCustom(); });
$('#helpModal').addEventListener('click', (e) => { if (e.target.id === 'helpModal') $('#helpModal').classList.add('hidden'); });
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') { closeCustom(); $('#helpModal').classList.add('hidden'); }
});

/* ---------------- 启动 ---------------- */
document.querySelectorAll('.mtab').forEach((b) => {
  b.addEventListener('click', () => setView(b.dataset.view));
});
window.addEventListener('resize', () => {
  if (!MOBILE.matches) $('#layout').dataset.view = 'statement';
});
(async function init() {
  await loadProblems();
  // 深链接：/?view=code（在题目加载完之后再应用，避免被默认视图覆盖）
  const v = new URLSearchParams(location.search).get('view');
  if (v === 'code' || v === 'statement' || v === 'result') setView(v);
  refreshEditor();
  for (let i = 0; i < 30; i++) {
    if (await pollStatus()) break;
    await new Promise((r) => setTimeout(r, 800));
  }
})();
