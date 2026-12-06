import asyncio
import json
import os
import re
import subprocess
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote
import edge_tts
import pandas as pd
import requests

SHEET_CSV_URL = "https://docs.google.com/spreadsheets/d/e/2PACX-1vT0Gm9EL60tmmo-8wcSZk0BA2Mm1KF4j4GGAjGxcvdYh1YUKRnt1XCrONpESlwhVc5KASgh6kp-fIyJ/pub?output=csv".strip()

# Optional: GitHub Secrets me GEMINI_API_KEY add karne par Gemini har scene ka cinematic prompt likhega
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

# Deep & fast dark-psychology voice style
VOICE = "hi-IN-MadhurNeural"
VOICE_RATE = "+14%"
VOICE_PITCH = "-6Hz"

# Power words jo Red color me highlight honge
HIGHLIGHT_WORDS = {
    "DARK", "PSYCHOLOGY", "TRICK", "TRICKS", "DANGEROUS", "MIND", "CONTROL",
    "DOMINATE", "AURA", "SECRET", "FEAR", "POWER", "POWERFUL", "MANIPULATION",
    "CONFUSE", "SMART", "BRAIN", "SILENT", "EYE", "CONTACT", "ATTITUDE",
    "EMBARRASSED", "CRORE", "KHATARNAK", "DIMAG", "SHAKTI", "AAKHEN", "CHUP",
    "DARR", "JEET", "HAAR", "ASLI", "SACH", "JHUTH", "DEKHO", "SUNO", "KABHI",
    "MAT", "NEVER", "ALWAYS", "STOP", "YES", "NO", "1", "2", "3"
}


def get_script():
    df = pd.read_csv(SHEET_CSV_URL)
    df.columns = [c.strip().lower() for c in df.columns]
    df = df.dropna(subset=["script"])

    ist_now = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    today_str = ist_now.strftime("%Y-%m-%d")

    matched = df[df["date"].astype(str).str.strip() == today_str]
    raw = str(matched.iloc[0]["script"] if not matched.empty else df.iloc[0]["script"])
    return re.sub(r"\s+", " ", raw).strip()


def format_ass_time(seconds):
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs >= 100:
        secs += 1
        cs = 0
    return f"{hrs}:{mins:02d}:{secs:02d}.{cs:02d}"


def get_audio_duration(filepath):
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        filepath
    ]
    out = subprocess.check_output(cmd).decode().strip()
    return float(out)


def style_caption_words(text):
    words = text.replace("{", "").replace("}", "").split()
    styled = []
    for w in words:
        clean = re.sub(r"[^A-Z0-9]", "", w.upper())
        if clean in HIGHLIGHT_WORDS:
            styled.append(r"{\c&H002626FF&}" + w + r"{\c&H00FFFFFF&}")
        else:
            styled.append(w)
    return " ".join(styled)


def build_word_chunks(all_words):
    chunks = []
    i = 0
    while i < len(all_words):
        w1 = all_words[i]
        if i + 1 < len(all_words) and len(w1[2]) + len(all_words[i + 1][2]) <= 12:
            w2 = all_words[i + 1]
            chunks.append((w1[0], w2[1], f"{w1[2]} {w2[2]}".upper()))
            i += 2
        else:
            chunks.append((w1[0], w1[1], w1[2].upper()))
            i += 1
    return chunks


def build_visual_scenes(all_words, total_dur):
    if not all_words:
        return [(0.0, total_dur, "dark psychology mind control")]

    scenes = []
    seg_start = 0.0
    bucket_words = []
    target_seg = 4.2

    for s, e, w in all_words:
        bucket_words.append(w)
        if (e - seg_start) >= target_seg and (total_dur - e) >= 2.0:
            scenes.append((seg_start, e, " ".join(bucket_words)))
            seg_start = e
            bucket_words = []

    if bucket_words or seg_start < total_dur:
        if scenes and (total_dur - seg_start) < 2.0:
            prev_s, _, prev_txt = scenes[-1]
            scenes[-1] = (prev_s, total_dur, f"{prev_txt} {' '.join(bucket_words)}".strip())
        else:
            scenes.append((seg_start, total_dur, " ".join(bucket_words)))

    return scenes


def translate_to_english(text):
    try:
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=en&dt=t&q={quote(text)}"
        resp = requests.get(url, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            translated = "".join(part[0] for part in data[0] if part[0])
            return translated.strip()
    except Exception:
        pass
    return text


def generate_prompts_with_gemini(scenes):
    if not GEMINI_API_KEY:
        return None
    try:
        numbered_lines = "\n".join(f"{i+1}. {txt}" for i, (_, _, txt) in enumerate(scenes))
        instruction = (
            "You are a viral dark-psychology YouTube Shorts visual director. "
            "For each numbered Hindi/Hinglish narration line below, write a vivid, "
            "photorealistic 9:16 vertical cinematic scene prompt depicting the exact action, "
            "subject, or emotion of that line in dark moody noir style with crimson red and teal "
            "rim lighting. Return ONLY a JSON array of strings, same length as input, no text in image.\n\n"
            f"{numbered_lines}"
        )
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
        payload = {"contents": [{"parts": [{"text": instruction}]}]}
        resp = requests.post(url, json=payload, timeout=25)
        if resp.status_code == 200:
            raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            match = re.search(r"\[.*\]", raw_text, re.DOTALL)
            if match:
                prompts = json.loads(match.group(0))
                if isinstance(prompts, list) and len(prompts) == len(scenes):
                    return [str(p).strip() for p in prompts]
    except Exception as e:
        print(f"Gemini prompt fallback: {e}")
    return None


def build_scene_prompts(scenes):
    gemini_prompts = generate_prompts_with_gemini(scenes)
    if gemini_prompts:
        print("Using Gemini AI Director prompts for every scene.")
        return gemini_prompts

    shots = [
        "cinematic close up shot",
        "dramatic medium shot",
        "moody low angle shot",
        "atmospheric over-the-shoulder shot",
    ]
    prompts = []
    for idx, (_, _, seg_text) in enumerate(scenes):
        eng_meaning = translate_to_english(seg_text)
        prompt = (
            f"Dark psychology viral reel scene showing: {eng_meaning}. "
            f"{shots[idx % len(shots)]}, dark moody noir atmosphere, dramatic crimson red and "
            "deep teal rim lighting, shadows, photorealistic, vertical 9:16, 8k, no text, no watermark"
        )
        prompts.append(prompt)
    return prompts


def is_valid_image(data):
    if not data or len(data) < 8000:
        return False
    return data.startswith(b"\xff\xd8") or data.startswith(b"\x89PNG") or data[:4] == b"RIFF"


def fetch_scene_image(prompt, out_path, seed):
    encoded = quote(prompt)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
    }
    models = ["turbo", "flux", "turbo"]
    for attempt, model in enumerate(models):
        url = (
            f"https://image.pollinations.ai/prompt/{encoded}"
            f"?width=768&height=1344&model={model}&seed={seed + attempt * 31}&nologo=true"
        )
        try:
            resp = requests.get(url, headers=headers, timeout=45)
            if resp.status_code == 200 and is_valid_image(resp.content):
                with open(out_path, "wb") as f:
                    f.write(resp.content)
                return out_path
            print(f"Attempt {attempt+1} invalid response ({resp.status_code}, {len(resp.content)} bytes)")
        except Exception as e:
            print(f"Attempt {attempt+1} error for {out_path}: {e}")
        time.sleep(3.5)
    return None


def build_animated_scene_clip(idx, img_path, seg_dur, out_clip):
    frames = max(15, int(round(seg_dur * 30)))
    f_denom = max(frames - 1, 1)

    # 2160x3840 supersampling se zoompan bilkul smooth video motion banata hai
    motions = [
        f"z='1.0+0.18*min(on/{f_denom},1)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
        f"z='1.18-0.18*min(on/{f_denom},1)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
        f"z='1.16':x='(iw-iw/zoom)*min(on/{f_denom},1)':y='ih/2-(ih/zoom/2)'",
        f"z='1.06+0.10*min(on/{f_denom},1)':x='(iw-iw/zoom)*(1-min(on/{f_denom},1))':y='ih/2-(ih/zoom/2)'",
    ]

    if img_path and os.path.exists(img_path):
        zp = motions[idx % len(motions)]
        vf = (
            f"scale=2160:3840:force_original_aspect_ratio=increase,crop=2160:3840,"
            f"zoompan={zp}:d={frames}:s=1080x1920:fps=30,"
            f"eq=brightness=-0.08:contrast=1.15:saturation=0.92,vignette=PI/4,setsar=1"
        )
        cmd = [
            "ffmpeg", "-y", "-i", img_path,
            "-vf", vf, "-t", f"{seg_dur:.3f}",
            "-c:v", "libx264", "-preset", "fast", "-crf", "21",
            "-pix_fmt", "yuv420p", out_clip
        ]
        res = subprocess.run(cmd, capture_output=True)
        if res.returncode == 0 and os.path.exists(out_clip):
            return out_clip

    # Bina bg.mp4 ke built-in dark atmospheric motion fallback
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"color=c=#0a0f18:s=1080x1920:r=30:d={seg_dur:.3f}",
        "-vf", "noise=alls=20:allf=t+u,vignette=PI/3,setsar=1",
        "-c:v", "libx264", "-preset", "fast", "-crf", "22",
        "-pix_fmt", "yuv420p", out_clip
    ]
    subprocess.run(cmd, check=True)
    return out_clip


async def generate_voice_and_subs(script_text):
    try:
        communicate = edge_tts.Communicate(
            script_text, VOICE, rate=VOICE_RATE, pitch=VOICE_PITCH, boundary="WordBoundary"
        )
    except TypeError:
        communicate = edge_tts.Communicate(
            script_text, VOICE, rate=VOICE_RATE, pitch=VOICE_PITCH
        )

    word_events = []
    with open("voice.mp3", "wb") as audio_file:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_file.write(chunk["data"])
            elif chunk["type"] in ("WordBoundary", "SentenceBoundary"):
                start_s = chunk["offset"] / 10_000_000
                dur_s = chunk["duration"] / 10_000_000
                word_events.append((start_s, start_s + dur_s, chunk["text"].strip()))

    audio_dur = get_audio_duration("voice.mp3")

    if word_events:
        all_words = []
        for s, e, txt in word_events:
            parts = txt.split()
            if len(parts) == 1:
                all_words.append((s, e, parts[0]))
            else:
                step = (e - s) / max(len(parts), 1)
                for idx, p in enumerate(parts):
                    all_words.append((s + idx * step, s + (idx + 1) * step, p))
    else:
        words = script_text.split()
        step = audio_dur / max(len(words), 1)
        all_words = [(idx * step, (idx + 1) * step, w) for idx, w in enumerate(words)]

    chunks = build_word_chunks(all_words)

    ass_header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Noto Sans,94,&H00FFFFFF,&H002626FF,&H00000000,&H90000000,-1,0,0,0,100,100,1,0,1,9,4,2,70,70,470,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [ass_header]
    for idx, (s, e, txt) in enumerate(chunks):
        next_s = chunks[idx + 1][0] if idx + 1 < len(chunks) else audio_dur
        end_time = max(e, next_s)
        styled_txt = style_caption_words(txt)
        pop_anim = r"{\fscx124\fscy124\t(0,85,\fscx100\fscy100)}" + styled_txt
        lines.append(
            f"Dialogue: 0,{format_ass_time(s)},{format_ass_time(end_time)},Default,,0,0,0,,{pop_anim}"
        )

    with open("captions.ass", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    return audio_dur, all_words


def generate_dark_bgm(duration):
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"sine=frequency=55:sample_rate=44100:duration={duration:.2f}",
        "-f", "lavfi", "-i", f"sine=frequency=82.4:sample_rate=44100:duration={duration:.2f}",
        "-f", "lavfi", "-i", f"anoisesrc=color=brown:sample_rate=44100:duration={duration:.2f}",
        "-filter_complex",
        "[0:a]volume=0.40,tremolo=f=1.4:d=0.65[b1];"
        "[1:a]volume=0.20,tremolo=f=0.5:d=0.70[b2];"
        "[2:a]lowpass=f=170,volume=0.28[n1];"
        "[b1][b2][n1]amix=inputs=3:duration=first[out]",
        "-map", "[out]", "auto_bgm.wav"
    ]
    subprocess.run(cmd, check=True)
    return "auto_bgm.wav"


def render_reel(audio_dur, all_words):
    total_dur = min(audio_dur + 0.5, 59.5)
    bgm_file = "music.mp3" if os.path.exists("music.mp3") else generate_dark_bgm(total_dur)

    scenes = build_visual_scenes(all_words, total_dur)
    prompts = build_scene_prompts(scenes)
    base_seed = int(datetime.now().timestamp()) % 100000

    scene_clips = []
    for i, ((s_start, s_end, _), prompt) in enumerate(zip(scenes, prompts)):
        seg_dur = max(0.5, s_end - s_start)
        print(f"Scene {i+1}/{len(scenes)}: {prompt[:85]}...")
        img_path = fetch_scene_image(prompt, f"scene_{i}.jpg", base_seed + i * 29)
        print(f"Scene {i+1}/{len(scenes)} image status: {'OK' if img_path else 'Fallback'}")
        clip_path = build_animated_scene_clip(i, img_path, seg_dur, f"scene_{i}.mp4")
        scene_clips.append(clip_path)
        time.sleep(2.5)

    with open("clips.txt", "w", encoding="utf-8") as f:
        for c in scene_clips:
            f.write(f"file '{c}'\n")

    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "clips.txt", "-c", "copy", "merged_video.mp4"],
        check=True
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", "merged_video.mp4",
        "-i", "voice.mp3",
        "-stream_loop", "-1", "-i", bgm_file,
        "-filter_complex",
        "[0:v]ass=captions.ass[vout];"
        "[1:a]volume=1.35[va];[2:a]volume=0.22[ba];"
        "[va][ba]amix=inputs=2:duration=first[aout]",
        "-map", "[vout]",
        "-map", "[aout]",
        "-t", f"{total_dur:.2f}",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "22",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "128k",
        "final_reel.mp4"
    ]
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    script = get_script()
    duration, word_timings = asyncio.run(generate_voice_and_subs(script))
    render_reel(duration, word_timings)
    print("Reel successfully generated: final_reel.mp4")
