/* Progressive enhancement. Canonical content is rendered into HTML by the build. */
(() => {
  'use strict';
  document.documentElement.classList.add('js');
  const base = document.documentElement.dataset.base || './';
  const $ = (selector, parent = document) => parent.querySelector(selector);
  const $$ = (selector, parent = document) => [...parent.querySelectorAll(selector)];
  const categoryLabels = {
    adhesion: '首层与粘附', extrusion: '挤出与拉丝', surface: '表面质量',
    geometry: '尺寸与形变', support: '支撑与悬垂', motion: '运动与层移'
  };
  const categoryPaths = {
    adhesion: '<path d="M3 17h18M5 14h14M8 10h8M9 5h6v5H9z"/>',
    extrusion: '<path d="M9 3h6v5l-3 4-3-4zM12 12v3M4 18c2-5 5 4 8 0s5 3 8-1"/>',
    surface: '<path d="m4 8 8-4 8 4-8 4zM4 12l8 4 8-4M4 16l8 4 8-4"/>',
    geometry: '<path d="m4 8 8-4 8 4v9l-8 4-8-4zM4 8l8 4 8-4M12 12v9"/>',
    support: '<path d="M4 6h16M7 6v14M17 6v14M4 20h16M7 10l10 6M7 16l10-6"/>',
    motion: '<path d="M4 5h16M4 12h12M8 19h12M17 9l3 3-3 3M7 16l-3 3 3 3"/>'
  };
  const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, character => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[character]));
  const pageURL = (kind, id) => `${base}${kind}/${encodeURIComponent(id)}/`;
  const safeHTTP = value => {
    try { const parsed = new URL(value); return ['https:', 'http:'].includes(parsed.protocol) ? parsed.href : null; }
    catch { return null; }
  };
  const safeDownloadPath = value => typeof value === 'string' && /^downloads\/[a-zA-Z0-9._/-]+$/.test(value) && !value.includes('..') ? base + value : null;
  let catalog = null;
  let toastTimer;

  function notify(message) {
    const toast = $('#toast');
    if (!toast) return;
    toast.textContent = message;
    toast.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { toast.hidden = true; }, 4200);
  }

  const menuButton = $('.menu-toggle');
  const navigation = $('#main-nav');
  const closeMenu = () => {
    if (!menuButton || !navigation) return;
    navigation.classList.remove('is-open');
    menuButton.setAttribute('aria-expanded', 'false');
  };
  menuButton?.addEventListener('click', () => {
    const open = menuButton.getAttribute('aria-expanded') !== 'true';
    menuButton.setAttribute('aria-expanded', String(open));
    navigation?.classList.toggle('is-open', open);
  });
  $$('#main-nav a').forEach(link => link.addEventListener('click', closeMenu));
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && navigation?.classList.contains('is-open')) { closeMenu(); menuButton?.focus(); }
    if (event.key === '/' && !event.metaKey && !event.ctrlKey && !event.altKey && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName || '') && !document.activeElement?.isContentEditable) {
      const search = $('#problem-search');
      if (search && !search.closest('[hidden]')) { event.preventDefault(); search.focus(); }
    }
  });
  document.addEventListener('click', event => {
    if (navigation?.classList.contains('is-open') && !event.target.closest('.site-header')) closeMenu();
  });

  function downloadFile(name, value, type) {
    const file = new Blob([value], {type});
    const url = URL.createObjectURL(file);
    const link = document.createElement('a');
    link.href = url;
    link.download = name;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
  }

  async function copyText(text) {
    try {
      if (!navigator.clipboard?.writeText) throw new Error('Clipboard API unavailable');
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      const previous = document.activeElement;
      const field = document.createElement('textarea');
      field.value = text;
      field.style.cssText = 'position:fixed;left:-9999px;top:0';
      field.setAttribute('aria-hidden', 'true');
      document.body.append(field);
      field.select();
      try {
        return document.execCommand('copy');
      } catch {
        return false;
      } finally {
        field.remove();
        previous?.focus();
      }
    }
  }
  $$('[data-copy-target]').forEach(button => {
    button.hidden = false;
    button.addEventListener('click', async () => {
      const target = document.getElementById(button.dataset.copyTarget);
      if (target) notify(await copyText(target.innerText.trim()) ? '已复制到剪贴板。' : '请选中上方文字，手动复制。');
    });
  });

  function problemCard(problem, index) {
    const category = categoryLabels[problem.category] || problem.category || '问题指南';
    const materials = (problem.scope?.materials || []).filter(material => material !== 'any');
    const tags = materials.length ? materials.map(material => `<span class="tag">${escapeHTML(material)}</span>`).join('') : '<span class="tag">材料不限</span>';
    const evidence = problem.evidence?.level || 'reference';
    const evidenceLabel = {reference:'参考指南', observation:'观察记录', replicated:'有复测记录'}[evidence] || '查看证据';
    const icon = categoryPaths[problem.category] || categoryPaths.geometry;
    return `<article class="problem-card"><div class="card-meta"><span class="card-category"><svg class="category-icon" viewBox="0 0 24 24" aria-hidden="true">${icon}</svg>${escapeHTML(category)}</span><span class="card-index">${String(index + 1).padStart(2, '0')}</span></div><h3><a href="${escapeHTML(pageURL('problems', problem.id))}">${escapeHTML(problem.title)}</a></h3><p class="card-summary">${escapeHTML(problem.summary)}</p><div class="card-bottom"><div class="card-tags"><span class="tag tag-reference">${escapeHTML(evidenceLabel)}</span>${tags}</div></div></article>`;
  }

  function protocolCard(protocol, index) {
    const status = protocol.status === 'proposed' ? '拟议协议' : '查看协议';
    return `<article class="protocol-card"><span class="protocol-number" aria-hidden="true">P.${String(index + 1).padStart(2, '0')}</span><div class="protocol-copy"><h3><a href="${escapeHTML(pageURL('protocols', protocol.id))}">${escapeHTML(protocol.title)}</a></h3><p>${escapeHTML(protocol.summary)}</p></div><span class="tag">${status}</span></article>`;
  }

  function initialiseLibrary(data) {
    const container = $('#problem-results');
    if (!container) return;
    const search = $('#problem-search');
    const materialSelect = $('#material-select');
    const categories = $('.category-filters');
    const count = $('#result-count');
    const clearButton = $('#clear-search');
    const params = new URLSearchParams(location.search);
    const categoryValues = [...new Set(data.problems.map(problem => problem.category))].filter(Boolean);
    const materialValues = [...new Set(data.problems.flatMap(problem => problem.scope?.materials || []))].filter(value => value !== 'any').sort();
    let category = categoryValues.includes(params.get('category')) ? params.get('category') : 'all';
    let material = materialValues.includes(params.get('material')) ? params.get('material') : 'all';
    let query = params.get('q') || '';

    if (categories) {
      categories.innerHTML = ['all', ...categoryValues].map(value => `<button type="button" class="filter-chip${value === category ? ' is-active' : ''}" data-category="${escapeHTML(value)}" aria-pressed="${value === category}">${escapeHTML(value === 'all' ? '全部问题' : categoryLabels[value] || value)}</button>`).join('');
      categories.addEventListener('click', event => {
        const button = event.target.closest('[data-category]');
        if (!button) return;
        category = button.dataset.category;
        $$('[data-category]', categories).forEach(item => { const active = item.dataset.category === category; item.classList.toggle('is-active', active); item.setAttribute('aria-pressed', String(active)); });
        render();
      });
    }
    if (materialSelect) {
      materialSelect.innerHTML = '<option value="all">全部材料</option>' + materialValues.map(value => `<option value="${escapeHTML(value)}">${escapeHTML(value)}</option>`).join('');
      materialSelect.value = material;
      materialSelect.addEventListener('change', () => { material = materialSelect.value; render(); });
    }
    if (search) {
      search.value = query;
      let searchTimer;
      search.addEventListener('input', () => { clearTimeout(searchTimer); searchTimer = setTimeout(() => { query = search.value; render(); }, 120); });
      search.addEventListener('search', () => { query = search.value; render(); });
    }
    clearButton?.addEventListener('click', () => { query = ''; search.value = ''; render(); search.focus(); });

    function updateLocation() {
      const url = new URL(location.href);
      [['q', query.trim()], ['category', category === 'all' ? '' : category], ['material', material === 'all' ? '' : material]].forEach(([key, value]) => value ? url.searchParams.set(key, value) : url.searchParams.delete(key));
      history.replaceState(null, '', url);
    }
    function render() {
      const terms = query.trim().toLocaleLowerCase().split(/\s+/).filter(Boolean);
      const matched = data.problems.filter(problem => {
        if (category !== 'all' && problem.category !== category) return false;
        const availableMaterials = problem.scope?.materials || [];
        if (material !== 'all' && !availableMaterials.includes('any') && !availableMaterials.includes(material)) return false;
        const haystack = [problem.title, problem.summary, ...(problem.aliases || []), ...(problem.symptoms || []), categoryLabels[problem.category], ...availableMaterials].join(' ').toLocaleLowerCase();
        return terms.every(term => haystack.includes(term));
      });
      container.innerHTML = matched.length ? matched.map(problemCard).join('') : '<div class="empty-search"><h3>暂时没有找到匹配的问题</h3><p>试试更短的关键词，或清除分类和材料条件。</p><button class="button button-dark" type="button" id="reset-filters">清除筛选</button></div>';
      if (count) count.textContent = `共 ${matched.length} / ${data.problems.length} 项`;
      if (clearButton) clearButton.hidden = !query;
      $('#reset-filters')?.addEventListener('click', () => {
        query = ''; category = 'all'; material = 'all';
        if (search) search.value = '';
        if (materialSelect) materialSelect.value = 'all';
        $$('[data-category]', categories).forEach(item => { const active = item.dataset.category === 'all'; item.classList.toggle('is-active', active); item.setAttribute('aria-pressed', String(active)); });
        render(); search?.focus();
      });
      updateLocation();
    }
    render();
    $$('[data-enhancement]').forEach(element => { element.hidden = false; });
  }

  function initialiseExperiments(data) {
    const container = $('#experiment-results');
    if (!container) return;
    if (!data.experiments.length) {
      container.innerHTML = '<div class="empty-experiments"><svg class="empty-icon" viewBox="0 0 84 84" aria-hidden="true"><path d="M24 16h40v52H24zM17 24v51h39M32 28h24M32 37h24M32 46h14"/><path class="accent-stroke" d="M54 57h20M64 47v20"/></svg><p class="empty-eyebrow">0 份真实实验记录</p><h3>第一份实测，等你写下。</h3><p>目前尚无已提交的真实实验记录。<br>现有内容为参考指南与拟议实验协议。</p><a class="button button-dark" href="#protocols">从一份实验协议开始</a></div>';
      return;
    }
    container.innerHTML = data.experiments.map(record => `<article class="experiment-card"><div><h3><a href="${escapeHTML(pageURL('experiments', record.id))}">${escapeHTML(record.title || record.id)}</a></h3><p>${escapeHTML(({planned:'计划中',completed:'已完成记录',aborted:'已中止'})[record.status] || record.status || '已提交记录')} · ${escapeHTML(record.id)}</p></div><a class="text-link" href="${escapeHTML(pageURL('experiments', record.id))}">查看记录</a></article>`).join('');
  }

  function applyCatalog(data) {
    data.problems = Array.isArray(data.problems) ? data.problems : [];
    data.protocols = Array.isArray(data.protocols) ? data.protocols : [];
    data.experiments = Array.isArray(data.experiments) ? data.experiments : [];
    catalog = data;
    $$('[data-count]').forEach(element => { element.textContent = String(data[element.dataset.count]?.length ?? 0); });
    const repositoryURL = safeHTTP(data.meta?.repository_url);
    $$('[data-repository]').forEach(link => {
      link.hidden = !repositoryURL;
      if (repositoryURL) { link.href = repositoryURL; link.rel = 'noopener noreferrer'; }
    });
    $$('[data-download]').forEach(link => {
      const downloadPath = safeDownloadPath(data.meta?.downloads?.[link.dataset.download]);
      if (downloadPath) { link.href = downloadPath; link.hidden = false; }
      else if (Object.prototype.hasOwnProperty.call(data.meta || {}, 'downloads')) link.hidden = true;
    });
    const protocols = $('#protocol-results');
    if (protocols) protocols.innerHTML = data.protocols.map(protocolCard).join('') || '<p class="catalog-status">暂时还没有实验协议。你可以先记录问题现象。</p>';
    const problemSelect = $('#report-problem');
    if (problemSelect) {
      const selected = problemSelect.value;
      problemSelect.innerHTML = '<option value="">暂不确定 / 其他问题</option>' + data.problems.map(problem => `<option value="${escapeHTML(problem.id)}">${escapeHTML(problem.title)}</option>`).join('');
      const requested = new URLSearchParams(location.search).get('problem');
      problemSelect.value = data.problems.some(problem => problem.id === requested) ? requested : selected;
    }
    initialiseLibrary(data);
    initialiseExperiments(data);
  }

  const form = $('#contribution-form');
  form?.addEventListener('submit', event => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    const fields = new FormData(form);
    const value = name => String(fields.get(name) || '').trim();
    const generated = new Date().toISOString();
    const draft = {
      schema_version: '1.0.0', kind: 'problem-report-draft', created_at: generated,
      title: value('title'), problem_id: value('problem_id') || null,
      context: {printer: value('printer') || null, material: value('material') || null, slicer: value('slicer') || null},
      observed: value('observed'), attempted: value('attempted') || null,
      attachments: [],
      note: '这是用户整理的问题报告草稿，尚未提交或审阅，不是实验记录或经验证的结论。空值表示未提供。'
    };
    const format = event.submitter?.value === 'json' ? 'json' : 'markdown';
    const filename = `printlab-problem-report-${generated.slice(0, 10)}`;
    if (format === 'json') downloadFile(filename + '.json', JSON.stringify(draft, null, 2) + '\n', 'application/json;charset=utf-8');
    else {
      const problem = catalog?.problems.find(item => item.id === draft.problem_id);
      const cleanLine = text => String(text).replace(/\r?\n/g, ' ');
      const markdown = `# 问题报告草稿：${cleanLine(draft.title)}\n\n> 尚未提交或审阅。这是一份问题报告，不是实验记录或经验证的结论。\n\n- 草稿生成时间：${generated}\n- 相关问题：${problem ? `${cleanLine(problem.title)} (${problem.id})` : draft.problem_id || '未选择'}\n- 打印机：${cleanLine(draft.context.printer || '未提供')}\n- 耗材：${cleanLine(draft.context.material || '未提供')}\n- 切片软件与版本：${cleanLine(draft.context.slicer || '未提供')}\n\n## 观察到的现象\n\n${draft.observed}\n\n## 已尝试的方法与结果\n\n${draft.attempted || '未提供'}\n\n## 待补充的信息与附件\n\n请按实际情况补充打印参数、照片、切片配置及尝试结果；未测量的信息请标注未知，不要推测为实测数据。\n\n## 提交前\n\n检查是否含个人信息、设备序列号、私有文件路径或凭据，再自行提交至项目讨论区或仓库。\n`;
      downloadFile(filename + '.md', markdown, 'text/markdown;charset=utf-8');
    }
    const status = $('#form-status');
    if (status) { status.textContent = `已开始下载 ${format === 'json' ? 'JSON' : 'Markdown'} 草稿。请检查内容后自行提交。`; status.classList.add('success'); }
    notify(`已生成 ${format === 'json' ? 'JSON' : 'Markdown'} 草稿；没有向服务器发送表单内容。`);
  });

  if (form) $$('button[type="submit"]', form).forEach(button => { button.disabled = false; });

  fetch(base + 'catalog.json', {credentials: 'same-origin'})
    .then(response => { if (!response.ok) throw new Error(`Catalog returned ${response.status}`); return response.json(); })
    .then(applyCatalog)
    .catch(() => {
      const status = $('#catalog-status');
      if (status) { status.textContent = '暂时无法加载筛选功能。你仍可浏览下方条目与详情。'; status.hidden = false; }
    });
})();
