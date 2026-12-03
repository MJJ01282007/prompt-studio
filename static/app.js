(() => {
'use strict';

const $ = s => document.querySelector(s);
const S = {
  projects: [], templates: [], cur: null, detail: null,
  tab: 'projects', stepKey: null, lastRun: null, filter: 'all', lan: []
};
const AUTO_VARS = new Set(['剧本', '集数', '风格', '比例', '已有资产', '剧情', '故事情节', '推文文案', '场景与剧本']);
const TYPE_NAME = { char: '角色', scene: '场景', prop: '道具', fx: '特效', shot: '分镜', video: '视频' };

/* ---------------- utils ---------------- */
function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
function toast(msg) {
  const t = $('#toast'); t.textContent = msg; t.classList.add('on');
  clearTimeout(t._t); t._t = setTimeout(() => t.classList.remove('on'), 1600);
}

async function copyText(text) {
  let ok = false;
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text); ok = true;
    }
  } catch (e) { }
  if (!ok) {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.cssText = 'position:fixed;top:0;left:0;opacity:0;font-size:16px';
    document.body.appendChild(ta);
    ta.focus(); ta.select();
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    document.body.removeChild(ta);
  }
  if (navigator.vibrate) navigator.vibrate(28);
  toast(ok ? '已复制' : '复制失败，长按选中手动复制');
  return ok;
}

async function api(path, opt = {}) {
  const o = Object.assign({ headers: { 'Content-Type': 'application/json' } }, opt);
  if (o.body && typeof o.body !== 'string') o.body = JSON.stringify(o.body);
  const res = await fetch(path, o);
  const j = await res.json().catch(() => ({ ok: false, error: '返回解析失败' }));
  if (!j.ok) throw new Error(j.error || ('HTTP ' + res.status));
  return j.data;
}

function overlay(on, txt, sub) {
  const o = $('#overlay');
  o.classList.toggle('on', on);
  if (txt) $('#ovtxt').textContent = txt;
  if (sub !== undefined) $('#ovsub').textContent = sub;
}

function modal(html) {
  $('#mbox').innerHTML = html;
  $('#modal').classList.add('on');
}
function closeModal() { $('#modal').classList.remove('on'); }

/* ---------------- boot ---------------- */
async function boot() {
  try {
    const d = await api('/api/bootstrap');
    S.projects = d.projects; S.templates = d.templates; S.lan = d.lan || [];
  } catch (e) {
    $('#view').innerHTML = `<div class="empty">连不上服务：${esc(e.message)}</div>`;
    return;
  }
  render();
}

/* ---------------- render root ---------------- */
function render() {
  document.querySelectorAll('.tabs button').forEach(b => b.classList.toggle('on', b.dataset.tab === S.tab));
  $('#crumb').textContent = S.cur ? S.cur.name : '';
  if (S.tab === 'projects') renderProjects();
  else if (S.tab === 'work') renderWork();
  else if (S.tab === 'assets') renderAssets();
  else if (S.tab === 'templates') renderTemplates();
}

/* ---------------- projects ---------------- */
function renderProjects() {
  const list = S.projects;
  $('#view').innerHTML = `
    <div class="h1">项目 <span class="muted" style="font-size:12px;font-weight:400">${list.length} 个</span></div>
    <div class="pgrid">
      ${list.map(p => `
        <div class="pcard" data-act="open" data-id="${p.id}">
          <div class="pname">${esc(p.name)}</div>
          <div class="pmeta">${p.script_count} 集剧本 · ${p.asset_count} 条资产</div>
          <div class="tagline">
            <span class="tag">${esc(p.style)}</span>
            <span class="tag">${esc(p.ratio)}</span>
            ${p.client ? `<span class="tag">${esc(p.client)}</span>` : ''}
          </div>
        </div>`).join('')}
      <div class="pcard" data-act="newproject" style="border-style:dashed;display:flex;align-items:center;justify-content:center;min-height:104px">
        <span style="color:var(--pri2);font-size:14px">＋ 新建项目</span>
      </div>
    </div>`;
}

function newProjectDialog() {
  modal(`
    <div class="h1">新建项目</div>
    <div class="varsbox">
      <div><label class="vlabel">项目名（剧名）</label><input id="pd_name" placeholder="例：重生之我在都市当刀神"></div>
      <div class="row">
        <div class="grow"><label class="vlabel">客户/剧组（可空）</label><input id="pd_client" placeholder="选填"></div>
        <div class="grow"><label class="vlabel">画幅</label>
          <select id="pd_ratio"><option>9:16</option><option>16:9</option><option>1:1</option><option>3:4</option><option>4:3</option></select></div>
      </div>
      <div><label class="vlabel">全片风格锁定</label>
        <select id="pd_style">
          <option>2D国漫赛璐璐</option><option>半写实电影感</option><option>古风工笔</option>
          <option>赛博暗夜</option><option>暗黑惊悚</option>
        </select></div>
    </div>
    <div class="row" style="margin-top:6px">
      <button class="btn ghost grow" data-act="close-modal">取消</button>
      <button class="btn pri grow" data-act="create-project">创建</button>
    </div>`);
}

/* ---------------- work ---------------- */
async function openProject(id) {
  S.cur = S.projects.find(p => p.id === id) || null;
  if (!S.cur) return;
  await loadDetail();
  S.tab = 'work';
  render();
}

async function loadDetail() {
  S.detail = await api('/api/project/' + S.cur.id);
  S.cur = S.detail.project;
}

function renderWork() {
  if (!S.cur) {
    $('#view').innerHTML = `<div class="empty">先选一个项目<br><br><button class="btn pri" data-act="goto-projects">去项目列表</button></div>`;
    return;
  }
  const groups = {};
  S.templates.forEach(t => { (groups[t.category] = groups[t.category] || []).push(t); });
  const scripts = S.detail.scripts;
  const tpl = S.templates.find(t => t.key === S.stepKey);

  $('#view').innerHTML = `
    <div class="h1">${esc(S.cur.name)}
      <span class="muted" style="font-size:12px;font-weight:400">${esc(S.cur.style)}</span>
      <button class="btn sm ghost" data-act="manage-script" style="margin-left:auto">剧本 ${scripts.length}</button>
    </div>
    ${scripts.length === 0 ? `<div class="card" style="border-color:#3b2f6b;background:#171331">
      <div style="font-size:14px">这个项目还没有剧本。</div>
      <div class="muted" style="margin:6px 0 12px">粘贴文本或上传 docx / pdf / txt，之后所有模板都能直接调用。</div>
      <button class="btn pri" data-act="manage-script">导入剧本</button>
    </div>` : ''}
    <div class="wb">
      <div class="steps">
        ${Object.keys(groups).map(g => `
          <div class="grp">${esc(g)}</div>
          ${groups[g].map(t => `<button class="step ${S.stepKey === t.key ? 'on' : ''}" data-act="pick" data-key="${esc(t.key)}">
            <span class="dot"></span><span>${esc(t.title)}</span></button>`).join('')}
        `).join('')}
      </div>
      <div class="runpane" id="runpane"></div>
    </div>`;
  renderRunPane(tpl);
}

function renderRunPane(tpl) {
  const pane = $('#runpane');
  if (!tpl) {
    pane.innerHTML = `<div class="empty">← 左边选一个步骤开始</div>`;
    return;
  }
  const vars = (tpl.vars || '').split(',').map(s => s.trim()).filter(v => v && !AUTO_VARS.has(v));
  pane.innerHTML = `
    <div class="card">
      <div class="row" style="margin-bottom:4px">
        <div class="grow"><b style="font-size:15px">${esc(tpl.title)}</b></div>
        <span class="chip">${tpl.output === 'json' ? '结构化' : '文本'}</span>
      </div>
      <div class="muted" style="font-size:12px;margin-bottom:12px">${esc(tpl.category)} · 用 ${esc(S.cur.style)} · ${esc(S.cur.ratio)}</div>
      <div class="varsbox">
        ${vars.map(v => `<div>
          <label class="vlabel">${esc(v)}</label>
          ${v.includes('结果') || v.includes('清单') || v.includes('产出') || v.includes('描述') || v.includes('场景与')
            ? `<textarea id="v_${esc(v)}" rows="4" placeholder="粘上一步的结果，或点下方按钮自动填入"></textarea>`
            : `<input id="v_${esc(v)}" placeholder="${esc(v)}">`}
        </div>`).join('')}
      </div>
      <div class="runbar">
        <button class="btn pri" data-act="run" data-key="${esc(tpl.key)}">▸ 生成</button>
        ${vars.length ? `<button class="btn sm ghost" data-act="fill-last">填入上次结果</button>` : ''}
        <span class="muted" style="font-size:12px">${tpl.output === 'json' ? '自动质检 · 不合格回炉一次' : ''}</span>
      </div>
      <div class="res" id="res">${S.lastRun && S.lastRun.key === tpl.key ? '' : ''}</div>
    </div>`;
  if (S.lastRun && S.lastRun.key === tpl.key) paintResult(S.lastRun);
}

async function runTemplate(key) {
  const tpl = S.templates.find(t => t.key === key);
  if (!tpl) return;
  const inputs = {};
  (tpl.vars || '').split(',').map(s => s.trim()).filter(v => v && !AUTO_VARS.has(v)).forEach(v => {
    const el = document.getElementById('v_' + v);
    if (el && el.value.trim()) inputs[v] = el.value.trim();
  });
  let sec = 0;
  overlay(true, '正在调用模型…', '0 秒 · 长剧本可能需要 1–3 分钟');
  const timer = setInterval(() => {
    sec++;
    $('#ovsub').textContent = sec + ' 秒 · 长剧本可能需要 1–3 分钟';
  }, 1000);
  try {
    const r = await api('/api/run', {
      method: 'POST',
      body: { project_id: S.cur.id, template: key, inputs }
    });
    r.key = key;
    S.lastRun = r;
    paintResult(r);
    await loadDetail();
    if (r.asset_ids && r.asset_ids.length) toast(`已入库 ${r.asset_ids.length} 条`);
  } catch (e) {
    paintResult({ key, text: '出错：' + e.message, data: null, fails: [], grade: 'bad' });
  } finally {
    clearInterval(timer);
    overlay(false);
  }
}

function paintResult(r) {
  const box = $('#res');
  if (!box) return;
  const d = r.data;
  let html = '';

  if (r.fails && r.fails.length) {
    html += `<div class="qaline">${r.fails.map(f =>
      `<span class="qatag ${f.level === 'warn' ? 'w' : ''}">${f.level === 'warn' ? '建议' : '不通过'} · ${esc(f.msg)}</span>`).join('')}</div>`;
  }

  if (d && Array.isArray(d.assets)) {
    html += d.assets.map(a => assetCard(a)).join('');
  } else if (d && Array.isArray(d.shots)) {
    html += d.shots.map(s => `
      <div class="acard">
        <button class="copybtn" data-act="copy" data-txt="${esc(JSON.stringify(s))}">⧉</button>
        <div class="ahead"><span class="aname">镜 ${esc(s.no)}</span>
          <span class="chip t-shot">${esc(s.shot_size || '')}</span>
          <span class="chip">${esc(s.angle || '')}</span>
          <span class="chip">${esc(s.lens || '')}</span>
          <span class="chip">${esc(s.move || '')}</span>
          <span class="chip">${esc(s.dur || '')}s</span></div>
        <div class="adesc">${esc(s.desc || '')}</div>
        ${s.audio ? `<div class="aalias">声音：${esc(s.audio)}</div>` : ''}
      </div>`).join('');
  } else if (d && typeof d === 'object') {
    const arrKey = Object.keys(d).find(k => Array.isArray(d[k]) && d[k].length && typeof d[k][0] === 'object');
    if (arrKey) {
      html += tableOf(d[arrKey]);
    } else if (d.text) {
      html += textCard(d.text, JSON.stringify(d));
    } else {
      html += textCard(r.text, r.text);
    }
  } else if (r.text) {
    html += textCard(r.text, r.text);
  }

  if (r.ms) html += `<div class="muted" style="font-size:11.5px;text-align:right">${esc(r.model || '')} · ${(r.ms / 1000).toFixed(1)}s</div>`;
  box.innerHTML = html;
}

function assetCard(a) {
  const t = a.type || 'char';
  const f = (a.qa_report || []);
  const cls = f.some(x => x.level === 'bad') ? 'bad' : (f.length ? 'warn' : '');
  const copyTxt = buildCopyText(a);
  return `<div class="acard ${cls}">
    <button class="copybtn" data-act="copy" data-txt="${esc(copyTxt)}">⧉</button>
    <div class="ahead">
      <span class="aname">${esc(a.name || '未命名')}</span>
      <span class="chip t-${esc(t)}">${TYPE_NAME[t] || t}</span>
      ${a.recurring ? `<span class="chip">重复</span>` : ''}
      ${(a.episodes && a.episodes.length) ? `<span class="chip">集 ${esc([].concat(a.episodes).join(','))}</span>` : ''}
    </div>
    <div class="adesc">${esc(a.desc_zh || '')}</div>
    ${a.negative ? `<div class="aneg">负面：${esc(a.negative)}</div>` : ''}
    ${a.aliases ? `<div class="aalias">代称：${esc(a.aliases)}</div>` : ''}
  </div>`;
}

function buildCopyText(a) {
  let t = a.desc_zh || '';
  if (a.style_lock) t = a.style_lock + '，' + t;
  if (a.ratio) t += `\n比例：${a.ratio}`;
  if (a.negative) t += `\n负面：${a.negative}`;
  return t;
}

function textCard(txt, copy) {
  return `<div class="acard">
    <button class="copybtn" data-act="copy" data-txt="${esc(copy || txt)}">⧉</button>
    <pre class="raw">${esc(txt)}</pre>
  </div>`;
}

function tableOf(arr) {
  const cols = Object.keys(arr[0] || {}).filter(k => typeof arr[0][k] !== 'object');
  const objCols = Object.keys(arr[0] || {}).filter(k => typeof arr[0][k] === 'object');
  return `<div class="card" style="overflow-x:auto">
    <table class="tb"><thead><tr>${cols.map(c => `<th>${esc(c)}</th>`).join('')}</tr></thead>
    <tbody>${arr.map(r => `<tr>${cols.map(c => `<td>${esc(Array.isArray(r[c]) ? r[c].join(',') : r[c])}</td>`).join('')}</tr>`).join('')}</tbody>
    </table></div>`;
}

/* ---------------- scripts ---------------- */
function scriptDialog() {
  modal(`
    <div class="h1">剧本管理</div>
    <div class="muted" style="font-size:12.5px;margin-bottom:12px">可以分集导入，也可以一次性贴全文（会自动当第 1 集）。</div>
    <div class="varsbox">
      <div class="row">
        <div style="width:110px"><label class="vlabel">第几集</label><input id="sc_ep" value="${(S.detail.scripts.length + 1)}"></div>
        <div class="grow"><label class="vlabel">标题（可空）</label><input id="sc_title" placeholder="例：归来"></div>
      </div>
      <div><label class="vlabel">正文</label><textarea id="sc_text" rows="10" placeholder="把剧本粘这里…"></textarea></div>
      <div class="row">
        <button class="btn grow" data-act="pick-file">📎 上传 docx / pdf / txt</button>
        <input type="file" id="filein" accept=".docx,.pdf,.txt,.md,.doc,.srt" hidden>
      </div>
    </div>
    <div class="h2">已导入 ${S.detail.scripts.length} 集</div>
    ${S.detail.scripts.map(s => `<div class="row" style="padding:8px 0;border-bottom:1px solid var(--line)">
      <div class="grow" style="font-size:13.5px">第 ${s.episode} 集 ${s.title ? '· ' + esc(s.title) : ''}
        <span class="muted" style="font-size:11.5px">${s.chars} 字</span></div>
      <button class="btn sm ghost" data-act="del-script" data-id="${s.id}" style="color:#f87171">删除</button>
    </div>`).join('') || '<div class="muted" style="font-size:13px">还没有剧本</div>'}
    <div class="row" style="margin-top:16px">
      <button class="btn ghost grow" data-act="close-modal">关闭</button>
      <button class="btn pri grow" data-act="save-script">保存本集</button>
    </div>`);
}

/* ---------------- assets ---------------- */
function renderAssets() {
  if (!S.cur) { $('#view').innerHTML = `<div class="empty">先选一个项目</div>`; return; }
  const all = S.detail.assets;
  const types = ['all', ...new Set(all.map(a => a.type))];
  const list = S.filter === 'all' ? all : all.filter(a => a.type === S.filter);
  $('#view').innerHTML = `
    <div class="h1">资产库 <span class="muted" style="font-size:12px;font-weight:400">${all.length} 条</span>
      <button class="btn sm ghost" data-act="export" style="margin-left:auto">导出</button></div>
    <div class="filters">
      ${types.map(t => `<button class="${S.filter === t ? 'on' : ''}" data-act="filter" data-t="${esc(t)}">
        ${t === 'all' ? '全部' : (TYPE_NAME[t] || t)} (${t === 'all' ? all.length : all.filter(a => a.type === t).length})</button>`).join('')}
    </div>
    <div class="agrid">
      ${list.map(a => {
        const f = a.qa_report_arr || [];
        const cls = f.some(x => x.level === 'bad') ? 'bad' : (f.length ? 'warn' : '');
        return `<div class="acard ${cls}">
          <button class="copybtn" data-act="copy" data-txt="${esc(buildCopyText(a))}">⧉</button>
          <div class="ahead"><span class="aname">${esc(a.name)}</span>
            <span class="chip t-${esc(a.type)}">${TYPE_NAME[a.type] || a.type}</span></div>
          <div class="adesc">${esc(a.desc_zh)}</div>
          ${a.negative ? `<div class="aneg">负面：${esc(a.negative)}</div>` : ''}
          ${f.length ? `<div class="qaline">${f.slice(0, 4).map(x =>
            `<span class="qatag ${x.level === 'warn' ? 'w' : ''}">${esc(x.msg)}</span>`).join('')}</div>` : ''}
          <div class="row" style="margin-top:10px;justify-content:flex-end">
            <button class="btn sm ghost" data-act="del-asset" data-id="${a.id}" style="color:#f87171">删除</button>
          </div>
        </div>`;
      }).join('') || '<div class="empty">这个筛选下没有资产</div>'}
    </div>`;
}

/* ---------------- templates ---------------- */
function renderTemplates() {
  $('#view').innerHTML = `
    <div class="h1">模板库 <span class="muted" style="font-size:12px;font-weight:400">${S.templates.length} 个</span>
      <button class="btn sm ghost" data-act="restore-tpl" style="margin-left:auto">恢复默认</button></div>
    <div class="tlist">
      ${S.templates.map(t => `<div class="titem" data-act="edit-tpl" data-key="${esc(t.key)}">
        <span style="font-size:16px;color:${t.output === 'json' ? 'var(--pri2)' : 'var(--warn)'}">${t.output === 'json' ? '◈' : '≡'}</span>
        <span class="tt">${esc(t.title)}</span>
        <span class="tc">${esc(t.category)}</span>
      </div>`).join('')}
    </div>`;
}

function editTplDialog(key) {
  const t = S.templates.find(x => x.key === key);
  if (!t) return;
  modal(`
    <div class="h1" style="font-size:16px">${esc(t.title)}</div>
    <div class="varsbox">
      <div class="row">
        <div class="grow"><label class="vlabel">标题</label><input id="tp_title" value="${esc(t.title)}"></div>
        <div style="width:120px"><label class="vlabel">输出</label>
          <select id="tp_output"><option value="json" ${t.output === 'json' ? 'selected' : ''}>结构化 JSON</option>
          <option value="text" ${t.output === 'text' ? 'selected' : ''}>纯文本</option></select></div>
      </div>
      <div class="row">
        <div class="grow"><label class="vlabel">分类</label><input id="tp_cat" value="${esc(t.category)}"></div>
        <div class="grow"><label class="vlabel">变量（逗号分隔）</label><input id="tp_vars" value="${esc(t.vars || '')}"></div>
      </div>
      <div><label class="vlabel">模板正文（{{变量}} 会被替换）</label>
        <textarea id="tp_body" rows="18" style="font-family:ui-monospace,Consolas,monospace;font-size:13px">${esc(t.body)}</textarea></div>
    </div>
    <div class="row" style="margin-top:14px">
      <button class="btn ghost grow" data-act="close-modal">取消</button>
      <button class="btn pri grow" data-act="save-tpl" data-key="${esc(key)}">保存</button>
    </div>`);
}

/* ---------------- settings ---------------- */
function settingsDialog() {
  const lan = S.lan.length ? S.lan : ['(未检测到)'];
  modal(`
    <div class="h1">设置</div>
    <div class="card" style="margin-bottom:14px;background:#101a20;border-color:#1e3d44">
      <div style="font-size:13px;color:#7fd8e8;margin-bottom:6px">手机访问地址（连同一个 WiFi）</div>
      ${lan.map(ip => `<div style="font-family:ui-monospace,monospace;font-size:15px;color:#fff">
        http://${esc(ip)}:8000 <button class="btn sm ghost" data-act="copy" data-txt="http://${esc(ip)}:8000">复制</button></div>`).join('')}
      <div class="muted" style="font-size:12px;margin-top:8px">手机 Chrome 打开后 → 菜单 → 添加到主屏幕，就有 App 图标了。</div>
    </div>
    <div class="varsbox">
      <div><label class="vlabel">API Key（只存在这台电脑上）</label><input id="cf_key" placeholder="sk-...（留空则不修改）" value=""></div>
      <div><label class="vlabel">Base URL</label><input id="cf_url" value="${esc('https://api.deepseek.com/v1')}"></div>
      <div class="row">
        <div class="grow"><label class="vlabel">强模型（拆解）</label><input id="cf_pro" value="deepseek-v4-pro"></div>
        <div class="grow"><label class="vlabel">快模型（改写）</label><input id="cf_flash" value="deepseek-flash"></div>
      </div>
    </div>
    <div class="muted" style="font-size:12px;margin-top:10px">改端口/密钥请直接编辑 config.json 后重启程序。</div>
    <div class="row" style="margin-top:16px">
      <button class="btn ghost grow" data-act="close-modal">关闭</button>
      <button class="btn pri grow" data-act="save-cfg">保存</button>
    </div>`);
  api('/api/bootstrap').then(d => {
    if (document.getElementById('cf_url') && d.cfg) {
      document.getElementById('cf_url').value = d.cfg.base_url || '';
      document.getElementById('cf_pro').value = d.cfg.model_pro || '';
      document.getElementById('cf_flash').value = d.cfg.model_flash || '';
    }
  }).catch(() => { });
}

/* ---------------- events ---------------- */
document.addEventListener('click', async (e) => {
  const el = e.target.closest('[data-act]');
  if (!el) return;
  const act = el.dataset.act;
  try {
    if (act === 'copy') {
      e.stopPropagation();
      await copyText(el.dataset.txt);
      el.classList.add('done'); setTimeout(() => el.classList.remove('done'), 900);
      return;
    }
    if (act === 'open') { await openProject(+el.dataset.id); return; }
    if (act === 'newproject') { newProjectDialog(); return; }
    if (act === 'close-modal') { closeModal(); return; }
    if (act === 'goto-projects') { S.tab = 'projects'; render(); return; }

    if (act === 'create-project') {
      const name = $('#pd_name').value.trim();
      if (!name) return toast('填个项目名');
      const d = await api('/api/project', {
        method: 'POST', body: {
          name, client: $('#pd_client').value.trim(),
          style: $('#pd_style').value, ratio: $('#pd_ratio').value
        }
      });
      closeModal();
      S.projects = (await api('/api/bootstrap')).projects;
      await openProject(d.id);
      return;
    }
    if (act === 'pick') {
      S.stepKey = el.dataset.key; S.lastRun = null;
      document.querySelectorAll('.step').forEach(s => s.classList.toggle('on', s === el));
      renderRunPane(S.templates.find(t => t.key === S.stepKey));
      return;
    }
    if (act === 'run') { await runTemplate(el.dataset.key); return; }
    if (act === 'fill-last') {
      if (!S.lastRun) return toast('还没有可用的上次结果');
      document.querySelectorAll('#runpane textarea,#runpane input').forEach(i => { if (!i.value) i.value = S.lastRun.text; });
      toast('已填入');
      return;
    }
    if (act === 'manage-script') { scriptDialog(); return; }
    if (act === 'pick-file') { $('#filein').click(); return; }
    if (act === 'save-script') {
      const text = $('#sc_text').value.trim();
      if (!text) return toast('正文为空');
      await api(`/api/project/${S.cur.id}/script`, {
        method: 'POST', body: { text, episode: +$('#sc_ep').value || 1, title: $('#sc_title').value.trim() }
      });
      await loadDetail(); closeModal(); render(); toast('已保存');
      return;
    }
    if (act === 'del-script') {
      await api('/api/script/' + el.dataset.id, { method: 'DELETE' });
      await loadDetail(); scriptDialog(); render();
      return;
    }
    if (act === 'filter') { S.filter = el.dataset.t; renderAssets(); return; }
    if (act === 'del-asset') {
      if (!confirm('删除这条资产？')) return;
      await api('/api/asset/' + el.dataset.id, { method: 'DELETE' });
      await loadDetail(); renderAssets(); return;
    }
    if (act === 'export') {
      const txt = S.detail.assets.map(a => `【${TYPE_NAME[a.type] || a.type}】${a.name}\n${buildCopyText(a)}\n`).join('\n--------------------\n');
      await copyText(txt);
      return;
    }
    if (act === 'edit-tpl') { editTplDialog(el.dataset.key); return; }
    if (act === 'save-tpl') {
      await api('/api/template', {
        method: 'POST', body: {
          key: el.dataset.key, title: $('#tp_title').value, category: $('#tp_cat').value,
          output: $('#tp_output').value, vars: $('#tp_vars').value, body: $('#tp_body').value,
          sort: (S.templates.find(t => t.key === el.dataset.key) || {}).sort || 99
        }
      });
      S.templates = (await api('/api/bootstrap')).templates;
      closeModal(); renderTemplates(); toast('模板已保存');
      return;
    }
    if (act === 'restore-tpl') {
      if (!confirm('恢复全部默认模板？你改过的会被覆盖。')) return;
      await api('/api/reset_templates', { method: 'POST', body: {} });
      S.templates = (await api('/api/bootstrap')).templates;
      renderTemplates(); toast('已恢复');
      return;
    }
    if (act === 'save-cfg') {
      const body = { base_url: $('#cf_url').value.trim(), model_pro: $('#cf_pro').value.trim(), model_flash: $('#cf_flash').value.trim() };
      const k = $('#cf_key').value.trim();
      if (k) body.api_key = k;
      await api('/api/config', { method: 'POST', body });
      closeModal(); toast('已保存');
      return;
    }
  } catch (err) {
    toast(err.message || '出错');
  }
});

document.addEventListener('change', async (e) => {
  if (e.target.id === 'filein') {
    const f = e.target.files[0];
    if (!f) return;
    overlay(true, '正在解析 ' + f.name, '');
    try {
      const b64 = await new Promise((res, rej) => {
        const r = new FileReader();
        r.onload = () => res(String(r.result).split(',')[1]);
        r.onerror = rej;
        r.readAsDataURL(f);
      });
      const d = await api('/api/upload', { method: 'POST', body: { name: f.name, data: b64 } });
      $('#sc_text').value = d.text;
      toast(`已解析 ${d.chars} 字`);
    } catch (err) { toast(err.message || '解析失败'); }
    finally { overlay(false); }
  }
});

$('#modal').addEventListener('click', e => { if (e.target.id === 'modal') closeModal(); });
$('#brandHome').addEventListener('click', () => { S.tab = 'projects'; render(); });
$('#btnSetting').addEventListener('click', settingsDialog);
document.querySelectorAll('.tabs button').forEach(b => {
  b.addEventListener('click', () => { S.tab = b.dataset.tab; render(); });
});

boot();
})();
