(function () {
  'use strict';

  var D = window.SITE_DATA || {};
  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };

  function esc(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  /* ---------- toast & copy ---------- */
  var toastTimer = null;
  function showToast(msg) {
    var t = document.getElementById('toast');
    if (!t) return;
    t.textContent = msg || '已复制';
    t.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.classList.remove('show'); }, 2200);
  }
  function fallbackCopy(text, msg) {
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed'; ta.style.opacity = '0';
    document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); showToast(msg || '已复制'); } catch (e) {}
    document.body.removeChild(ta);
  }
  function copyText(text, msg) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { showToast(msg || '已复制'); }).catch(function () { fallbackCopy(text, msg); });
    } else { fallbackCopy(text, msg); }
  }

  /* ---------- header navigation ---------- */
  var menuToggle = document.getElementById('menuToggle');
  var siteNav = document.getElementById('siteNav');
  function closeNavGroups(except) {
    $$('.nav-group.open').forEach(function (g) {
      if (g === except) return;
      g.classList.remove('open');
      var b = $('.nav-btn', g); if (b) b.setAttribute('aria-expanded', 'false');
    });
  }
  if (menuToggle && siteNav) {
    menuToggle.addEventListener('click', function () {
      var open = document.body.classList.toggle('nav-open');
      menuToggle.setAttribute('aria-expanded', String(open));
    });
    $$('.nav-group > .nav-btn').forEach(function (btn) {
      btn.addEventListener('click', function (e) {
        e.stopPropagation();
        var group = btn.closest('.nav-group');
        var willOpen = !group.classList.contains('open');
        closeNavGroups(group);
        group.classList.toggle('open', willOpen);
        btn.setAttribute('aria-expanded', String(willOpen));
      });
    });
    document.addEventListener('click', function (e) {
      if (!e.target.closest('.nav-group')) closeNavGroups(null);
      if (document.body.classList.contains('nav-open') && !e.target.closest('.site-nav') && !e.target.closest('#menuToggle')) {
        document.body.classList.remove('nav-open');
        menuToggle.setAttribute('aria-expanded', 'false');
      }
    });
    $$('a', siteNav).forEach(function (a) {
      a.addEventListener('click', function () {
        document.body.classList.remove('nav-open');
        menuToggle.setAttribute('aria-expanded', 'false');
      });
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') {
        closeNavGroups(null);
        if (document.body.classList.contains('nav-open')) {
          document.body.classList.remove('nav-open');
          menuToggle.setAttribute('aria-expanded', 'false');
        }
      }
    });
  }

  /* ---------- filter groups (insights / videos / courses / skills) ---------- */
  $$('[data-filter-group]').forEach(function (group) {
    var target = $(group.dataset.target);
    if (!target) return;
    group.addEventListener('click', function (e) {
      var btn = e.target.closest('[data-filter]');
      if (!btn) return;
      $$('.chip', group).forEach(function (c) { c.classList.toggle('active', c === btn); });
      var val = btn.dataset.filter;
      $$('[data-cat]', target).forEach(function (item) {
        item.hidden = !(val === 'all' || item.dataset.cat === val);
      });
    });
  });

  /* ---------- modal ---------- */
  var modal = document.getElementById('siteModal');
  var modalBody = document.getElementById('modalBody');
  var lastFocused = null;

  function contentHashIsOpen() {
    return /^#(article|video|book|course|skill)-/.test(location.hash);
  }
  function openModal(html) {
    if (!modal || !modalBody) return;
    lastFocused = document.activeElement;
    modalBody.innerHTML = html;
    modal.classList.add('open');
    document.body.style.overflow = 'hidden';
    var closeBtn = document.getElementById('modalClose');
    if (closeBtn) closeBtn.focus();
  }
  function stopVideo() {
    var v = document.querySelector('#modalBody video');
    if (v) {
      try { v.pause(); v.removeAttribute('src'); v.load(); } catch (e) {}
    }
  }
  function closeModal() {
    if (!modal || !modalBody) return;
    stopVideo();
    modal.classList.remove('open');
    document.body.style.overflow = '';
    modalBody.innerHTML = '';
    if (contentHashIsOpen()) {
      try { history.replaceState(null, '', location.pathname + location.search); } catch (e) {}
    }
    if (lastFocused && lastFocused.focus) { try { lastFocused.focus(); } catch (e) {} }
  }
  if (modal) {
    document.getElementById('modalClose').addEventListener('click', closeModal);
    modal.addEventListener('click', function (e) { if (e.target === modal) closeModal(); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeModal(); });
  }

  /* ---------- article modal ---------- */
  function openArticleModal(id) {
    var a = (D.ARTICLES || []).filter(function (x) { return x.id === id; })[0];
    if (!a) return;
    var pts = (a.points || []).map(function (p) { return '<li>' + esc(p) + '</li>'; }).join('');
    openModal(
      '<span class="pill pill-accent">' + esc(a.cat) + '</span>' +
      '<h2>' + esc(a.title) + '</h2>' +
      '<div class="modal-sub">' + esc(a.date) + ' · 深度洞察</div>' +
      (a.quote ? '<blockquote style="margin:18px 0;padding:4px 0 4px 16px;border-left:3px solid var(--accent);font-family:var(--serif);font-size:20px;line-height:1.6;">' + esc(a.quote) + '</blockquote>' : '') +
      '<p>' + esc(a.summary) + '</p>' +
      (pts ? '<h3 style="font-size:17px;margin:16px 0 6px;">核心要点</h3><ul>' + pts + '</ul>' : '') +
      '<p style="margin-top:18px;"><a class="btn btn-accent btn-sm" href="booking.html">预约 30 分钟诊断</a> <a class="btn btn-ghost btn-sm" href="insights.html">返回深度洞察</a></p>'
    );
  }

  /* ---------- video modal ---------- */
  function openVideoModal(id) {
    var v = (D.VIDEOS || []).filter(function (x) { return x.id === id; })[0];
    if (!v) return;
    var media;
    if (v.src) {
      media = '<div style="margin-top:14px;background:#000;border-radius:12px;overflow:hidden;"><video id="activeVideo" controls autoplay playsinline preload="auto" poster="' + esc(v.cover) + '" src="' + esc(v.src) + '" style="display:block;width:100%;max-height:68vh;"></video></div>' +
        '<p class="source" style="margin-top:8px;">若视频加载慢，可<a href="' + esc(v.src) + '" target="_blank" rel="noopener">新窗口打开 / 下载 ↗</a></p>';
    } else {
      media = '<img src="' + esc(v.cover) + '" alt="' + esc(v.title) + '" style="width:100%;max-width:360px;border-radius:12px;display:block;margin:16px auto;border:1px solid var(--line);" />' +
        '<p>该条为封面版，暂未嵌入视频。观看完整版可关注视频号「陈菜根」，或发邮件到 <strong>328608137@qq.com</strong>。</p>';
    }
    openModal(
      '<span class="pill">' + esc(v.cat) + '</span>' +
      '<h2>' + esc(v.title) + '</h2>' +
      '<div class="modal-sub">' + esc(v.date) + ' · 视频拆解</div>' +
      media +
      '<p style="margin-top:16px;"><a class="btn btn-ghost btn-sm" href="videos.html">返回视频拆解</a></p>'
    );
  }

  /* ---------- book modal ---------- */
  function openBookModal(id) {
    var b = (D.BOOKS || []).filter(function (x) { return x.id === id; })[0];
    if (!b) return;
    var toc = (b.toc || []).map(function (item) {
      if (Array.isArray(item)) {
        return '<li class="' + (item[0] === 'part' ? 'toc-part' : '') + '">' + esc(item[1]) + '</li>';
      }
      return '<li>' + esc(item) + '</li>';
    }).join('');
    openModal(
      '<div style="display:flex;gap:20px;flex-wrap:wrap;align-items:flex-start;">' +
        '<img src="' + esc(b.cover) + '" alt="' + esc(b.title) + '" style="width:140px;border-radius:8px;border:1px solid var(--line);" />' +
        '<div style="flex:1;min-width:220px;">' +
          '<span class="pill pill-accent">' + esc(b.layer) + '</span>' +
          '<h2 style="margin-top:8px;">' + esc(b.title) + '</h2>' +
          (b.sub ? '<p>' + esc(b.sub) + '</p>' : '') +
          '<div class="modal-sub">' + esc(b.meta || '') + '</div>' +
          '<p style="margin-top:10px;">' + esc(b.desc || '') + '</p>' +
        '</div>' +
      '</div>' +
      '<h3 style="font-size:17px;margin:18px 0 6px;">完整目录</h3>' +
      '<ul class="toc-list">' + toc + '</ul>' +
      '<p style="margin-top:16px;"><a class="btn btn-ghost btn-sm" href="books.html">返回体系著作</a></p>'
    );
  }

  /* ---------- course modal ---------- */
  var COURSE_FIT = {
    '企业内训': '企业业务负责人、部门骨干与一线员工；想用 AI 改善真实业务流的团队。',
    '一号位/老板': '创始人、董事长、总经理与核心高管；先统一认知与优先级。',
    '青少年培训': '8–15 岁青少年及家长、合作机构。',
    '专题与通用': '职场人、公开课与专题分享受众。'
  };
  var COURSE_FORMAT = {
    '企业内训': '企业定制内训 / 工作坊，可线上或线下，按行业与人数定制。',
    '一号位/老板': '高管研修课 / 半天战略对齐课 / 老板个人工作台实操。',
    '青少年培训': '实战营 / 项目制课程 / 合作机构课程。',
    '专题与通用': '主题分享、公开课或专题工作坊。'
  };
  function openCourseModal(id) {
    var c = (D.COURSES || []).filter(function (x) { return x.id === id; })[0];
    if (!c) return;
    openModal(
      '<div class="tag-row"><span class="pill">' + esc(c.cat) + '</span><span class="pill pill-accent">课程详情</span></div>' +
      '<h2>' + esc(c.title) + '</h2>' +
      '<div class="modal-sub">' + esc(c.meta || '') + '</div>' +
      '<p style="margin-top:12px;">' + esc(c.desc) + '</p>' +
      '<dl class="spec-grid">' +
        '<div class="spec-box"><dt>适合谁</dt><dd>' + esc(COURSE_FIT[c.cat] || '按企业需求诊断。') + '</dd></div>' +
        '<div class="spec-box"><dt>交付形式</dt><dd>' + esc(COURSE_FORMAT[c.cat] || '按需求定制。') + '</dd></div>' +
        '<div class="spec-box"><dt>时长 / 规模</dt><dd>' + esc(c.meta || '诊断后写入方案') + '</dd></div>' +
        '<div class="spec-box"><dt>下一步</dt><dd>先做 30 分钟诊断，再确定课表、人数与报价。</dd></div>' +
      '</dl>' +
      '<p style="margin-top:16px;"><a class="btn btn-accent btn-sm" href="booking.html">预约 30 分钟诊断</a> <a class="btn btn-ghost btn-sm" href="courses.html">返回全部课程</a></p>'
    );
  }

  /* ---------- skill modal & buy modal ---------- */
  function openSkillModal(id) {
    var s = (D.SKILLS || []).filter(function (x) { return x.id === id; })[0];
    if (!s) return;
    openModal(
      '<span class="pill pill-accent">' + esc(s.cat) + '</span>' +
      '<h2>' + esc(s.title) + '</h2>' +
      '<div class="modal-sub">' + esc(s.slug) + ' · ' + s.files + ' 个文件 · ' + esc(s.size) + ' · 单品 ¥' + s.price + '</div>' +
      '<p style="margin-top:14px;">' + esc(s.desc) + '</p>' +
      '<div class="callout"><p>点下面的购买按钮，扫码加微信并备注「购买 ' + esc(s.title) + '」。付款后发送 <code>' + esc(s.slug) + '.zip</code> 安装包；解压后按 README 放进支持 <code>SKILL.md</code> 的工具技能目录。</p></div>' +
      '<p style="margin-top:14px;"><button class="btn btn-accent" type="button" data-buy="' + esc(s.slug) + '" data-btitle="' + esc(s.title) + '" data-bprice="' + s.price + '">微信购买 ¥' + s.price + '</button> ' +
      '<button class="btn btn-ghost" type="button" data-buy="all-bundle" data-btitle="全套 10 个原创 Skill 打包" data-bprice="399">全套打包 ¥399（省 ¥591）</button></p>'
    );
  }

  function wechatBuyModal(slug, title, priceYuan) {
    var isCustom = priceYuan === '定制';
    var priceLabel = isCustom ? '按需求定制报价' : '¥' + priceYuan;
    var remark = isCustom ? '你好陈老师，我想咨询企业专属 Skill 定制' :
      (slug === 'all-bundle' ? '你好陈老师，我想购买全套 10 个 Skill（¥399）' : '你好陈老师，我想购买 Skill：' + title + '（¥' + priceYuan + '）');
    openModal(
      '<span class="pill pill-accent">' + esc(priceLabel) + '</span>' +
      '<h2>扫码加微信 · 私信购买</h2>' +
      '<div class="modal-sub">' + esc(title) + '</div>' +
      '<div style="display:flex;gap:20px;align-items:center;flex-wrap:wrap;margin-top:16px;">' +
        '<div style="width:184px;text-align:center;background:#fff;border:1px solid var(--line);border-radius:12px;padding:12px;flex:0 0 auto;margin:0 auto;">' +
          '<img src="assets/brand/wechat-qr.png" alt="陈菜根微信二维码" style="width:158px;height:158px;object-fit:contain;display:block;margin:0 auto;border-radius:8px;" />' +
          '<div style="margin-top:8px;font-size:12px;color:#6b6860;">微信号：<strong>sagecode</strong><br>微信扫一扫添加好友</div>' +
        '</div>' +
        '<div style="flex:1;min-width:220px;display:flex;flex-direction:column;gap:10px;">' +
          '<div style="font-size:13.5px;line-height:1.65;"><strong>购买步骤：</strong><br>1. 微信扫码，或搜 <strong>sagecode</strong> 加好友<br>2. 发送下面这段备注信息<br>3. 确认后通过微信发送安装包</div>' +
          '<div class="buy-remark">' + esc(remark) + '</div>' +
          '<div style="display:flex;gap:8px;flex-wrap:wrap;">' +
            '<button class="btn btn-accent btn-sm" type="button" data-copy="' + esc(remark) + '">复制加好友备注</button>' +
            '<button class="btn btn-ghost btn-sm" type="button" data-copy="sagecode">复制微信号</button>' +
            '<button class="btn btn-ghost btn-sm" type="button" data-copy="328608137@qq.com">复制邮箱</button>' +
          '</div>' +
          '<div class="source">企业内训客户可免费获赠全套 10 个 Skill。</div>' +
        '</div>' +
      '</div>'
    );
  }

  /* ---------- global click delegation ---------- */
  document.addEventListener('click', function (e) {
    var copy = e.target.closest('[data-copy]');
    if (copy) { copyText(copy.dataset.copy, '已复制：' + copy.dataset.copy); return; }
    var skillBtn = e.target.closest('[data-skill]');
    if (skillBtn) { openSkillModal(skillBtn.dataset.skill); return; }
    var buy = e.target.closest('[data-buy]');
    if (buy) { wechatBuyModal(buy.dataset.buy, buy.dataset.btitle, buy.dataset.bprice); return; }
  });

  /* ---------- hash deep links to modals ---------- */
  function handleHash() {
    var h = location.hash.replace(/^#/, '');
    try { h = decodeURIComponent(h); } catch (e) {}
    if (h.indexOf('article-') === 0) openArticleModal(h.slice(8));
    else if (h.indexOf('video-') === 0) openVideoModal(h.slice(6));
    else if (h.indexOf('book-') === 0) openBookModal(h.slice(5));
    else if (h.indexOf('course-') === 0) openCourseModal(h.slice(7));
    else if (h.indexOf('skill-') === 0) openSkillModal(h.slice(6));
  }
  window.addEventListener('hashchange', handleHash);
  handleHash();

  /* ---------- quadrants (about page) ---------- */
  var quadGrid = document.getElementById('quadGrid');
  if (quadGrid && D.QUADRANTS) {
    var qCur = 'eff';
    function renderQuads() {
      quadGrid.innerHTML = D.QUADRANTS.map(function (q) {
        return '<button type="button" class="quad-cell' + (q.dark ? ' dark' : '') + (q.key === qCur ? ' active' : '') + '" data-q="' + q.key + '">' +
          '<div class="quad-badge"><span class="quad-char">' + esc(q.ch) + '</span>' + esc(q.name) + '</div>' +
          '<div class="quad-axis">' + esc(q.axis) + '</div>' +
          '<div class="quad-rule">' + esc(q.rule) + '</div>' +
        '</button>';
      }).join('');
      var cur = D.QUADRANTS.filter(function (x) { return x.key === qCur; })[0] || D.QUADRANTS[0];
      var detail = document.getElementById('quadDetail');
      if (detail) detail.innerHTML = '<strong>' + esc(cur.ch) + ' · ' + esc(cur.name) + '：</strong>' + esc(cur.detail);
    }
    quadGrid.addEventListener('click', function (e) {
      var b = e.target.closest('.quad-cell');
      if (b) { qCur = b.dataset.q; renderQuads(); }
    });
    renderQuads();
  }

  /* ---------- booking form ---------- */
  var bf = document.getElementById('bookingForm');
  if (bf) {
    var outText = document.getElementById('bookingText');
    var result = document.getElementById('bookingResult');
    var mailto = document.getElementById('bookingMailto');
    var makeMessage = function () {
      var fd = new FormData(bf);
      var lines = [
        '【AI 诊断预约】',
        '称呼/公司：' + (fd.get('who') || '未填'),
        '行业：' + (fd.get('industry') || ''),
        '企业人数：' + (fd.get('size') || ''),
        '所在城市：' + (fd.get('city') || ''),
        '最想解决的问题：' + (fd.get('problem') || ''),
        '希望启动时间：' + (fd.get('when') || ''),
        '联系方式：' + (fd.get('contact') || ''),
        '',
        '来自 caigenai.cn 预约页'
      ];
      return lines.join('\n');
    };
    bf.addEventListener('submit', function (e) {
      e.preventDefault();
      if (typeof bf.reportValidity === 'function' && !bf.reportValidity()) return;
      var text = makeMessage();
      outText.textContent = text;
      result.classList.add('show');
      var subject = '【AI 诊断预约】' + (new FormData(bf).get('who') || '');
      if (mailto) mailto.href = 'mailto:328608137@qq.com?subject=' + encodeURIComponent(subject) + '&body=' + encodeURIComponent(text);
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { showToast('预约信息已复制，请发给微信 sagecode'); }).catch(function () {});
      }
      result.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    });
    var btnCopyBooking = document.getElementById('btnCopyBooking');
    if (btnCopyBooking) btnCopyBooking.addEventListener('click', function () { copyText(outText.textContent, '已复制预约信息，请发给微信 sagecode'); });
  }

  /* ---------- weibo field notes ---------- */
  var weiboGrid = document.getElementById('weiboGrid');
  if (weiboGrid) {
    var wbData = [];
    var wb = { topic: 'all', q: '', sort: 'date', showAll: false };
    var params = new URLSearchParams(location.search);
    wb.q = params.get('q') || '';
    var wbInput = document.getElementById('weiboSearch');
    if (wbInput) wbInput.value = wb.q;
    var wbCount = document.getElementById('wbCount');
    var wbToggle = document.getElementById('btnWbToggle');
    var wbSortBtn = document.getElementById('wbSortBtn');

    function renderWeibo() {
      var list = wbData.slice();
      if (wb.topic !== 'all') list = list.filter(function (w) { return w.topic === wb.topic; });
      if (wb.q.trim()) {
        var q = wb.q.trim().toLowerCase();
        list = list.filter(function (w) { return ((w.text || '') + ' ' + (w.topic || '')).toLowerCase().indexOf(q) !== -1; });
      }
      if (wb.sort === 'reads') list.sort(function (a, b) { return (b.reads || 0) - (a.reads || 0); });
      else list.sort(function (a, b) { return String(b.date || '').localeCompare(String(a.date || '')); });
      if (wbCount) wbCount.textContent = list.length + ' 条实测';
      var shown = wb.showAll ? list : list.slice(0, 20);
      weiboGrid.innerHTML = shown.map(function (w) {
        return '<article class="wb-card">' +
          '<div class="wb-head"><span class="pill">' + esc(w.topic || 'AI') + '</span><span>' + esc(w.date) + ' ' + esc(w.time || '') + '</span></div>' +
          '<div class="wb-text">' + esc(w.text || '') + '</div>' +
          '<div class="wb-foot"><span>' + esc(w.form || '') + '</span><span>阅读 ' + (w.reads || 0) + ' · 赞 ' + (w.likes || 0) + '</span></div>' +
          (w.url ? '<div style="font-size:12px;"><a href="' + esc(w.url) + '" target="_blank" rel="noopener">微博原文 ↗</a></div>' : '') +
        '</article>';
      }).join('') || '<p class="muted">没有匹配的实测记录。换个关键词试试。</p>';
      if (wbToggle) {
        wbToggle.style.display = list.length > 20 ? 'inline-flex' : 'none';
        wbToggle.textContent = wb.showAll ? '收起（当前显示全部 ' + list.length + ' 条）' : '展开全部 ' + list.length + ' 条';
      }
    }

    fetch('assets/weibo_ai.json?v=' + Math.floor(Date.now() / 600000), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('weibo fetch'); return r.json(); })
      .then(function (data) { if (!Array.isArray(data)) throw new Error('weibo data'); wbData = data; renderWeibo(); })
      .catch(function () {
        if (wbCount) wbCount.textContent = '实测暂未加载';
        weiboGrid.innerHTML = '<p class="muted">一线实测数据暂时没加载出来。可以直接访问微博 <a href="https://weibo.com/u/1084081575" target="_blank" rel="noopener">@有数Agent ↗</a>。</p>';
      });

    if (wbInput) wbInput.addEventListener('input', function () { wb.q = wbInput.value; wb.showAll = false; renderWeibo(); });
    if (wbSortBtn) wbSortBtn.addEventListener('click', function () {
      wb.sort = wb.sort === 'date' ? 'reads' : 'date';
      wbSortBtn.textContent = wb.sort === 'date' ? '按时间最新 ↓' : '按阅读量最高 ↓';
      renderWeibo();
    });
    if (wbToggle) wbToggle.addEventListener('click', function () { wb.showAll = !wb.showAll; renderWeibo(); });
    $$('#weiboFilters [data-wtopic]').forEach(function (b) {
      b.addEventListener('click', function () {
        wb.topic = b.dataset.wtopic;
        wb.showAll = false;
        $$('#weiboFilters .chip').forEach(function (c) { c.classList.toggle('active', c === b); });
        renderWeibo();
      });
    });
  }
})();
