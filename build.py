#!/usr/bin/env python3
"""119라이더스 소식 홈페이지 생성기.

content/ 폴더의 설정(config.json)과 글(posts/*.json)을 읽어
site/ 폴더에 완성된 홈페이지를 만듭니다. 외부 패키지 없이 파이썬만으로 동작해요.

    python3 build.py
"""
import html, json, shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "site"
C = json.loads((ROOT / "content/config.json").read_text(encoding="utf-8"))
CATS = {c["slug"]: c for c in C["categories"]}
try:
    W = json.loads((ROOT / "content/weather.json").read_text(encoding="utf-8"))
except Exception:
    W = {}
e = html.escape


def load_posts():
    posts = []
    for f in sorted((ROOT / "content/posts").glob("*.json")):
        p = json.loads(f.read_text(encoding="utf-8"))
        if p.get("category") not in CATS:
            continue
        p["dt"] = datetime.fromisoformat(p["date"])
        p["url"] = f"/news/{p['id']}/"
        posts.append(p)
    posts.sort(key=lambda p: p["dt"], reverse=True)
    return posts


def when(dt):
    today = datetime.now().date()
    d = (today - dt.date()).days
    day = "오늘" if d == 0 else "어제" if d == 1 else dt.strftime("%m.%d")
    return f"{day} {dt:%H:%M}"


def head(title, desc, path, image="/img/og.jpg", noindex=False):
    url = C["site_url"].rstrip("/") + path
    v = []
    if C.get("naver_site_verification"):
        v.append(f'<meta name="naver-site-verification" content="{e(C["naver_site_verification"])}">')
    if C.get("google_site_verification"):
        v.append(f'<meta name="google-site-verification" content="{e(C["google_site_verification"])}">')
    if noindex or C.get("preview"):
        v.append('<meta name="robots" content="noindex">')
    return f"""<!DOCTYPE html>
<html lang="ko"><head>
<script>document.documentElement.className="js"</script>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(url)}">
<meta property="og:type" content="website"><meta property="og:site_name" content="{e(C['site_name'])}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(url)}"><meta property="og:image" content="{e(C['site_url'].rstrip('/') + image)}">
{''.join(v)}
<link rel="icon" href="/img/favicon.png">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Black+Han+Sans&family=Noto+Sans+KR:wght@300;400;500;700;900&display=swap">
<link rel="stylesheet" href="/css/style.css">
</head><body>
{'<div class="preview">오픈 준비 중인 홈페이지예요. 지금 보이는 소식은 화면 확인용 예시예요.</div>' if C.get('preview') else ''}"""


def topbar():
    return f'<div class="topbar"><a href="/category/notice/">공지사항</a><span>|</span><a href="{e(C["apply_url"])}">라이더 지원</a><span>|</span><a href="/#region">권역도</a><span>|</span><a href="/#join">오시는 길</a></div>'


def nav(solid=False):
    return topbar() + nav_only(solid)


def nav_only(solid=False):
    cats = "".join(f'<a href="/category/{c["slug"]}/" data-cat="{c["slug"]}">{e(c["name"])}</a>' for c in C["categories"])
    groups = "".join(f'<a href="/region/{r["slug"]}/">{e(n)} 권역도·프로모션</a>' for n, r in C.get("region_info", {}).items()) + "".join(f'<a href="/#region">{e(g["name"])}</a>' for g in C["region_groups"])
    return f"""<nav class="nav{' solid' if solid else ''}">
<a class="brand" href="/"><img src="/img/logo_red.png" alt="119라이더스 로고"><span><b>119라이더스</b><small>Riders &amp; Garage · 파주A</small></span></a>
<div class="pills">
<div class="pill"><a href="/#about">119 소개</a><div class="drop"><a href="/#about">지사 소개</a><a href="/#about">정산·혜택</a><a href="/#garage">라운지·개러지</a><a href="/#join">오시는 길</a></div></div>
<div class="pill"><a href="/category/">오늘의 소식</a><div class="drop">{cats}</div></div>
<div class="pill"><a href="/#video">영상</a><div class="drop"><a href="/#video">배달실험실 최신 영상</a><a href="{e(C['youtube_channel'])}">유튜브 채널 바로가기</a></div></div>
<div class="pill"><a href="/#region">지역별</a><div class="drop">{groups}</div></div>
<div class="pill"><a href="/category/notice/">공지·프로모션</a></div>
<div class="pill"><a href="/category/items/">라이더 필수템</a></div>
</div>
<a class="btn main" href="{e(C['apply_url'])}">라이더 지원하기</a>
<button class="menu-btn" aria-label="메뉴 열기">☰</button>
</nav>"""


def footer():
    return f"""<footer><div class="wrap cols">
<div><img class="logo" src="/img/logo_red.png" alt="119라이더스 로고"><b style="font:400 20px 'Black Han Sans';color:#fff">119라이더스</b><br>배민플러스 파주A 지사 외 17개 권역<br>대표 {e(C['owner'])} · 사업자번호 {e(C['biz_no'])}<br>문의 {e(C['phone'])}</div>
<div><b>소식</b><br><a href="/category/baemin/">배민플러스</a><br><a href="/category/coupang/">쿠팡이츠플러스</a><br><a href="/category/safety/">안전 뉴스</a></div>
<div><b>지사</b><br><a href="/#about">지사 소개</a><br><a href="/#region">권역도</a><br><a href="{e(C['apply_url'])}">라이더 지원</a></div>
<div><b>안내</b><br>기사는 출처를 표시하고 원문으로 연결해요.<br>일부 글에는 쿠팡파트너스 링크가 포함되며, 이에 따른 수수료를 받을 수 있어요.</div>
</div></footer>
<a class="float" href="{e(C['apply_url'])}">라이더 지원 문의</a>
<script src="/js/main.js"></script>
</body></html>"""


ICON = {
    "카톡문의": "M21 11.5a8.4 8.4 0 0 1-12.5 7.4L3 21l2.1-5.5A8.4 8.4 0 1 1 21 11.5z",
    "라이더지원": "M16 21v-2a4 4 0 0 0-8 0v2M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z",
    "정산문의": "M3 6h18v12H3zM3 10h18",
    "영상": "M3 7h18v10H3zM10 9.5l5 2.5-5 2.5z",
    "권역도": "M9 4 3 6v14l6-2 6 2 6-2V4l-6 2-6-2zM9 4v14M15 6v14",
    "오시는길": "M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11zM12 12a2 2 0 1 0 0-4 2 2 0 0 0 0 4z",
}


def side():
    links = {"카톡문의": C["kakao_url"], "라이더지원": C["apply_url"], "정산문의": "/#about", "영상": "/#video", "권역도": "/#region", "오시는길": "/#join"}
    return '<div class="side">' + "".join(
        f'<a href="{e(h)}"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#0f8a73" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="{ICON[t]}"/></svg>{t}</a>'
        for t, h in links.items()) + "</div>"


def wcard(name, w):
    alert = ""
    if w.get("pty") in ("눈", "비/눈", "눈날림", "빗방울·눈날림"):
        alert = '<em class="wa snow">눈 주의</em>'
    elif w.get("pty"):
        alert = '<em class="wa rain">비 주의</em>'
    elif w.get("t", 9) <= 0:
        alert = '<em class="wa ice">결빙 주의</em>'
    cond = w.get("pty") or "강수 없음"
    rain = f" · {w['rain']:g}mm" if w.get("rain") else ""
    return f'<div class="wc"><b>{e(name)}</b><span class="wt">{w["t"]:.0f}°</span><span class="wd">{e(cond)}{rain}<i> · 바람 {w.get("wind", 0):g}m/s</i></span>{alert}</div>'


def weather_section():
    if not W.get("cities"):
        return ""
    mine = [("파주A", W["regions"].get("파주A")), ("송파B", W["regions"].get("송파B"))]
    mine = "".join(wcard(n + " 권역", w) for n, w in mine if w)
    cities = "".join(wcard(c["name"], c) for c in W["cities"])
    return f"""<section class="weather" id="weather"><div class="wrap">
<div class="whead"><div><span class="eyebrow">실시간 날씨 · 매시간 업데이트</span><h2 class="h2">지금 전국 날씨</h2></div>
<span class="small">{e(W.get('updated', ''))} · 출처: {e(W.get('source', '기상청'))}</span></div>
<div class="wgrid mine">{mine}</div>
<div class="wgrid">{cities}</div>
</div></section>"""


def index(posts):
    S = [
        ("store.jpg", "119라이더스 매장", "배민플러스 · 쿠팡이츠플러스", "오늘도 안전 배달,", "119라이더스가 함께해요", "날씨·결빙·단가·안전 소식을 아침 9시부터 밤 10시까지 자동으로 모아 드려요.", ("오늘의 소식", "#news"), ("내 지역 고르기", "#region")),
        ("garage.jpg", "정비 개러지", "Riders & Garage", "쉬고, 고치고,", "다시 달리는 곳", "라운지와 정비 개러지가 라이더의 하루를 받쳐 줍니다.", ("라운지·개러지", "#garage"), ("오시는 길", "#join")),
        ("lounge.jpg", "라이더 라운지", "파주A 프로모션", "151콜부터", "건당 2,000원 무제한", "일정산·주정산 선택, 일정산 수수료 없음. 조건은 단순하게.", ("혜택 보기", "#about"), ("라이더 지원하기", "#join")),
        ("loft.jpg", "라운지 2층", "18개 권역 라이더 소식", "내 권역 소식만", "골라서 확인하세요", "파주A부터 강남·마포·종로까지, 지역별 날씨와 도로 통제를 먼저 보여 드려요.", ("권역 고르기", "#region"), ("안전 뉴스", "#news")),
    ]
    slides = "".join(f'<div class="sl" data-cap="{e(s[1])}"><img src="/img/{s[0]}" alt="{e(s[1])}"{" fetchpriority=\"high\"" if i == 0 else " loading=\"lazy\""}></div>' for i, s in enumerate(S))
    texts = "".join(
        f'<div class="ht"><span class="badge">{e(s[2])}</span><{"h1" if i == 0 else "h2"}>{e(s[3])}<br><span>{e(s[4])}</span></{"h1" if i == 0 else "h2"}><p>{e(s[5])}</p>'
        f'<div class="hrow"><a class="btn main" href="{s[6][1]}">{e(s[6][0])}</a><a class="btn line" href="{s[7][1]}">{e(s[7][0])}</a></div></div>' for i, s in enumerate(S))
    dots = "".join(f'<button aria-label="{e(s[1])}"></button>' for s in S)
    counts = {c: sum(p["category"] == c for p in posts) for c in CATS}
    tabs = f'<button class="chip on" data-cat="all">전체<span>{len(posts)}</span></button>' + "".join(
        f'<button class="chip" data-cat="{s}">{e(c["name"])}<span>{counts[s]}</span></button>' for s, c in CATS.items())
    data = [{"url": p["url"], "slug": p["category"], "cat": CATS[p["category"]]["name"], "color": CATS[p["category"]]["color"],
             "title": p["title"], "summary": p["summary"], "image": p["image"], "region": p["region"], "when": when(p["dt"])} for p in posts[:120]]
    V = C["videos"]
    big = V[0]
    vids = "".join(
        f'<button class="vs lift" data-yt="{e(v["id"])}"><span class="th"><img src="https://i.ytimg.com/vi/{e(v["id"])}/mqdefault.jpg" alt="" loading="lazy"></span><span><b>{e(v["title"])}</b><span>배달실험실</span></span></button>'
        for v in V[1:4])
    groups = "".join(
        f'<div><b style="font-size:15px;color:#4a5b57">{e(g["name"])}</b><div class="chips">' + "".join(f'<button class="chip" data-region="{e(r)}">{e(r)}</button>' for r in g["regions"]) + "</div></div>"
        for g in C["region_groups"])
    items = "".join(
        f'<a class="item lift" href="{e(it["url"] or "/category/items/")}"{" rel=\"sponsored nofollow\"" if it["url"] else ""}><div class="ph" style="background:{e(it["bg"])}">{e(it["tag"])}</div><div><h3>{e(it["name"])}</h3><p>{e(it["desc"])}</p></div></a>'
        for it in C["items"])
    perks = [("01", "일정산·주정산 선택", "원하는 방식으로 받으세요. 일정산 수수료는 받지 않아요."),
             ("02", "151콜부터 건당 2,000원", "주간 151콜부터 무제한으로 붙어요. 조건은 콜 수 하나뿐이에요."),
             ("03", "세금 신고까지 깔끔하게", "100% 원천징수 신고, PG사 없이 투명하게 정산해요."),
             ("04", "권역 외 콜 무한 거절", "탄현·덕이·교하·금촌 등 권역 밖 콜은 부담 없이 거절하세요.")]
    return head(C["site_title"], C["site_description"], "/") + topbar() + f"""
<header class="hero" id="top">{nav_only()}{slides}
<div class="hero-txt">{texts}</div>
<div class="dots">{dots}</div><div class="cap"></div>
</header>
<div class="notice"><span class="tag">공지</span><span class="txt">{e(C['notice'])}</span><a href="/category/notice/">더보기 →</a></div>

{weather_section()}

<section id="about"><div class="wrap about">
<div class="rv" style="display:flex;flex-direction:column;gap:22px">
<span class="eyebrow">119라이더스 파주A</span>
<h2 class="h2" style="margin:0">라이더가 먼저인<br>배민플러스 지사</h2>
<p class="quote">"콜은 많이, 조건은 단순하게.<br>정산은 투명하게."</p>
<p style="margin:0;font-size:16px;line-height:1.9;color:var(--sub)">파주 운정 7개동(야당·와동·목동·동패·다율·당하·상지석)을 중심으로 운영하는 배민플러스 협력 지사예요. 하루하루 필요한 소식은 이 홈페이지에서 자동으로 정리해 드려요.</p>
<div class="stats"><div><b>18<small>개</small></b><span>권역 소식</span></div><div><b>151<small>콜~</small></b><span>프로모션 시작</span></div><div><b>2,000<small>원</small></b><span>건당 추가</span></div><div><b>9~22<small>시</small></b><span>소식 업데이트</span></div></div>
</div>
<div class="rv">{''.join(f'<div class="perk lift"><em>{n}</em><div><h3>{e(t)}</h3><p>{e(d)}</p></div></div>' for n, t, d in perks)}</div>
</div></section>

<div class="fx" id="garage" style="background-image:url(/img/garage.jpg)"><div class="wrap">
<span class="eyebrow" style="color:#9ff0dc">Riders &amp; Garage</span>
<h2>쉬고, 고치고,<br><span>다시 달리는 곳</span></h2>
<p>라이더 라운지와 정비 개러지에서 잠깐 쉬어 가세요. 커피 한 잔, 타이어 점검, 동료와의 대화까지.</p>
<div class="glass"><div><h3>라이더 라운지</h3><p>대기 시간에 쉬어 가는 공간. 커피와 충전 자리가 있어요.</p></div><div><h3>정비 개러지</h3><p>타이어·브레이크 점검 등 바이크 관리를 한곳에서.</p></div><div><h3>동료 라이더</h3><p>권역 정보와 꿀팁을 나누는 119 가족이 있어요.</p></div></div>
</div></div>

<section id="news" style="background:#fff"><div class="wrap">
<div class="center rv"><span class="eyebrow">오늘의 소식 · 9시~22시 자동 업데이트</span><h2 class="h2">카테고리별 소식</h2></div>
<div class="tabs">{tabs}</div>
<div class="news"><a class="feat lift" id="feat" href="#"></a>
<div><div class="listhead"><b id="listname" style="font-size:18px">전체 목록</b><a id="more" href="/category/">전체 보기 →</a></div><div id="list"></div></div></div>
</div></section>

<section class="video" id="video"><div class="wrap">
<div class="vhead rv"><div><span class="eyebrow" style="color:#7ee8d0">119 영상 · 배달실험실</span><h2 class="h2">라이더 이야기, 영상으로 보기</h2><p>같은 계열 채널 배달실험실의 영상이에요. 누르면 이 자리에서 바로 재생돼요.</p></div>
<a class="btn yt" href="{e(C['youtube_channel'])}">유튜브 채널 구독하기 →</a></div>
<div class="vg">
<button class="vbig lift" data-yt="{e(big['id'])}"><img src="https://i.ytimg.com/vi/{e(big['id'])}/maxresdefault.jpg" alt=""><span class="play"><svg width="72" height="72" viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="31" fill="rgba(0,0,0,.55)"/><path d="M26 20l18 12-18 12z" fill="#fff"/></svg></span>
<span class="meta"><span class="new">최신 영상</span><b>{e(big['title'])}</b></span></button>
<p class="vcap"><span class="new">최신 영상</span> {e(big['title'])}</p>
{vids}
</div></div></section>

<section class="region" id="region"><div class="wrap">
<div class="rv" style="display:flex;flex-wrap:wrap;align-items:flex-end;justify-content:space-between;gap:12px">
<div><span class="eyebrow">18개 권역</span><h2 class="h2">내 지역 소식 보기</h2></div>
<span style="font-size:15px;color:var(--sub)">선택: <b id="rname" style="color:var(--mint-d)">파주A</b> · 고른 지역은 다음에도 기억해요</span></div>
<div class="rg">{groups}</div>
<div id="rpanel"></div>
<h3 style="margin:28px 0 0;font-size:18px"><span id="rname2">파주A</span> 최근 소식</h3>
<div class="rlist" id="rlist"></div>
</div></section>

<div class="fx" style="background-image:url(/img/lounge.jpg);padding:110px 0"><div class="wrap">
<span class="eyebrow" style="color:#9ff0dc">Safety First</span>
<h2>빨리보다,<br><span>안전하게 끝까지</span></h2>
<p>눈·비·결빙 소식은 가장 먼저 올려 드려요. 오늘 달릴 길을 미리 확인하세요.</p>
</div></div>

<section id="items" style="background:#fff"><div class="wrap">
<div class="center rv"><span class="eyebrow">라이더 필수템</span><h2 class="h2">이번 주 날씨에 맞는 준비물</h2>
<p class="small">이 영역에는 쿠팡파트너스 링크가 포함되며, 이에 따른 수수료를 받을 수 있어요.</p></div>
<div class="items">{items}</div>
</div></section>

<div class="join" id="join"><div class="wrap">
<img src="/img/logo_red.png" alt="119라이더스 로고">
<h2>119라이더스와 함께 달려요</h2>
<p>일정산·주정산 선택 · 일정산 수수료 없음 · 권역 외 무한 거절</p>
<div class="row2"><a class="btn white" href="{e(C['apply_url'])}">라이더 지원하기</a><a class="btn line" href="{e(C['kakao_url'])}">카톡으로 문의하기</a></div>
<p>문의 전화 {' · '.join(f'<a href="tel:{p.replace("-", "")}" style="font-weight:700;color:#fff">{p}</a>' for p in C.get('phones', []))}</p>
</div></div>
{side()}
<script type="application/json" id="region-data">{json.dumps(C.get('region_info', {}), ensure_ascii=False).replace('</', '<\\/')}</script>
<script type="application/json" id="weather-data">{json.dumps(W.get('regions', {}), ensure_ascii=False).replace('</', '<\\/')}</script>
<script type="application/json" id="posts-data">{json.dumps(data, ensure_ascii=False).replace('</', '<\\/')}</script>
""" + footer()


def article(p):
    cat = CATS[p["category"]]
    ad = '<div class="ad">이 포스팅은 쿠팡파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.</div>' if any(x.get("url") for x in p.get("coupang", [])) else ""
    sample = '<div class="sample">화면 확인용 예시 글이에요.</div>' if p.get("sample") else ""
    src = f'<div class="source">출처: {e(p["source_name"])} · <a href="{e(p["source_url"])}" rel="nofollow noopener" target="_blank">원문 보기 →</a></div>' if p.get("source_url") else ""
    buy = ""
    links = [x for x in p.get("coupang", []) if x.get("url")]
    if links:
        buy = '<div class="buy"><b>이 소식과 함께 챙기면 좋은 것</b><br>' + "".join(f'<a class="btn main" href="{e(x["url"])}" rel="sponsored nofollow noopener" target="_blank">{e(x["name"])} 보기</a>' for x in links) + "</div>"
    cap = '<figcaption>AI로 만든 참고 이미지예요 (실제 현장 사진이 아니에요)</figcaption>' if p.get("ai_image") else ""
    if p.get("sections"):
        extra, parts = list(p.get("images", [])), []
        for i, s in enumerate(p["sections"]):
            parts.append(f"<h2>{e(s['h'])}</h2>" + "".join(f"<p>{e(t)}</p>" for t in s["p"]))
            if i in (0, 2) and extra:
                parts.append(f'<figure><img src="{e(extra.pop(0))}" alt="" loading="lazy">{cap}</figure>')
        body = (f'<p class="lead">{e(p["summary"])}</p>' if p.get("summary") else "") + "".join(parts)
    else:
        body = "".join(f"<p>{e(t)}</p>" for t in p.get("body", []))
    return head(f"{p['title']} | {C['site_name']}", p["summary"], p["url"], p["image"], noindex=p.get("sample")) + nav(True) + f"""
<main class="page"><div class="wrap">
<div class="crumb"><a href="/">홈</a> › <a href="/category/{cat['slug']}/">{e(cat['name'])}</a></div>
<article class="article">
<figure class="cov"><img class="cover" src="{e(p['image'])}" alt="">{cap}</figure>
<div class="in">
{ad}
<span class="cat" style="color:{cat['color']}">{e(cat['name'])}</span>
<h1>{e(p['title'])}</h1>
<div class="meta">{e(p['region'])} · {p['dt']:%Y.%m.%d %H:%M}</div>
{sample}
<div class="body">{body}</div>
{src}{buy}
</div></article>
<p class="center" style="margin-top:28px"><a class="btn main" href="/category/{cat['slug']}/">{e(cat['name'])} 소식 더 보기</a></p>
</div></main>""" + footer()


def category(posts, slug=None):
    name = CATS[slug]["name"] if slug else "전체 소식"
    L = [p for p in posts if not slug or p["category"] == slug]
    tabs = f'<a class="chip{" on" if not slug else ""}" href="/category/">전체</a>' + "".join(
        f'<a class="chip{" on" if s == slug else ""}" href="/category/{s}/">{e(c["name"])}</a>' for s, c in CATS.items())
    rows = "".join(
        f'<a class="row" href="{p["url"]}"><span class="c" style="color:{CATS[p["category"]]["color"]}">{e(CATS[p["category"]]["name"])}</span><span class="t">{e(p["title"])}</span><span class="d">{e(when(p["dt"]))}</span></a>'
        for p in L) or '<p class="small">아직 글이 없어요.</p>'
    path = f"/category/{slug}/" if slug else "/category/"
    return head(f"{name} | {C['site_name']}", f"119라이더스 {name} 모음", path) + nav(True) + f"""
<main class="page"><div class="wrap">
<div class="crumb"><a href="/">홈</a> › {e(name)}</div>
<h1 class="h2" style="margin:0 0 8px">{e(name)}</h1>
<div class="tabs" style="justify-content:flex-start">{tabs}</div>
<div style="background:#fff;border-radius:18px;padding:8px 22px">{rows}</div>
</div></main>""" + footer()


def region_page(name, r, posts):
    L = [p for p in posts if p["region"] in (name, "전체")][:10]
    rows = "".join(f'<a class="row" href="{p["url"]}"><span class="c" style="color:{CATS[p["category"]]["color"]}">{e(CATS[p["category"]]["name"])}</span><span class="t">{e(p["title"])}</span><span class="d">{e(when(p["dt"]))}</span></a>' for p in L)
    return head(f"{r['title']} | 배민플러스 기사모집", f"{name} 배달권역({', '.join(r['dongs'])}) 안내와 프로모션: {r['promo_head']}", f"/region/{r['slug']}/", r["map"]) + nav(True) + f"""
<main class="page"><div class="wrap">
<div class="crumb"><a href="/">홈</a> › <a href="/#region">지역별</a> › {e(name)}</div>
<h1 class="h2" style="margin:0 0 20px">{e(r['title'])}</h1>
{region_panel(name, r)}
<h2 style="margin:40px 0 0;font-size:22px">{e(name)} 최근 소식</h2>
<div class="rlist">{rows}</div>
</div></main>""" + footer()


def region_panel(name, r):
    phones = "".join(f'<a class="btn main" href="tel:{p.replace("-", "")}">{e(p)}</a>' for p in r.get("phones", C.get("phones", [])))
    ex = ""
    if r.get("examples"):
        ex = '<div class="rp-ex"><b>프로모션 예시</b>' + "".join(f'<span>{e(a)}</span><em>{e(v)}</em>' for a, v in r["examples"]) + "</div>"
    return f"""<div class="rp">
<a class="rp-map" href="{e(r['map'])}"><img src="{e(r['map'])}" alt="{e(r['title'])} 권역도"></a>
<div class="rp-info">
<span class="eyebrow">{e(name)} 프로모션</span>
<b class="rp-head">{e(r['promo_head'])}</b>
{ex}
<ul>{''.join(f'<li>{e(x)}</li>' for x in r['promo'])}</ul>
<p class="small" style="margin:0">근무지역: {e(' · '.join(r['dongs']))}<br>{e(r.get('work', ''))}<br>{e(r.get('who', ''))}</p>
<div class="rp-call">{phones}</div>
<a class="rp-poster" href="{e(r['poster'])}"><img src="{e(r['poster'])}" alt="{e(name)} 안내 이미지" loading="lazy"><span>{e(name)} 안내 이미지 크게 보기</span></a>
</div></div>"""


def blog_page(p):
    cat = CATS[p["category"]]
    links = [x for x in p.get("coupang", []) if x.get("url")]
    ad = "이 포스팅은 쿠팡파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다." if links else ""
    body = p.get("blog_body") or "\n\n".join(p.get("body", []))
    src = f"\n\n출처: {p['source_name']} {p['source_url']}" if p.get("source_url") else ""
    buy = "".join(f"\n{x['name']}: {x['url']}" for x in links)
    site = C["site_url"].rstrip("/") + p["url"]
    full = (ad + "\n\n" if ad else "") + body + src + ("\n\n함께 챙기면 좋은 것" + buy if buy else "") + f"\n\n119라이더스 소식 홈페이지: {site}"
    title = p.get("blog_title") or p["title"]
    data = json.dumps({"t": title, "b": full}, ensure_ascii=False).replace("</", "<\\/")
    return head(f"블로그 복사용 | {p['title']}", "", f"/blog/{p['id']}/", p["image"], noindex=True) + f"""
<main class="page"><div class="wrap" style="max-width:780px">
<p class="small">사장님 전용 · 네이버 블로그에 붙여넣기 위한 페이지예요 (검색에는 안 나와요)</p>
<h1 class="h2" style="font-size:26px">{e(title)}</h1>
<div class="rp-call" style="margin:16px 0"><button class="btn main" data-copy="t">제목 복사</button><button class="btn main" data-copy="b">본문 전체 복사</button></div>
{"".join(f'<img src="{e(x)}" alt="" style="width:100%;border-radius:14px;margin-bottom:8px">' for x in [p["image"]] + p.get("images", []))}<p class="small">사진은 길게 눌러(또는 오른쪽 클릭) 저장한 뒤 블로그에 올리세요.{" AI로 만든 이미지라 블로그에도 'AI 생성 이미지'라고 적어 주세요." if p.get("ai_image") else ""}</p>
<pre id="blogtext" style="white-space:pre-wrap;font:16px/1.8 'Noto Sans KR',sans-serif;background:#fff;border:1px solid var(--line);border-radius:14px;padding:20px">{e(full)}</pre>
<p id="copied" class="small" style="color:var(--mint-d)"></p>
</div></main>
<script type="application/json" id="blog-data">{data}</script>
<script>(function(){{var d=JSON.parse(document.getElementById('blog-data').textContent),m=document.getElementById('copied');document.querySelectorAll('[data-copy]').forEach(function(b){{b.addEventListener('click',function(){{var t=d[b.dataset.copy];(navigator.clipboard?navigator.clipboard.writeText(t):Promise.reject()).then(function(){{m.textContent='복사했어요! 블로그 글쓰기 화면에 붙여넣으세요.'}},function(){{var r=document.createRange();r.selectNode(document.getElementById('blogtext'));getSelection().removeAllRanges();getSelection().addRange(r);m.textContent='길게 눌러 복사해 주세요.'}})}})}})}})()</script>
</body></html>"""


def kakao_page():
    return head("카카오 연결", "", "/kakao/", noindex=True) + """
<main class="page"><div class="wrap" style="max-width:640px;text-align:center">
<h1 class="h2" style="font-size:26px">카카오 연결 코드</h1>
<p>아래 코드를 복사해서 깃허브 <b>Actions → 카카오 연결 → Run workflow</b> 칸에 붙여넣으세요. 10분 안에 써야 해요.</p>
<pre id="code" style="white-space:pre-wrap;word-break:break-all;background:#fff;border:2px solid #b9e9de;border-radius:14px;padding:18px;font-size:15px">코드가 없어요. 카카오 로그인 주소로 다시 들어와 주세요.</pre>
<button class="btn main" id="cp">코드 복사</button><p id="msg" class="small"></p>
</div></main>
<script>(function(){var c=new URLSearchParams(location.search).get('code');var p=document.getElementById('code');if(c)p.textContent=c;document.getElementById('cp').onclick=function(){if(!c)return;(navigator.clipboard?navigator.clipboard.writeText(c):Promise.reject()).then(function(){document.getElementById('msg').textContent='복사했어요!'},function(){document.getElementById('msg').textContent='코드를 길게 눌러 복사해 주세요.'})}})()</script>
</body></html>"""


def write(path, text):
    f = OUT / path.lstrip("/")
    if path.endswith("/"):
        f = f / "index.html"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ROOT / "static", OUT)
    posts = load_posts()
    write("/", index(posts))
    write("/category/", category(posts))
    for s in CATS:
        write(f"/category/{s}/", category(posts, s))
    for p in posts:
        write(p["url"], article(p))
    for p in posts:
        if not p.get("sample"):
            write(f"/blog/{p['id']}/", blog_page(p))
    write("/kakao/", kakao_page())
    for name, r in C.get("region_info", {}).items():
        write(f"/region/{r['slug']}/", region_page(name, r, posts))
    write("/404.html", head("페이지를 찾을 수 없어요", "", "/404.html", noindex=True) + nav(True) +
          '<main class="page"><div class="wrap center"><h1 class="h2">페이지를 찾을 수 없어요</h1><p><a class="btn main" href="/">홈으로</a></p></div></main>' + footer())
    base = C["site_url"].rstrip("/")
    urls = ["/", "/category/"] + [f"/category/{s}/" for s in CATS] + [f"/region/{r['slug']}/" for r in C.get("region_info", {}).values()] + [p["url"] for p in posts if not p.get("sample")]
    (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
                                     "".join(f"<url><loc>{base}{u}</loc></url>\n" for u in urls) + "</urlset>\n", encoding="utf-8")
    robots = "User-agent: *\nDisallow: /\n" if C.get("preview") else f"User-agent: *\nAllow: /\nDisallow: /blog/\nDisallow: /kakao/\nSitemap: {base}/sitemap.xml\n"
    (OUT / "robots.txt").write_text(robots, encoding="utf-8")
    print(f"완료: 글 {len(posts)}개, site/ 폴더에 만들었어요.")


if __name__ == "__main__":
    main()
