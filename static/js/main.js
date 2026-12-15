(function () {
  // 스크롤하면 부드럽게 나타나기
  var rv = document.querySelectorAll('.rv');
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (es) { es.forEach(function (x) { if (x.isIntersecting) { x.target.classList.add('in'); io.unobserve(x.target); } }); }, { rootMargin: '0px 0px -60px 0px' });
    rv.forEach(function (el) { io.observe(el); });
  } else { rv.forEach(function (el) { el.classList.add('in'); }); }
  // 메인 사진 슬라이드
  var slides = document.querySelectorAll('.sl'), texts = document.querySelectorAll('.ht'),
      dots = document.querySelectorAll('.dots button'), cap = document.querySelector('.cap'), cur = 0, timer;
  function go(n) {
    if (!slides.length) return;
    [slides, texts, dots].forEach(function (l) { if (l[cur]) l[cur].classList.remove('on'); });
    cur = n;
    [slides, texts, dots].forEach(function (l) { if (l[cur]) l[cur].classList.add('on'); });
    if (cap) cap.textContent = slides[cur].dataset.cap + ' · ' + (cur + 1) + ' / ' + slides.length;
  }
  function auto() { clearInterval(timer); timer = setInterval(function () { go((cur + 1) % slides.length); }, 6000); }
  dots.forEach(function (d, i) { d.addEventListener('click', function () { go(i); auto(); }); });
  if (slides.length) { go(0); auto(); }

  // 모바일 메뉴
  var mb = document.querySelector('.menu-btn'), pills = document.querySelector('.pills');
  if (mb) mb.addEventListener('click', function () { pills.classList.toggle('open'); });

  // 데이터 (빌드 때 넣어 둔 글 목록)
  var dataEl = document.getElementById('posts-data');
  var posts = dataEl ? JSON.parse(dataEl.textContent) : [];
  var rEl = document.getElementById('region-data');
  var regions = rEl ? JSON.parse(rEl.textContent) : {};
  var wEl = document.getElementById('weather-data');
  var wx = wEl ? JSON.parse(wEl.textContent) : {};
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function rowHTML(p) {
    return '<a class="row" href="' + esc(p.url) + '"><span class="c" style="color:' + esc(p.color) + '">' + esc(p.cat) + '</span><span class="t">' + esc(p.title) + '</span><span class="d">' + esc(p.when) + '</span></a>';
  }

  // 카테고리 탭
  var tabs = document.querySelectorAll('[data-cat]'), feat = document.getElementById('feat'), list = document.getElementById('list'), lh = document.getElementById('listname');
  function showCat(slug) {
    tabs.forEach(function (t) { t.classList.toggle('on', t.dataset.cat === slug); });
    var L = slug === 'all' ? posts : posts.filter(function (p) { return p.slug === slug; });
    if (!L.length) return;
    var f = L[0];
    feat.href = f.url;
    feat.innerHTML = '<img src="' + esc(f.image) + '" alt=""><div><span class="cat" style="color:' + esc(f.color) + '">' + esc(f.cat) + '</span><b>' + esc(f.title) + '</b><p>' + esc(f.summary) + '</p><span class="small">' + esc(f.region) + ' · ' + esc(f.when) + '</span></div>';
    list.innerHTML = L.slice(1, 7).map(rowHTML).join('');
    lh.textContent = (slug === 'all' ? '전체' : f.cat) + ' 목록';
    var more = document.getElementById('more'); if (more) more.href = slug === 'all' ? '/category/' : '/category/' + slug + '/';
  }
  tabs.forEach(function (t) { t.addEventListener('click', function (e) { if (t.tagName === 'A') { e.preventDefault(); document.getElementById('news').scrollIntoView(); } showCat(t.dataset.cat); }); });
  if (feat) showCat('all');

  // 지역 고르기
  var rchips = document.querySelectorAll('[data-region]'), rlist = document.getElementById('rlist'), rname = document.getElementById('rname');
  function showRegion(r) {
    rchips.forEach(function (c) { c.classList.toggle('on', c.dataset.region === r); });
    try { localStorage.setItem('119region', r); } catch (e) {}
    if (rname) rname.textContent = r;
    var rn2 = document.getElementById('rname2'); if (rn2) rn2.textContent = r;
    var info = regions[r], panel = document.getElementById('rpanel'), w = wx[r];
    var wline = w ? '<div class="rw"><span>' + esc(r) + ' 지금</span><b>' + Math.round(w.t) + '°</b><span>' + esc(w.pty || '강수 없음') + (w.rain ? ' · ' + w.rain + 'mm' : '') + ' · 바람 ' + w.wind + 'm/s</span>' + (w.t <= 0 && !w.pty ? '<span style="color:#1d5fa8;font-weight:700">결빙 주의</span>' : '') + '</div>' : '';
    if (panel) {
      if (info) {
        panel.innerHTML = wline + '<div class="rp"><a class="rp-map" href="/region/' + esc(info.slug) + '/"><img src="' + esc(info.map) + '" alt="' + esc(info.title) + ' 권역도"></a><div class="rp-info"><span class="eyebrow">' + esc(r) + ' 프로모션</span><b class="rp-head">' + esc(info.promo_head) + '</b>' + (info.examples && info.examples.length ? '<div class="rp-ex"><b>프로모션 예시</b>' + info.examples.map(function (x) { return '<span>' + esc(x[0]) + '</span><em>' + esc(x[1]) + '</em>'; }).join('') + '</div>' : '') + '<ul>' +
          info.promo.map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('') + '</ul><p class="small" style="margin:0">근무지역: ' + esc(info.dongs.join(' · ')) + '</p>' +
          '<div class="rp-call">' + (info.phones || []).map(function (p) { return '<a class="btn main" href="tel:' + esc(p.replace(/-/g, '')) + '">' + esc(p) + '</a>'; }).join('') + '</div>' +
          '<a class="btn line" style="color:var(--mint-d);border-color:var(--mint-d)" href="/region/' + esc(info.slug) + '/">권역도·모집 안내 자세히 보기</a></div></div>';
      } else {
        panel.innerHTML = wline + '<div class="rp-wait"><b>' + esc(r) + '</b> 권역도와 프로모션은 준비 중이에요. 이 지역 날씨·도로·안전 소식은 아래에서 볼 수 있어요.</div>';
      }
    }
    var L = posts.filter(function (p) { return p.region === r || p.region === '전체'; }).slice(0, 6);
    rlist.innerHTML = L.length ? L.map(rowHTML).join('') : '<p class="small" style="padding:16px 0">아직 이 지역 소식이 없어요.</p>';
  }
  rchips.forEach(function (c) { c.addEventListener('click', function () { showRegion(c.dataset.region); }); });
  if (rlist) { var saved = '파주A'; try { saved = localStorage.getItem('119region') || '파주A'; } catch (e) {} showRegion(saved); }

  // 유튜브: 누르면 그 자리에서 재생
  document.querySelectorAll('[data-yt]').forEach(function (b) {
    b.addEventListener('click', function () {
      var big = document.querySelector('.vbig');
      big.innerHTML = '<iframe src="https://www.youtube-nocookie.com/embed/' + encodeURIComponent(b.dataset.yt) + '?autoplay=1" title="배달실험실 영상" allow="autoplay; encrypted-media; picture-in-picture" allowfullscreen></iframe>';
      big.scrollIntoView({ block: 'center' });
    });
  });
})();
