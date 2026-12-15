#!/usr/bin/env python3
"""119라이더스 소식 자동 수집기.

깃허브 액션이 9시~22시(한국 시간)에 매시간 실행해요.
1) 날씨: 매시간 기상청 실시간 날씨(전국·18개 권역) + 하루 한 번 결빙·눈·비 주의 글
2) 뉴스: 구글 뉴스 RSS에서 라이더 관련 기사 제목·요약을 찾고,
   제미나이가 '우리 말로' 짧게 정리 (기사 본문은 가져오지 않음, 출처 링크 표시)
3) 이미지: 제미나이 이미지 모델로 일러스트 생성 (실패하면 기본 사진)
4) 글 파일 저장 → build.py가 홈페이지를 다시 만들고 → 카톡으로 알림

필요한 비밀 값(깃허브 Secrets):
  GEMINI_API_KEY          구글 AI 키 (필수)
  KMA_API_KEY             공공데이터포털 기상청 단기예보 인증키 (날씨용)
  KAKAO_REST_KEY          카카오 REST API 키 (카톡 알림용, 선택)
  KAKAO_CLIENT_SECRET     카카오 Client Secret (켜 둔 경우만)
  KAKAO_REFRESH_TOKEN     카카오 리프레시 토큰 (카톡 알림용, 선택)
  GH_PAT                  카카오 토큰이 바뀔 때 자동 저장용 (선택)
"""
import base64, html, io, json, os, random, re, subprocess, sys, time
import urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))
C = json.loads((ROOT / "content/config.json").read_text(encoding="utf-8"))
A = C["automation"]
CATS = {c["slug"]: c["name"] for c in C["categories"]}
REGIONS = [r for g in C["region_groups"] for r in g["regions"]]
POSTS = ROOT / "content/posts"
SEEN_F = ROOT / "content/seen.json"
IMG_DIR = ROOT / "static/img/posts"
UA = {"User-Agent": "Mozilla/5.0 (119riders-news bot; +https://github.com)"}
FORCE = os.environ.get("FORCE_RUN") == "1"


def log(*a):
    print(*a, flush=True)


def http(url, data=None, headers=None, timeout=40):
    h = dict(UA, **(headers or {}))
    if isinstance(data, dict):
        data = json.dumps(data).encode()
        h.setdefault("Content-Type", "application/json")
    elif isinstance(data, str):
        data = data.encode()
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


# ---------- 상태 ----------
def now():
    return datetime.now(KST)


def load_seen():
    try:
        return set(json.loads(SEEN_F.read_text(encoding="utf-8")))
    except Exception:
        return set()


def save_seen(seen):
    SEEN_F.write_text(json.dumps(sorted(seen)[-3000:], ensure_ascii=False, indent=0), encoding="utf-8")


def todays_auto_posts():
    d = now().strftime("%Y-%m-%d")
    out = []
    for f in POSTS.glob("*.json"):
        try:
            p = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not p.get("sample") and p.get("date", "").startswith(d):
            out.append(p)
    return out


def remove_samples():
    for f in POSTS.glob("*.json"):
        try:
            if json.loads(f.read_text(encoding="utf-8")).get("sample"):
                f.unlink()
        except Exception:
            pass


def save_post(p):
    (POSTS / f"{p['id']}.json").write_text(json.dumps(p, ensure_ascii=False, indent=2), encoding="utf-8")
    log("글 저장:", p["id"], p["title"])


def coupang_for(cat):
    names = A.get("coupang_by_category", {}).get(cat, [])
    items = {i["name"]: i.get("url", "") for i in C.get("items", [])}
    return [{"name": n, "url": items.get(n, "")} for n in names if items.get(n)]


# ---------- 날씨: 기상청 공공데이터 ----------
KMA = "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0"
PTY = {"0": "", "1": "비", "2": "비/눈", "3": "눈", "4": "소나기", "5": "빗방울", "6": "빗방울·눈날림", "7": "눈날림"}


def to_grid(lat, lon):
    """위경도 → 기상청 격자(nx, ny). 기상청 공식 변환식."""
    import math
    RE, GRID, SLAT1, SLAT2, OLON, OLAT, XO, YO = 6371.00877, 5.0, 30.0, 60.0, 126.0, 38.0, 43, 136
    D = math.pi / 180.0
    re = RE / GRID
    s1, s2, ol, oa = SLAT1 * D, SLAT2 * D, OLON * D, OLAT * D
    sn = math.log(math.cos(s1) / math.cos(s2)) / math.log(math.tan(math.pi * 0.25 + s2 * 0.5) / math.tan(math.pi * 0.25 + s1 * 0.5))
    sf = math.tan(math.pi * 0.25 + s1 * 0.5) ** sn * math.cos(s1) / sn
    ro = re * sf / math.tan(math.pi * 0.25 + oa * 0.5) ** sn
    ra = re * sf / math.tan(math.pi * 0.25 + lat * D * 0.5) ** sn
    th = lon * D - ol
    th = (th + 2 * math.pi) if th < -math.pi else (th - 2 * math.pi) if th > math.pi else th
    th *= sn
    return int(ra * math.sin(th) + XO + 0.5), int(ro - ra * math.cos(th) + YO + 0.5)


def kma(op, params):
    key = urllib.parse.unquote(os.environ["KMA_API_KEY"].strip())
    q = urllib.parse.urlencode(dict({"serviceKey": key, "pageNo": 1, "numOfRows": 1000, "dataType": "JSON"}, **params))
    raw = http(f"{KMA}/{op}?{q}", timeout=30)
    try:
        d = json.loads(raw)
    except Exception:
        raise RuntimeError("기상청 응답 오류: " + raw[:200].decode("utf-8", "ignore"))
    hd = d["response"]["header"]
    if hd.get("resultCode") != "00":
        raise RuntimeError(f"기상청 {hd.get('resultCode')} {hd.get('resultMsg')}")
    return d["response"]["body"]["items"]["item"]


def live_base():
    t = now() - timedelta(minutes=45)   # 매시 40분쯤 그 시각 자료가 나와요
    return t.strftime("%Y%m%d"), t.strftime("%H00"), t


def update_live_weather():
    """전국 주요 도시 + 18개 권역 실시간 날씨 → content/weather.json"""
    if not os.environ.get("KMA_API_KEY"):
        log("KMA_API_KEY가 없어 날씨를 건너뛰어요.")
        return
    bd, bt, t = live_base()
    cache, out = {}, {"updated": t.strftime("%m월 %d일 %H시") + " 기준", "source": "기상청 초단기실황", "cities": [], "regions": {}}

    def get(lat, lon):
        g = to_grid(lat, lon)
        if g not in cache:
            try:
                items = kma("getUltraSrtNcst", {"base_date": bd, "base_time": bt, "nx": g[0], "ny": g[1]})
                v = {i["category"]: i["obsrValue"] for i in items}
                temp, rain, pty = float(v.get("T1H", "nan")), float(v.get("RN1", "0") or 0), str(v.get("PTY", "0"))
                cache[g] = {"t": round(temp, 1), "rain": rain, "pty": PTY.get(pty, ""), "wind": float(v.get("WSD", "0") or 0), "hum": v.get("REH", "")}
            except Exception as ex:
                log("날씨 실패", g, ex)
                cache[g] = None
            time.sleep(0.2)
        return cache[g]

    for name, lat, lon in A["weather_cities"]:
        w = get(lat, lon)
        if w:
            out["cities"].append(dict(w, name=name))
    for r, (lat, lon) in A["region_coords"].items():
        w = get(lat, lon)
        if w:
            out["regions"][r] = w
    if out["cities"]:
        (ROOT / "content/weather.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        log(f"실시간 날씨 저장: 도시 {len(out['cities'])}곳, 권역 {len(out['regions'])}곳")


def weather_posts(seen):
    """하루 한 번: 오늘·내일 단기예보로 결빙·눈·비 주의 글"""
    if not os.environ.get("KMA_API_KEY"):
        return []
    out = []
    day = now().strftime("%Y%m%d")
    t = now() if now().hour >= 6 else now() - timedelta(days=1)
    bd, bt = t.strftime("%Y%m%d"), ("0500" if now().hour >= 6 else "2300")
    for wi, (region, pname) in enumerate(A["weather_post_regions"].items()):
        key = f"weather-{day}-{region}"
        if key in seen:
            continue
        lat, lon = A["region_coords"][region]
        nx, ny = to_grid(lat, lon)
        try:
            items = kma("getVilageFcst", {"base_date": bd, "base_time": bt, "nx": nx, "ny": ny})
        except Exception as ex:
            log("예보 실패", region, ex)
            continue
        seen.add(key)
        days = {}
        for it in items:
            dd = days.setdefault(it["fcstDate"], {"tmp": [], "pop": 0, "rain": False, "snow": False})
            c, v = it["category"], it["fcstValue"]
            if c == "TMP":
                dd["tmp"].append(float(v))
            elif c == "POP":
                dd["pop"] = max(dd["pop"], int(float(v)))
            elif c == "SNO" and v not in ("적설없음", "0"):
                dd["snow"] = True
            elif c == "PCP" and v not in ("강수없음", "0"):
                dd["rain"] = True
        lines, warn = [], []
        for label, dt in (("오늘", now()), ("내일", now() + timedelta(days=1))):
            dd = days.get(dt.strftime("%Y%m%d"))
            if not dd or not dd["tmp"]:
                continue
            tmin, tmax = min(dd["tmp"]), max(dd["tmp"])
            lines.append(f"{label}: 최저 {tmin:.0f}° / 최고 {tmax:.0f}°, 강수확률 최대 {dd['pop']}%" + (" · 눈 예보" if dd["snow"] else " · 비 예보" if dd["rain"] else ""))
            if dd["snow"]:
                warn.append(f"{label} 눈")
            elif dd["rain"]:
                warn.append(f"{label} 비")
            if tmin <= -3:
                warn.append(f"{label} 결빙")
        if not warn:
            continue
        flags = []
        for kw in ("눈", "비", "결빙"):
            ds = [w.split()[0] for w in warn if kw in w]
            if ds:
                flags.append(("·".join(dict.fromkeys(ds)) + " " + kw) if len(ds) < 2 else kw)
        head = " · ".join(flags)
        tips = []
        if any("결빙" in w for w in warn):
            tips.append("교량·고가·그늘진 이면도로는 눈에 안 보이는 블랙아이스가 생기기 쉬워요. 출근 콜 시간대에는 평소보다 속도를 줄이고 급제동을 피하세요.")
        if any("눈" in w or "비" in w for w in warn):
            tips.append("젖은 노면에서는 제동거리가 길어져요. 차간 거리를 넉넉히 두고, 맨홀 뚜껑과 차선 도색 위는 특히 조심하세요.")
        out.append({
            "id": f"{day}-w{wi+1}", "date": now().strftime("%Y-%m-%dT%H:%M"),
            "category": "weather", "region": region, "title": f"{pname} {head} 주의",
            "summary": (lines[0] if lines else "") + ". " + tips[0][:60] + "…",
            "body": lines + tips, "image": A["default_images"]["weather"],
            "source_name": "기상청 단기예보", "source_url": "https://www.weather.go.kr/",
            "coupang": coupang_for("weather"), "sample": False,
            "blog_title": f"[{pname}] {head} 주의, 오늘 라이더 운행 체크",
            "blog_body": "\n\n".join([f"{pname} 지역 라이더분들께 기상청 예보를 정리해 드려요."] + lines + tips + ["오늘도 안전 운행하세요. 119라이더스가 함께합니다."]),
        })
    return out


# ---------- 뉴스 후보 ----------
def news_candidates(seen):
    cands = {}
    for q in A["news_queries"]:
        url = "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": f"{q} when:1d", "hl": "ko", "gl": "KR", "ceid": "KR:ko"})
        try:
            root = ET.fromstring(http(url))
        except Exception as ex:
            log("RSS 실패", q, ex)
            continue
        for it in root.iter("item"):
            title = (it.findtext("title") or "").strip()
            link = (it.findtext("link") or "").strip()
            src = it.find("source")
            source = (src.text or "").strip() if src is not None else ""
            if source and title.endswith(" - " + source):
                title = title[: -len(" - " + source)]
            desc = re.sub(r"<[^>]+>", " ", html.unescape(it.findtext("description") or ""))
            desc = re.sub(r"\s+", " ", desc).strip()
            try:
                pub = parsedate_to_datetime(it.findtext("pubDate"))
            except Exception:
                pub = None
            key = re.sub(r"\W", "", title)[:40]
            if not title or key in seen or link in seen:
                continue
            if not any(w in title + desc for w in A["must_have_any"]):
                continue
            if pub and pub < datetime.now(timezone.utc) - timedelta(hours=30):
                continue
            cands.setdefault(key, {"key": key, "title": title, "desc": desc[:400], "link": link, "source": source, "pub": pub})
    L = sorted(cands.values(), key=lambda x: x["pub"] or datetime.min.replace(tzinfo=timezone.utc), reverse=True)
    log("뉴스 후보", len(L), "개")
    return L


# ---------- 제미나이 ----------
def gemini(model, body):
    key = os.environ["GEMINI_API_KEY"]
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
    return json.loads(http(url, body, timeout=120))


def related_coverage(c):
    """같은 소식을 다룬 다른 언론사 기사 제목·짧은 설명을 모아 사실 근거를 늘려요 (본문은 안 가져옴)."""
    words = [w for w in re.findall(r"[가-힣A-Za-z0-9%]+", c["title"]) if len(w) >= 2][:6]
    q = " ".join(words)
    out = []
    try:
        url = "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": f"{q} when:3d", "hl": "ko", "gl": "KR", "ceid": "KR:ko"})
        for it in ET.fromstring(http(url)).iter("item"):
            src = it.find("source")
            s = (src.text or "").strip() if src is not None else ""
            t = (it.findtext("title") or "").strip()
            if s and t.endswith(" - " + s):
                t = t[: -len(" - " + s)]
            d = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(it.findtext("description") or ""))).strip()
            out.append(f"- [{s}] {t} / {d[:300]}")
            if len(out) >= 8:
                break
    except Exception as ex:
        log("관련 기사 모으기 실패", ex)
    return "\n".join(out)


def search_notes(c):
    """구글 검색 그라운딩으로 배경 사실 메모 (실패하면 빈 값)."""
    if not A.get("use_search_grounding"):
        return ""
    ask = ("다음 뉴스에 대해 구글 검색으로 확인한 사실만 한국어 메모로 10줄 이내로 정리해. 확인 안 되는 건 쓰지 마. "
           "숫자·날짜·기관명·제도 이름·이전 경과·배달 라이더에게 미치는 영향 위주로. 문장은 짧게, 기사 문장 복사 금지.\n\n뉴스 제목: " + c["title"] + "\n설명: " + (c["desc"] or ""))
    try:
        r = gemini(A["text_model"], {"contents": [{"parts": [{"text": ask}]}], "tools": [{"google_search": {}}],
                                     "generationConfig": {"temperature": 0.2}})
        return "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"])[:3000]
    except Exception as ex:
        log("검색 메모 실패(없이 진행):", ex)
        return ""


PROMPT = """너는 배달 라이더 소식 홈페이지의 기자 겸 편집자야. 아래 '자료'만 근거로 라이더가 끝까지 읽고 싶은 충실한 기사를 우리 말로 새로 써.

규칙(반드시 지켜):
- 자료에 없는 사실(숫자, 장소, 날짜, 원인, 결과, 발언)은 절대 지어내지 마. 모르는 건 "아직 알려지지 않았다"고 써.
- 기사 문장을 그대로 베끼지 말고 완전히 새 문장으로. 따옴표 직접 인용 금지.
- 개인을 알아볼 수 있는 정보(이름, 나이, 차량번호 등)는 빼.
- 사고 소식은 피해자를 탓하거나 자극적으로 쓰지 말고 담담하게.
- 라이더(배달 기사)와 상관없으면 relevant false.
- 카테고리: baemin(배민·배민플러스), coupang(쿠팡이츠·쿠팡플러스), policy(정책·단가·수수료·법), weather(날씨·도로 통제), accident(특정 지역 사고), safety(전국 안전 일반), items(장비)
- region은 다음 중 해당하면 그 이름, 아니면 "전체": {regions}

분량과 구성:
- 본문은 소제목 4~5개, 전체 1,500~2,200자. 쉬운 말, 짧은 문장, 초보 라이더도 이해되게.
- 구성 예: 무슨 일인가요 / 왜 나왔나요(배경) / 라이더에게 달라지는 점 / 이렇게 대비하세요(구체 팁, 일반 조언임이 드러나게) / 한 줄 정리
- 각 소제목 아래 문단 2~3개.

이미지 설명(image_prompts) 3개, 영어로, 서로 다른 장면:
- 실제 사진처럼 보이는 한국 도시 풍경 장면(배달 오토바이, 도로, 가게 앞, 스마트폰 화면 등).
- 사람은 헬멧 쓴 뒷모습이나 멀리서만. 얼굴이 알아볼 수 있게 나오면 안 됨.
- 글자, 간판 문구, 로고, 실제 회사 브랜드 색·이름 금지. 사고 장면·부상·피 금지(사고 소식이면 비 오는 교차로, 경고 삼각대 같은 차분한 장면).

JSON으로만 답해:
{{"relevant": true, "category": "...", "region": "...",
 "title": "홈페이지 제목 (35자 이내, 원제목과 다르게)",
 "summary": "2~3문장 요약",
 "sections": [{{"h": "소제목", "p": ["문단", "문단"]}}],
 "blog_title": "네이버 블로그용 제목 (홈페이지 제목과 다르게)",
 "blog_body": "네이버 블로그용 글. 홈페이지와 다른 문장으로 1,500자 이상, 소제목은 【 】로 감싸고 문단 사이는 빈 줄. 마지막 문단은 '자세한 내용은 원문 기사에서 확인하세요.'",
 "image_prompts": ["...", "...", "..."]}}

자료
[대표 기사] {source}: {title} / {desc}
[같은 소식 다른 기사 제목·설명]
{related}
[검색으로 확인한 배경 메모]
{notes}"""


def write_with_ai(c):
    related, notes = related_coverage(c), search_notes(c)
    txt = PROMPT.format(regions=", ".join(REGIONS), title=c["title"], desc=c["desc"] or "(설명 없음)", source=c["source"] or "알 수 없음",
                        related=related or "(없음)", notes=notes or "(없음)")
    body = {"contents": [{"parts": [{"text": txt}]}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0.5}}
    r = gemini(A["text_model"], body)
    text = "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"])
    text = re.sub(r"^```(json)?|```$", "", text.strip())
    return json.loads(text)


BAD_MODELS = set()
PHOTO = ("Photorealistic documentary-style news photograph, shot on a full-frame camera, 35mm lens, natural light, "
         "realistic textures, Seoul or Gyeonggi city setting in South Korea, 16:9. "
         "Strictly no readable text, no signs with letters, no logos, no brand colors, no identifiable faces "
         "(people only from behind or far away, wearing helmets). No injuries, no blood, no crash. Scene: ")


def make_image(prompt, pid):
    if not A.get("make_images") or not prompt:
        return None
    for model in [A["image_model"]] + A.get("image_models_fallback", []):
        if model in BAD_MODELS:
            continue
        try:
            r = gemini(model, {"contents": [{"parts": [{"text": PHOTO + prompt}]}],
                               "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "16:9"}}})
            for p in r["candidates"][0]["content"]["parts"]:
                d = p.get("inlineData") or p.get("inline_data")
                if d and d.get("data"):
                    raw = base64.b64decode(d["data"])
                    IMG_DIR.mkdir(parents=True, exist_ok=True)
                    out = IMG_DIR / f"{pid}.jpg"
                    try:
                        from PIL import Image
                        im = Image.open(io.BytesIO(raw)).convert("RGB")
                        im.thumbnail((1400, 1400))
                        im.save(out, quality=82)
                    except Exception:
                        out.write_bytes(raw)
                    return f"/img/posts/{pid}.jpg"
            log("이미지 응답에 그림 없음:", model)
        except Exception as ex:
            log("이미지 실패:", model, ex)
            if "404" in str(ex) or "not found" in str(ex).lower():
                BAD_MODELS.add(model)
    return None


def news_post(c, n):
    try:
        w = write_with_ai(c)
    except Exception as ex:
        log("AI 글쓰기 실패:", ex)
        return None
    if not w.get("relevant"):
        log("관련 없음:", c["title"])
        return None
    cat = w.get("category") if w.get("category") in CATS else "safety"
    region = w.get("region") if w.get("region") in REGIONS else "전체"
    pid = now().strftime("%Y%m%d-%H%M") + f"-{n}"
    secs = [{"h": str(s.get("h", "")), "p": [x for x in s.get("p", []) if isinstance(x, str)]}
            for s in w.get("sections", []) if isinstance(s, dict)][:6]
    imgs = []
    for i, ip in enumerate([x for x in w.get("image_prompts", []) if isinstance(x, str)][: random.randint(1, A.get("images_per_post", 3))]):
        src = make_image(ip, pid if i == 0 else f"{pid}-{i+1}")
        if src:
            imgs.append(src)
    cover = imgs[0] if imgs else A["default_images"].get(cat, "/img/store.jpg")
    return {"id": pid, "date": now().strftime("%Y-%m-%dT%H:%M"), "category": cat, "region": region, "v": 2,
            "title": w.get("title") or c["title"], "summary": w.get("summary", ""), "sections": secs,
            "body": [p for s in secs for p in s["p"]][:2], "image": cover, "images": imgs[1:], "ai_image": bool(imgs),
            "source_name": c["source"] or "원문 기사", "source_url": c["link"], "coupang": coupang_for(cat), "sample": False,
            "blog_title": w.get("blog_title", ""), "blog_body": w.get("blog_body", "")}


# ---------- 카카오톡 나에게 보내기 ----------
def kakao_send(posts):
    rk, rt = os.environ.get("KAKAO_REST_KEY"), os.environ.get("KAKAO_REFRESH_TOKEN")
    if not (rk and rt and posts):
        log("카톡: 설정 없음 또는 새 글 없음, 건너뜀")
        return
    data = {"grant_type": "refresh_token", "client_id": rk, "refresh_token": rt}
    if os.environ.get("KAKAO_CLIENT_SECRET"):
        data["client_secret"] = os.environ["KAKAO_CLIENT_SECRET"]
    try:
        tok = json.loads(http("https://kauth.kakao.com/oauth/token", urllib.parse.urlencode(data),
                              {"Content-Type": "application/x-www-form-urlencoded;charset=utf-8"}))
    except Exception as ex:
        log("카톡 토큰 갱신 실패:", ex)
        return
    if tok.get("refresh_token"):
        update_secret("KAKAO_REFRESH_TOKEN", tok["refresh_token"])
    base = C["site_url"].rstrip("/")
    for p in posts:
        url = f"{base}/blog/{p['id']}/"
        text = f"[119 새 소식] {CATS.get(p['category'], '')}\n{p['title']}\n\n블로그용 글은 아래 버튼을 눌러 복사하세요."
        tmpl = {"object_type": "text", "text": text[:190], "link": {"web_url": url, "mobile_web_url": url}, "button_title": "블로그 글 복사하기"}
        try:
            http("https://kapi.kakao.com/v2/api/talk/memo/default/send", urllib.parse.urlencode({"template_object": json.dumps(tmpl, ensure_ascii=False)}),
                 {"Authorization": f"Bearer {tok['access_token']}", "Content-Type": "application/x-www-form-urlencoded;charset=utf-8"})
            log("카톡 보냄:", p["title"])
        except Exception as ex:
            log("카톡 전송 실패:", ex)


def update_secret(name, value):
    if not os.environ.get("GH_PAT") or not os.environ.get("GITHUB_REPOSITORY"):
        log("새 카카오 토큰을 받았지만 GH_PAT가 없어 저장하지 못했어요. 약 1달 안에 카카오 다시 연결 필요.")
        return
    env = dict(os.environ, GH_TOKEN=os.environ["GH_PAT"])
    r = subprocess.run(["gh", "secret", "set", name, "--repo", os.environ["GITHUB_REPOSITORY"], "--body", value], env=env, capture_output=True, text=True)
    log("카카오 토큰 자동 저장:", "성공" if r.returncode == 0 else r.stderr.strip()[:200])


# ---------- 실행 ----------
def main():
    h0, h1 = A["hours_kst"]
    if not FORCE and not (h0 <= now().hour <= h1):
        log("운영 시간이 아니에요:", now().strftime("%H:%M"))
        return
    if not os.environ.get("GEMINI_API_KEY"):
        log("GEMINI_API_KEY가 없어요. 깃허브 Settings > Secrets에 넣어 주세요.")
        sys.exit(1)
    update_live_weather()
    seen = load_seen()
    done = len(todays_auto_posts())
    room = A["max_posts_per_day"] - done
    log(f"오늘 자동 글 {done}개, 남은 자리 {room}개")
    new = []
    if room > 0:
        for p in weather_posts(seen)[:max(0, room)]:
            save_post(p); new.append(p)
    room_run = min(A["max_posts_per_run"], A["max_posts_per_day"] - done - len(new))
    if room_run > 0:
        tries = 0
        for c in news_candidates(seen):
            if len([p for p in new if p["category"] != "weather"]) >= room_run or tries >= 4:
                break
            tries += 1
            seen.add(c["key"]); seen.add(c["link"])
            p = news_post(c, tries)
            if p:
                save_post(p); new.append(p)
            time.sleep(2)
    save_seen(seen)
    if new:
        remove_samples()
    kakao_send(new)
    log(f"완료: 새 글 {len(new)}개")


if __name__ == "__main__":
    main()
