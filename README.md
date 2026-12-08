# 메타아재 쇼츠/릴스 자동화 API

후킹 문구 + 체크리스트 + TTS 대본을 POST로 보내면, 타이핑 애니메이션이 들어간
1080x1920 릴스 영상(final_reels.mp4)을 자동 생성하는 FastAPI 서버입니다.

## 실행

```bash
pip install -r requirements.txt
playwright install chromium
uvicorn app:app --reload --port 8000
```

## 사용

```bash
curl -X POST http://127.0.0.1:8000/generate_reel \
  -H "Content-Type: application/json" \
  -d '{
    "hook_screen": "코스피가 무너지면 메타아재는 살아남을까?",
    "checklist_screen": ["현금 확보", "달러와 금", "라면과 물"],
    "tts_script": "코스피가 무너지면 메타아재는 살아남을 수 있을까? 규칙 일, 현금을 확보하라."
  }'
```

- TTS: edge-tts (ko-KR-InJoonNeural)
- 화면 녹화: Playwright (오디오 길이에 맞춰 가변 녹화)
- 합성: FFmpeg
- 캐릭터 이미지: meta_ajae.png (같은 폴더에 있어야 함)
