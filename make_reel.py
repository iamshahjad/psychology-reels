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

# Optional: GitHub Secrets me GEMINI_API_KEY add karne par Gemini har scene ka custom director prompt likhega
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
    "DARR", "JEET", "HAAR", "ASLI", "SACH", "JHUTH", "JHOOTH", "DEKHO", "DEKHEIN",
    "SUNO", "KABHI", "MAT", "NEVER", "ALWAYS", "STOP", "YES", "NO", "1", "2", "3",
    "4", "IRADE", "PAKADNE", "DIRECTION", "KHAMOSHI", "LAUGHTER", "TRUST", "ALERT",
    "ISTEMAL", "NAAM", "GROUP", "PAIR", "PAIRON"
}

# Concrete visualizable scenes mapped to Hindi/Hinglish psychology concepts
VISUAL_CONCEPTS = [
    (["pair", "pairon", "feet", "foot", "shoe", "shoes", "direction", "bahar", "nikalna", "exit"],
     "low angle close up of dark dress shoes and feet pointing towards an open doorway in a dimly lit room, dramatic shadows, cinematic noir photography",
     "shoes walking door shadow"),
    (["khamoshi", "silence", "silent", "chup", "teen second", "3 second", "sawal", "interrogat"],
     "tense close up of a nervous man sitting across a dark table under a single overhead spotlight, deep shadows, psychological thriller scene",
     "silhouette interrogation dark room"),
    (["laughter", "hans", "hanste", "laugh", "group", "bheed", "crowd", "dost", "friend"],
     "group of people laughing together in a moody dimly lit lounge while one person secretly glances sideways at another, cinematic shallow depth of field",
     "friends laughing dark party"),
    (["trust", "bharosa", "dekhta hai", "nazar", "eye", "eyes", "aankh", "aankhen", "gaze"],
     "dramatic close up of piercing human eyes making intense eye contact in dark shadows with subtle crimson and teal rim lighting",
     "human eye close up dark"),
    (["naam", "name", "alert", "brain", "dimag", "mind", "soch", "iq", "smart"],
     "cinematic silhouette of a human head with glowing red neural synapse sparks lighting up inside the brain, dark moody noir background",
     "brain silhouette dark neon"),
    (["jhooth", "jhuth", "lie", "liar", "irade", "mask", "nakab", "dhokha", "fake", "asli"],
     "mysterious person holding a cracked porcelain mask half covering face in dark smoky shadows, crimson and teal rim light",
     "person mask shadow dark"),
    (["lip", "lips", "hoth", "dry", "lick", "mouth", "muh", "bol", "zuban"],
     "dramatic macro side profile of a person lips and jawline in moody low key shadow lighting, dark cinematic thriller aesthetic",
     "dramatic portrait shadow dark"),
    (["time", "samay", "ghadi", "watch", "clock", "waqt", "late"],
     "close up of a dark luxury mechanical wristwatch in moody shadows with subtle smoke, cinematic macro photography",
     "wristwatch dark macro"),
    (["yawn", "ubasi", "neend", "sleep", "tired", "thak", "raat", "night"],
     "silhouette standing beside a rain streaked window at midnight with moody dark blue city lights outside",
     "rain window night silhouette"),
    (["aura", "dominate", "power", "powerful", "shakti", "attitude", "king", "boss", "jeet"],
     "confident dark suited silhouette walking forward through dramatic mist with crimson backlight, alpha aura cinematic shot",
     "businessman silhouette smoke dark"),
    (["manipulat", "control", "chess", "chaal", "game", "trap", "jaal", "secret", "raaz"],
     "dark obsidian chess king piece standing tall over fallen pieces on a wet reflective board, dramatic red rim light",
     "chess pieces dark moody"),
    (["fear", "darr", "stress", "anxiety", "overthink", "dukhi", "sad", "akela"],
     "lonely shadowy figure sitting in a dark room with a single sharp beam of cold light cutting across the floor",
     "lonely person dark shadow"),
]

FALLBACK_CONCEPTS = [
    ("mysterious hooded figure standing in dark misty corridor, dramatic red and teal rim lighting, photorealistic", "hooded silhouette dark alley"),
    ("dramatic chiaroscuro portrait of a thinker in deep shadow, moody noir thriller cinematography", "man silhouette shadow dark"),
    ("glowing red hourglass in a pitch black room with floating dust motes, dark cinematic macro", "hourglass dark shadow"),
    ("dark stormy ocean waves crashing against black cliffs at night under moody moonlight, cinematic", "dark stormy ocean night"),
]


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
    min_seg = 3.8
    max_seg = 5.4

    for s, e, w in all_words:
        bucket_words.append(w)
        dur = e - seg_start
        is_break = w.endswith(("।", ".", "!", "?", ",")) or w.lower() in {"number", "ek", "do", "teen", "chaar", "1", "2", "3", "4"}
        if ((dur >= min_seg and is_break) or dur >= max_seg) and (total_dur - e) >= 2.2:
            scenes.append((seg_start, e, " ".join(bucket_words)))
            seg_start = e
            bucket_words = []

    if bucket_words or seg_start < total_dur:
        if scenes and (total_dur - seg_start) < 2.2:
            prev_s, _, prev_txt = scenes[-1]
            scenes[-1] = (prev_s, total_dur, f"{prev_txt} {' '.join(bucket_words)}".strip())
        else:
            scenes.append((seg_start, total_dur, " ".join(bucket_words)))

    return scenes


def generate_prompts_with_gemini(scenes):
    if not GEMINI_API_KEY:
        return None
    try:
        numbered_lines = "\n".join(f"{i+1}. {txt}" for i, (_, _, txt) in enumerate(scenes))
        instruction = (
            "You are a viral dark-psychology YouTube Shorts visual director. "
            "For each numbered Hindi/Hinglish narration line below, output a JSON array of objects "
            "with keys 'prompt' (vivid, concrete, photorealistic 9:16 vertical cinematic scene showing "
            "the exact physical action or metaphor in dark moody noir style with red and teal lighting, no text) "
            "and 'search_query' (3-4 simple English keywords for stock photo backup).\n\n"
            f"{numbered_lines}"
        )
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
        payload = {"contents": [{"parts": [{"text": instruction}]}]}
        resp = requests.post(url, json=payload, timeout=25)
        if resp.status_code == 200:
            raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            match = re.search(r"\[.*\]", raw_text, re.DOTALL)
            if match:
                items = json.loads(match.group(0))
                if isinstance(items, list) and len(items) == len(scenes):
                    return [(str(x["prompt"]).strip(), str(x.get("search_query", "dark shadow silhouette")).strip()) for x in items]
    except Exception as e:
        print(f"Gemini director fallback: {e}")
    return None


def build_scene_specs(scenes):
    gemini_specs = generate_prompts_with_gemini(scenes)
    if gemini_specs:
        print("Using Gemini AI Director prompts for every scene.")
        return gemini_specs

    specs = []
    used_indices = set()
    for idx, (_, _, seg_text) in enumerate(scenes):
        lower = seg_text.lower()
        best_score = 0
        best_idx = -1

        for c_idx, (keywords, _, _) in enumerate(VISUAL_CONCEPTS):
            score = sum(2 if k in lower else 0 for k in keywords)
            if c_idx in used_indices:
                score -= 1
            if score > best_score:
                best_score = score
                best_idx = c_idx

        if best_score > 0 and best_idx >= 0:
            used_indices.add(best_idx)
            _, base_prompt, stock_q = VISUAL_CONCEPTS[best_idx]
        else:
            base_prompt, stock_q = FALLBACK_CONCEPTS[idx % len(FALLBACK_CONCEPTS)]

        full_prompt = f"{base_prompt}, vertical 9:16 composition, 8k photorealistic, no text, no watermark"
        specs.append((full_prompt, stock_q))

    return specs


def verify_decodable_image(filepath):
    if not filepath or not os.path.exists(filepath) or os.path.getsize(filepath) < 10000:
        return False
    cmd = ["ffmpeg", "-v", "error", "-i", filepath, "-frames:v", "1", "-f", "null", "-"]
    res = subprocess.run(cmd, capture_output=True)
    return res.returncode == 0


def fetch_pollinations_image(prompt, out_path, seed):
    encoded = quote(prompt)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36",
        "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8"
    }
    urls = [
        f"https://image.pollinations.ai/prompt/{encoded}?width=768&height=1344&seed={seed}&nologo=true",
        f"https://image.pollinations.ai/prompt/{encoded}?width=768&height=1344&model=turbo&seed={seed + 19}&nologo=true",
    ]
    for idx, url in enumerate(urls):
        try:
            resp = requests.get(url, headers=headers, timeout=45)
            if resp.status_code == 200 and len(resp.content) > 12000:
                with open(out_path, "wb") as f:
                    f.write(resp.content)
                if verify_decodable_image(out_path):
                    return out_path
        except Exception as e:
            print(f"Pollinations attempt {idx+1} failed: {e}")
        time.sleep(2.5)
    return None


def fetch_stock_photo_backup(search_query, out_path, skip_index=0):
    headers = {"User-Agent": "PsychologyReelsBot/1.0 (https://github.com/iamshahjad/psychology-reels)"}
    try:
        ov_url = f"https://api.openverse.org/v1/images/?q={quote(search_query)}&page_size=8"
        resp = requests.get(ov_url, headers=headers, timeout=15)
        if resp.status_code == 200:
            results = resp.json().get("results", [])
            for item in results[skip_index:] + results[:skip_index]:
                img_url = item.get("url")
                if not img_url:
                    continue
                img_resp = requests.get(img_url, headers=headers, timeout=20)
                if img_resp.status_code == 200 and len(img_resp.content) > 15000:
                    with open(out_path, "wb") as f:
                        f.write(img_resp.content)
                    if verify_decodable_image(out_path):
                        return out_path
    except Exception as e:
        print(f"Openverse backup note: {e}")

    try:
        wm_url = (
            "https://commons.wikimedia.org/w/api.php?action=query&generator=search"
            f"&gsrsearch=filetype:bitmap+{quote(search_query)}&gsrnamespace=6&gsrlimit=8"
            "&prop=imageinfo&iiprop=url&iiurlwidth=1080&format=json"
        )
        resp = requests.get(wm_url, headers=headers, timeout=15)
        if resp.status_code == 200:
            pages = list(resp.json().get("query", {}).get("pages", {}).values())
            for page in pages[skip_index:] + pages[:skip_index]:
                info = page.get("imageinfo", [{}])[0]
                img_url = info.get("thumburl") or info.get("url")
                if not img_url:
                    continue
                img_resp = requests.get(img_url, headers=headers, timeout=20)
                if img_resp.status_code == 200 and len(img_resp.content) > 15000:
                    with open(out_path, "wb") as f:
                        f.write(img_resp.content)
                    if verify_decodable_image(out_path):
                        return out_path
    except Exception as e:
        print(f"Wikimedia backup note: {e}")

    return None


def build_animated_scene_clip(idx, img_path, seg_dur, out_clip, tight_crop=False):
    if not img_path or not os.path.exists(img_path):
        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", f"color=c=#0a111a:s=1080x1920:r=30:d={seg_dur:.3f}",
            "-vf", "noise=alls=18:allf=t+u,vignette=PI/3,setsar=1",
            "-c:v", "libx264", "-preset", "fast", "-crf", "22",
            "-pix_fmt", "yuv420p", out_clip
        ]
        subprocess.run(cmd, check=True)
        return out_clip

    frames = max(15, int(round(seg_dur * 30)))
    f_denom = max(frames - 1, 1)

    motions = [
        f"z='1.0+0.18*min(on/{f_denom},1)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
        f"z='1.18-0.18*min(on/{f_denom},1)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
        f"z='1.16':x='(iw-iw/zoom)*min(on/{f_denom},1)':y='ih/2-(ih/zoom/2)'",
        f"z='1.06+0.12*min(on/{f_denom},1)':x='(iw-iw/zoom)*(1-min(on/{f_denom},1))':y='ih/2-(ih/zoom/2)'",
    ]
    zp = motions[idx % len(motions)]

    extra_crop = "crop=1530:2720," if tight_crop else ""
    vf = (
        f"scale=2160:3840:force_original_aspect_ratio=increase,crop=2160:3840,"
        f"crop=1980:3520,{extra_crop}"
        f"zoompan={zp}:d={frames}:s=1080x1920:fps=30,"
        f"eq=brightness=-0.10:contrast=1.20:saturation=0.85,"
        f"colorbalance=bs=0.06:bm=0.03:rs=-0.04,vignette=PI/4,setsar=1"
    )
    cmd = [
        "ffmpeg", "-y", "-i", img_path,
        "-vf", vf, "-t", f"{seg_dur:.3f}",
        "-c:v", "libx264", "-preset", "fast", "-crf", "21",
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
    specs = build_scene_specs(scenes)
    base_seed = int(datetime.now().timestamp()) % 100000

    valid_images = []
    scene_images = []

    for i, ((_, _, seg_text), (prompt, stock_q)) in enumerate(zip(scenes, specs)):
        print(f"Scene {i+1}/{len(scenes)} [{seg_text[:45]}...] -> {prompt[:70]}...")
        out_img = f"scene_{i}.jpg"
        img_path = fetch_pollinations_image(prompt, out_img, base_seed + i * 37)
        if not img_path:
            print(f"Scene {i+1}: Using real photo backup for '{stock_q}'")
            img_path = fetch_stock_photo_backup(stock_q, out_img, skip_index=i % 4)
        if img_path:
            valid_images.append(img_path)
        scene_images.append(img_path)
        time.sleep(2.0)

    if not valid_images:
        fallback_img = fetch_stock_photo_backup("dark silhouette shadow", "fallback_base.jpg")
        if fallback_img:
            valid_images.append(fallback_img)

    scene_clips = []
    for i, ((s_start, s_end, _), img_path) in enumerate(zip(scenes, scene_images)):
        seg_dur = max(0.5, s_end - s_start)
        tight_crop = False
        if not img_path and valid_images:
            img_path = valid_images[i % len(valid_images)]
            tight_crop = True
        clip_path = build_animated_scene_clip(i, img_path, seg_dur, f"scene_{i}.mp4", tight_crop=tight_crop)
        scene_clips.append(clip_path)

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
