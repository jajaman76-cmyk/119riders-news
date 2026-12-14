#!/usr/bin/env python3
"""119라이더스 소식 자동 수집기.

깃허브 액션이 9시~22시(한국 시간)에 매시간 실행해요.
1) 날씨(하루 한 번): Open-Meteo 예보로 결빙·눈·비 소식을 직접 씀
2) 뉴스: 구글 뉴스 RSS에서 라이더 관련 기사 제목·요약을 찾고,
   제미나이가 '우리 말로' 짧게 정리 (기사 본문은 가져오지 않음, 출처 링크 표시)
3) 이미지: 제미나이 이미지 모델로 일러스트 생성 (실패하면 기본 사진)
4) 글 파일 저장 → build.py가 홈페이지를 다시 만들고 → 카톡으로 알림

필요한 비밀 값(깃허브 Secrets):
  GEMINI_API_KEY          구글 AI 키 (필수)
  KAKAO_REST_KEY          카카오 REST API 키 (카톡 알림용, 선택)
  KAKAO_CLIENT_SECRET     카카오 Client Secret (켜 둔 경우만)
  KAKAO_REFRESH_TOKEN     카카오 리프레시 토큰 (카톡 알림용, 선택)
  GH_PAT                  카카오 토큰이 바뀔 때 자동 저장용 (선택)
"""
import base64, html, io, json, os, re, subprocess, sys, time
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


# ---------- 날씨 (우리가 직접 쓰는 글) ----------
def weather_posts(seen):
    out = []
    day = now().strftime("%Y%m%d")
    for wi, pt in enumerate(A["weather_points"]):
        key = f"weather-{day}-{pt['region']}"
        if key in seen:
            continue
        q = urllib.parse.urlencode({"latitude": pt["lat"], "longitude": pt["lon"], "timezone": "Asia/Seoul", "forecast_days": 2,
                                    "daily": "temperature_2m_min,temperature_2m_max,precipitation_sum,snowfall_sum,precipitation_probability_max"})
        try:
            d = json.loads(http(f"https://api.open-meteo.com/v1/forecast?{q}"))["daily"]
        except Exception as ex:
            log("날씨 실패", pt["name"], ex)
            continue
        seen.add(key)
        lines, warn = [], []
        for i, label in enumerate(["오늘", "내일"]):
            tmin, tmax = d["temperature_2m_min"][i], d["temperature_2m_max"][i]
            rain, snow, prob = d["precipitation_sum"][i] or 0, d["snowfall_sum"][i] or 0, d["precipitation_probability_max"][i] or 0
            lines.append(f"{label}: 최저 {tmin:.0f}° / 최고 {tmax:.0f}°, 강수확률 {prob:.0f}%" + (f", 눈 {snow:.1f}cm" if snow >= 0.1 else "") + (f", 비 {rain:.1f}mm" if rain >= 1 and snow < 0.1 else ""))
            if snow >= 0.1:
                warn.append(f"{label} 눈")
            elif rain >= 1:
                warn.append(f"{label} 비")
            if tmin <= -3:
                warn.append(f"{label} 새벽 영하 {abs(tmin):.0f}도 결빙")
        if not warn:
            continue
        flags = []
        for kw in ("눈", "비", "결빙"):
            days = [w.split()[0] for w in warn if kw in w]
            if days:
                flags.append(("·".join(dict.fromkeys(days)) + " " + kw) if len(days) < 2 else kw)
        head = " · ".join(flags)
        title = f"{pt['name']} {head} 주의"
        tips = []
        if any("결빙" in w for w in warn):
            tips.append("교량·고가·그늘진 이면도로는 눈에 안 보이는 블랙아이스가 생기기 쉬워요. 출근 콜 시간대에는 평소보다 속도를 줄이고 급제동을 피하세요.")
        if any("눈" in w or "비" in w for w in warn):
            tips.append("젖은 노면에서는 제동거리가 길어져요. 차간 거리를 넉넉히 두고, 맨홀 뚜껑과 차선 도색 위는 특히 조심하세요.")
        out.append({
            "id": f"{day}-w{wi+1}",
            "date": now().strftime("%Y-%m-%dT%H:%M"),
            "category": "weather", "region": pt["region"], "title": title,
            "summary": lines[0] + ". " + tips[0][:60] + ("…" if len(tips[0]) > 60 else ""),
            "body": lines + tips, "image": A["default_images"]["weather"],
            "source_name": "Open-Meteo 날씨 예보", "source_url": "https://open-meteo.com/",
            "coupang": coupang_for("weather"), "sample": False,
            "blog_title": f"[{pt['name']}] {head} 주의, 오늘 라이더 운행 체크",
            "blog_body": "\n\n".join([f"{pt['name']} 지역 라이더분들께 날씨 소식 전해요."] + lines + tips + ["오늘도 안전 운행하세요. 119라이더스가 함께합니다."]),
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


PROMPT = """너는 배달 라이더 소식 홈페이지의 편집자야. 아래 뉴스 '제목'과 '짧은 설명'만 보고 라이더에게 필요한 소식인지 판단하고, 우리 말로 새로 써.

규칙(반드시 지켜):
- 제목·설명에 없는 사실(숫자, 장소, 날짜, 원인, 결과)을 절대 지어내지 마.
- 원문 문장을 그대로 베끼지 말고 쉬운 말로 새로 써. 따옴표 인용 금지.
- 사람 이름, 나이, 차량번호, 업체 직원 신원 등 개인을 알아볼 수 있는 정보는 빼.
- 사고 소식은 피해자를 탓하거나 자극적으로 쓰지 말고 담담하게, 끝에 일반적인 안전 수칙 한 줄.
- 라이더(배달 기사)와 상관없는 소식이면 relevant를 false로.
- 카테고리는 다음 중 하나: baemin(배민·배민플러스), coupang(쿠팡이츠·쿠팡플러스), policy(정책·단가·수수료·법), weather(날씨·도로 통제), accident(특정 지역 사고), safety(전국 안전 일반), items(장비)
- region은 다음 중 해당하면 그 이름, 아니면 "전체": {regions}

JSON으로만 답해:
{{"relevant": true/false, "category": "...", "region": "...",
 "title": "홈페이지 제목 (35자 이내, 원제목과 다르게)",
 "summary": "2문장 요약",
 "body": ["사실 정리 문단(제목·설명에 있는 내용만)", "라이더가 알아두면 좋은 점 또는 안전 수칙 (일반 조언임이 드러나게)"],
 "blog_title": "네이버 블로그용 제목 (홈페이지 제목과 다르게)",
 "blog_body": "네이버 블로그용 글 4~6문단, 홈페이지와 다른 문장으로. 마지막 문단은 '자세한 내용은 원문 기사에서 확인하세요.'",
 "image_prompt": "이 소식에 어울리는 일러스트 설명 (영어, 사람 얼굴·글자·로고·실제 회사 브랜드 없이)"}}

제목: {title}
설명: {desc}
언론사: {source}"""


def write_with_ai(c):
    body = {"contents": [{"parts": [{"text": PROMPT.format(regions=", ".join(REGIONS), title=c["title"], desc=c["desc"] or "(설명 없음)", source=c["source"] or "알 수 없음")}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4}}
    r = gemini(A["text_model"], body)
    text = "".join(p.get("text", "") for p in r["candidates"][0]["content"]["parts"])
    return json.loads(text)


def make_image(prompt, pid):
    if not A.get("make_images") or not prompt:
        return None
    full = ("Flat editorial illustration, soft mint and charcoal palette, delivery rider theme, 16:9, "
            "no text, no letters, no logos, no brand names, no real faces. Scene: " + prompt)
    try:
        r = gemini(A["image_model"], {"contents": [{"parts": [{"text": full}]}],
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
                    im.thumbnail((1200, 1200))
                    im.save(out, quality=80, optimize=True)
                except Exception:
                    out.write_bytes(raw)
                return f"/img/posts/{pid}.jpg"
    except Exception as ex:
        log("이미지 실패(기본 사진 사용):", ex)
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
    img = make_image(w.get("image_prompt", ""), pid) or A["default_images"].get(cat, "/img/store.jpg")
    body = [b for b in w.get("body", []) if isinstance(b, str)][:3]
    return {"id": pid, "date": now().strftime("%Y-%m-%dT%H:%M"), "category": cat, "region": region,
            "title": w.get("title") or c["title"], "summary": w.get("summary", ""), "body": body, "image": img,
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
