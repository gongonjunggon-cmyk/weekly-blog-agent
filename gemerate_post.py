import anthropic
import requests
import json
from datetime import datetime

# ── 설정 ──────────────────────────────────────────
import os
ANTHROPIC_API_KEY = os.environ["ANTHROPIC_API_KEY"]
KAKAO_TOKEN       = os.environ["KAKAO_TOKEN"]
BLOG_URL          = "https://m.blog.naver.com/lovings4u"
# ──────────────────────────────────────────────────

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

def call_claude(system, user, use_web_search=False, max_tokens=1000):
    tools = [{"type": "web_search_20250305", "name": "web_search"}] if use_web_search else []
    kwargs = dict(
        model="claude-sonnet-4-6",
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    if tools:
        kwargs["tools"] = tools
    response = client.messages.create(**kwargs)
    return "".join(b.text for b in response.content if b.type == "text")

def parse_json(raw, fallback):
    import re
    raw = re.sub(r"```json|```", "", raw).strip()
    try:
        return json.loads(raw)
    except:
        m = re.search(r"\{[\s\S]*\}", raw)
        try:
            return json.loads(m.group()) if m else fallback
        except:
            return fallback

def send_kakao(message):
    """카카오톡 나에게 보내기"""
    url = "https://kapi.kakao.com/v2/api/talk/memo/default/send"
    headers = {"Authorization": f"Bearer {KAKAO_TOKEN}"}
    data = {
        "template_object": json.dumps({
            "object_type": "text",
            "text": message[:2000],  # 카카오 최대 2000자
            "link": {"web_url": BLOG_URL, "mobile_web_url": BLOG_URL}
        })
    }
    res = requests.post(url, headers=headers, data=data)
    print(f"카카오 전송: {res.status_code} {res.text}")

def main():
    today = datetime.now()
    week_str = f"{today.month}월 {(today.day - 1) // 7 + 1}주차"
    print(f"\n{'='*50}")
    print(f"▶ {week_str} 블로그 포스트 생성 시작")
    print(f"{'='*50}")

    # ── 1. 블로그 크롤링 (기존 장소 파악) ──
    print("\n[1/4] 블로그 크롤링 중...")
    crawl_raw = call_claude(
        "웹 크롤링 에이전트. JSON만 반환. 마크다운 없이.",
        f"{BLOG_URL} 블로그 포스트를 검색해서 언급된 서울/수도권 나들이 장소명만 추출.\n"
        f'JSON: {{"places":["장소명1","장소명2",...]}}',
        use_web_search=True
    )
    blog_places = parse_json(crawl_raw, {"places": []}).get("places", [])
    print(f"  기존 장소 {len(blog_places)}곳 파악: {', '.join(blog_places[:5])}{'...' if len(blog_places) > 5 else ''}")

    # ── 2. 날씨 검색 ──
    print("\n[2/4] 날씨 검색 중...")
    weather_raw = call_claude(
        "날씨 수집 에이전트. JSON만 반환. 마크다운 없이.",
        f"서울 {week_str} {today.year}년 {today.month}월 이번 주 날씨 예보 검색 후 JSON만 반환:\n"
        f'{{"summary":"한 줄 요약","temp_range":"기온 범위","condition":"맑음/구름많음/흐림/비 중 하나","icon":"이모지","advice":"5세 아이 외출 조언","weekend":"주말 날씨"}}',
        use_web_search=True
    )
    weather = parse_json(weather_raw, {
        "summary": "서울 맑고 더움", "temp_range": "낮 26~31℃",
        "condition": "맑음", "icon": "☀️",
        "advice": "자외선 차단제 필수", "weekend": "주말 구름 많음"
    })
    print(f"  날씨: {weather['summary']}")

    # ── 3. 장소 추천 ──
    print("\n[3/4] 장소 추천 중...")
    exclude_str = f"\n절대 제외(블로그에 이미 올린 장소): {', '.join(blog_places)}" if blog_places else ""
    places_raw = call_claude(
        "서울/수도권 육아 여행 전문가. JSON만 반환. 마크다운 없이.",
        f"날씨: {weather['condition']} ({weather['temp_range']}), 대상: 5세 여자아이, 지역: 서울/수도권{exclude_str}\n"
        f"장소 3곳 추천. JSON:\n"
        f'{{"places":['
        f'{{"name":"장소명","area":"구 단위","type":"자연/실내/문화/체험 중 하나","why":"한 줄 이유","tip":"꿀팁","cost":"입장료","age":"⭐~⭐⭐⭐⭐⭐"}},'
        f'{{...}},{{...}}'
        f']}}'
    )
    places_data = parse_json(places_raw, {"places": [
        {"name": "서울숲", "area": "성동구", "type": "자연", "why": "맑은 날 최고", "tip": "사슴 먹이주기", "cost": "무료", "age": "⭐⭐⭐⭐⭐"},
        {"name": "국립어린이과학관", "area": "노원구", "type": "실내", "why": "더위 피하기", "tip": "사전 예약 필수", "cost": "4,000원", "age": "⭐⭐⭐⭐⭐"},
        {"name": "올림픽공원", "area": "송파구", "type": "자연", "why": "피크닉 명소", "tip": "호수 산책 추천", "cost": "무료", "age": "⭐⭐⭐⭐"},
    ]})
    places = places_data.get("places", [])[:3]
    print(f"  추천 장소: {', '.join(p['name'] for p in places)}")

    # ── 4. 블로그 포스트 작성 ──
    print("\n[4/4] 블로그 포스트 작성 중...")
    place_names = ", ".join(p["name"] for p in places)
    post = call_claude(
        "인기 육아 블로거. 따뜻하고 친근한 구어체. 절대 중간에 끊지 말고 처음부터 끝까지 완성된 글 작성.",
        f"서울/수도권 {week_str} 5세 아이와 가볼 만한 곳 블로그 포스트 작성.\n"
        f"날씨: {weather['summary']} / 추천 장소: {place_names}\n"
        f"구성: 1.SEO 제목 2.도입부(날씨+공감 3~4문장) 3.장소별 소개(각 3~4문장+꿀팁) 4.마무리 5.해시태그 10개\n"
        f"반드시 해시태그까지 완성해서 끝내주세요.",
        max_tokens=4000
    )
    print(f"  포스트 생성 완료 ({len(post)}자)")

    # ── 5. 카카오톡 전송 ──
    print("\n[5/5] 카카오톡 전송 중...")

    # 포스트가 길어서 두 번에 나눠 전송
    intro = (
        f"🌸 {week_str} 주간 블로그 포스트 생성 완료!\n"
        f"{'─'*30}\n"
        f"📍 추천 장소: {place_names}\n"
        f"🌤️ 날씨: {weather['summary']}\n"
        f"{'─'*30}\n\n"
        f"👇 아래 내용을 네이버 블로그에 붙여넣으세요\n\n"
    )
    send_kakao(intro + post[:1800])

    # 포스트가 1800자 넘으면 나머지도 전송
    if len(post) > 1800:
        remaining = post[1800:]
        chunks = [remaining[i:i+1900] for i in range(0, len(remaining), 1900)]
        for i, chunk in enumerate(chunks):
            send_kakao(f"[이어서 {i+2}]\n\n{chunk}")

    print(f"\n{'='*50}")
    print("✅ 완료! 카카오톡을 확인하세요.")
    print(f"{'='*50}\n")

if __name__ == "__main__":
    main()
