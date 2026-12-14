#!/usr/bin/env python3
"""카카오 처음 연결용: 인가 코드를 리프레시 토큰으로 바꿔 깃허브 Secrets에 저장해요.
깃허브 > Actions > '카카오 연결' 을 수동 실행하면서 코드를 넣으면 돼요.
"""
import json, os, subprocess, sys, urllib.parse, urllib.request

code = os.environ.get("KAKAO_CODE", "").strip()
rk = os.environ.get("KAKAO_REST_KEY", "").strip()
redirect = os.environ.get("KAKAO_REDIRECT", "").strip()
if not (code and rk and redirect):
    print("코드, KAKAO_REST_KEY, 사이트 주소 중 빠진 게 있어요."); sys.exit(1)
data = {"grant_type": "authorization_code", "client_id": rk, "redirect_uri": redirect, "code": code}
if os.environ.get("KAKAO_CLIENT_SECRET"):
    data["client_secret"] = os.environ["KAKAO_CLIENT_SECRET"]
req = urllib.request.Request("https://kauth.kakao.com/oauth/token", urllib.parse.urlencode(data).encode(),
                             {"Content-Type": "application/x-www-form-urlencoded;charset=utf-8"})
try:
    tok = json.loads(urllib.request.urlopen(req, timeout=30).read())
except urllib.error.HTTPError as ex:
    print("카카오 응답 오류:", ex.read().decode()[:300]); sys.exit(1)
rt = tok.get("refresh_token")
if not rt:
    print("리프레시 토큰을 못 받았어요:", {k: v for k, v in tok.items() if "token" not in k}); sys.exit(1)
if not os.environ.get("GH_PAT"):
    print("GH_PAT 비밀 값이 없어서 저장하지 못했어요."); sys.exit(1)
r = subprocess.run(["gh", "secret", "set", "KAKAO_REFRESH_TOKEN", "--repo", os.environ["GITHUB_REPOSITORY"], "--body", rt],
                   env=dict(os.environ, GH_TOKEN=os.environ["GH_PAT"]), capture_output=True, text=True)
if r.returncode:
    print("저장 실패:", r.stderr[:300]); sys.exit(1)
# 연결 확인 메시지
at = tok["access_token"]
tmpl = {"object_type": "text", "text": "119라이더스 소식 알림이 연결됐어요! 앞으로 새 소식이 올라가면 여기로 알려 드릴게요.",
        "link": {"web_url": redirect.rsplit("/kakao/", 1)[0], "mobile_web_url": redirect.rsplit("/kakao/", 1)[0]}}
try:
    urllib.request.urlopen(urllib.request.Request("https://kapi.kakao.com/v2/api/talk/memo/default/send",
        urllib.parse.urlencode({"template_object": json.dumps(tmpl, ensure_ascii=False)}).encode(),
        {"Authorization": f"Bearer {at}", "Content-Type": "application/x-www-form-urlencoded;charset=utf-8"}), timeout=30)
    print("완료! 카톡으로 연결 확인 메시지를 보냈어요.")
except urllib.error.HTTPError as ex:
    print("토큰 저장은 됐지만 메시지 전송 실패:", ex.read().decode()[:300])
