import os
import json
import asyncio
import subprocess
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import edge_tts
from mutagen.mp3 import MP3
from playwright.async_api import async_playwright

app = FastAPI(title="메타아재 쇼츠/릴스 자동화 API")

# 클라이언트가 POST로 보낼 JSON 데이터 구조
class ReelData(BaseModel):
    hook_screen: str
    checklist_screen: list[str]
    tts_script: str

# HTML 템플릿 (파일 분리 없이 파이썬 내장으로 안정성 확보)
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <style>
        body { width: 1080px; height: 1920px; background-color: #1a1a1a; color: white; font-family: 'Pretendard', sans-serif; margin: 0; position: relative; overflow: hidden; }
        .hook { font-size: 75px; font-weight: 900; text-align: center; margin-top: 250px; color: #ffcc00; padding: 0 50px; word-break: keep-all; }
        .checklist { margin: 150px 100px; display: flex; flex-direction: column; gap: 50px; }
        .item { font-size: 65px; font-weight: bold; line-height: 1.4; display: flex; align-items: center; }
        .cursor { display: inline-block; width: 8px; height: 70px; background-color: #ffcc00; margin-left: 10px; animation: blink 0.7s infinite; }
        @keyframes blink { 0%, 49% { opacity: 1; } 50%, 100% { opacity: 0; } }
        .character { position: absolute; bottom: 80px; right: 50px; width: 450px; }
    </style>
</head>
<body>
    <div class="hook" id="hook_text"></div>
    <div class="checklist" id="checklist_container"></div>
    <img src="meta_ajae.png" class="character" alt="메타아재">

    <script>
        // 파이썬이 데이터를 주입할 위치
        const scriptData = /* PYTHON_INJECT_DATA */;

        const hookEle = document.getElementById('hook_text');
        const containerEle = document.getElementById('checklist_container');

        async function typeText(element, text, speed = 80) {
            return new Promise(resolve => {
                let i = 0;
                const textSpan = document.createElement('span');
                const cursorSpan = document.createElement('span');
                cursorSpan.className = 'cursor';
                element.appendChild(textSpan);
                element.appendChild(cursorSpan);

                function typing() {
                    if (i < text.length) {
                        textSpan.textContent += text.charAt(i);
                        i++;
                        setTimeout(typing, speed);
                    } else {
                        cursorSpan.remove();
                        resolve();
                    }
                }
                typing();
            });
        }

        async function playAnimation() {
            hookEle.textContent = scriptData.hook;
            await new Promise(r => setTimeout(r, 1000));

            for (let i = 0; i < scriptData.items.length; i++) {
                const itemDiv = document.createElement('div');
                itemDiv.className = 'item';
                itemDiv.textContent = '✅ ';
                containerEle.appendChild(itemDiv);
                await typeText(itemDiv, scriptData.items[i], 80);
                await new Promise(r => setTimeout(r, 500));
            }
        }

        window.onload = playAnimation;
    </script>
</body>
</html>
"""

@app.post("/generate_reel")
async def generate_reel(data: ReelData):
    output_audio = "temp_audio.mp3"
    output_video = "temp_video.webm"
    final_output = "final_reels.mp4"
    temp_html = "temp_render.html"

    try:
        # 1. TTS 생성
        communicate = edge_tts.Communicate(data.tts_script, "ko-KR-InJoonNeural")
        await communicate.save(output_audio)

        # 오디오 길이 측정 (가변 녹화 시간 계산)
        audio = MP3(output_audio)
        audio_duration_ms = int(audio.info.length * 1000) + 1000  # 오디오 길이 + 1초 여유

        # 2. HTML 템플릿에 데이터 주입 후 임시 저장
        script_data_json = json.dumps({
            "hook": data.hook_screen,
            "items": data.checklist_screen
        }, ensure_ascii=False)

        html_content = HTML_TEMPLATE.replace("/* PYTHON_INJECT_DATA */", script_data_json)
        with open(temp_html, "w", encoding="utf-8") as f:
            f.write(html_content)

        html_url = f"file:///{os.path.abspath(temp_html).replace(chr(92), '/')}"

        # 3. Playwright 화면 녹화 (오디오 길이에 맞춰 대기)
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                viewport={'width': 1080, 'height': 1920},
                record_video_dir=".",
                record_video_size={'width': 1080, 'height': 1920}
            )
            page = await context.new_page()
            await page.goto(html_url)

            await page.wait_for_timeout(audio_duration_ms)

            video_path = await page.video.path()
            await context.close()
            await browser.close()

            if os.path.exists(output_video):
                os.remove(output_video)
            os.rename(video_path, output_video)

        # 4. FFmpeg 비디오 + 오디오 합성
        cmd = [
            "ffmpeg", "-y",
            "-i", output_video,
            "-i", output_audio,
            "-c:v", "libx264",
            "-c:a", "aac",
            "-shortest",
            final_output
        ]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        return {
            "status": "success",
            "message": "영상이 성공적으로 생성되었습니다.",
            "file_path": os.path.abspath(final_output)
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    finally:
        # 5. 임시 파일 찌꺼기 정리
        for f in [output_audio, output_video, temp_html]:
            if os.path.exists(f):
                try:
                    os.remove(f)
                except:
                    pass
