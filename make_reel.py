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

# Optional: GitHub Secrets me GEMINI_API_KEY add karne par Gemini har scene ka custom prompt likhega
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

# Top header title jo poori reel me upar dikhega
TOP_BANNER_TEXT = "DARK PSYCHOLOGY"

# Deep & fast dark-psychology voice style
VOICE = "hi-IN-MadhurNeural"
VOICE_RATE = "+15%"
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

NUMBER_WORD_MAP = {
    "1": "1", "ek": "1", "one": "1", "pehla": "1", "first": "1",
    "2": "2", "do": "2", "two": "2", "doosra": "2", "second": "2",
    "3": "3", "teen": "3", "three": "3", "teesra": "3", "third": "3",
    "4": "4", "chaar": "4", "char": "4", "four": "4", "chautha": "4", "fourth": "4",
    "5": "5", "paanch": "5", "five": "5",
}

# Concrete visualizable scenes mapped to Hindi/Hinglish psychology concepts
VISUAL_CONCEPTS = [
    (["pair", "pairon", "feet", "foot", "shoe", "shoes", "direction", "bahar", "nikalna", "exit"],
     "low angle close up of dark dress shoes walking towards a glowing doorway in deep shadow, moody noir film still",
     "shoes walking shadow"),
    (["khamoshi", "silence", "silent", "chup", "teen second", "3 second", "sawal", "interrogat"],
     "dramatic noir silhouette of a man sitting under a single overhead spotlight in a dark interrogation room, tense shadows",
     "silhouette spotlight dark"),
    (["laughter", "hans", "hanste", "laugh", "group", "bheed", "crowd", "dost", "friend"],
     "dramatic low key portrait of a mysterious person glancing sideways in a dark smoky lounge, crimson and teal rim light",
     "man shadow portrait dark"),
    (["trust", "bharosa", "dekhta hai", "nazar", "eye", "eyes", "aankh", "aankhen", "gaze"],
     "extreme macro close up of piercing human eyes in deep darkness with subtle crimson and teal rim lighting",
     "human eye macro dark"),
    (["naam", "name", "alert", "brain", "dimag", "mind", "soch", "iq", "smart"],
     "cinematic silhouette of a human head with glowing red neural sparks inside the brain, dark moody noir background",
     "brain silhouette dark"),
    (["jhooth", "jhuth", "lie", "liar", "irade", "mask", "nakab", "dhokha", "fake", "asli"],
     "mysterious figure holding a cracked mask in dark smoky shadows, dramatic crimson and teal rim lighting",
     "mask shadow dark"),
    (["lip", "lips", "hoth", "dry", "lick", "mouth", "muh", "bol", "zuban"],
     "dramatic chiaroscuro side profile of a person face emerging from pitch black shadow, thriller movie lighting",
     "portrait shadow chiaroscuro"),
    (["time", "samay", "ghadi", "watch", "clock", "waqt", "late"],
     "macro close up of an antique dark mechanical pocket watch in moody smoke and shadows, dramatic rim light",
     "pocket watch dark"),
    (["yawn", "ubasi", "neend", "sleep", "tired", "thak", "raat", "night"],
     "lonely silhouette standing beside a rain streaked window at night with dark moody city bokeh",
     "rain window night dark"),
    (["aura", "dominate", "power", "powerful", "shakti", "attitude", "king", "boss", "jeet"],
     "confident dark suited silhouette walking through dramatic smoke with crimson backlight, alpha aura shot",
     "businessman silhouette smoke"),
    (["manipulat", "control", "chess", "chaal", "game", "trap", "jaal", "secret", "raaz"],
     "dark obsidian chess king piece standing over fallen pieces on a wet board, dramatic red rim light",
     "chess pieces dark"),
    (["fear", "darr", "stress", "anxiety", "overthink", "dukhi", "sad", "akela"],
     "shadowy figure sitting alone in a dark room with a single sharp beam of cold light cutting across the floor",
     "lonely silhouette dark room"),
]

FALLBACK_CONCEPTS = [
    ("mysterious hooded figure in a dark misty corridor, dramatic crimson and teal rim lighting, photorealistic", "hooded silhouette dark"),
    ("dramatic chiaroscuro statue face half submerged in pitch black shadow, moody noir cinematography", "statue shadow dark"),
    ("glowing red hourglass in a dark room with floating dust particles, cinematic macro photography", "hourglass dark"),
    ("dark stormy clouds and lightning over silent mountains at midnight, dramatic moody atmosphere", "dark storm night"),
    ("mysterious person standing under a flickering streetlamp in fog at night, noir thriller aesthetic", "streetlamp fog night"),
    ("close up of hands clasped in deep shadow with dramatic rim lighting, psychological thriller style", "hands shadow dark"),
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


def detect_trick_badges(all_words, total_dur):
    badges = []
    for idx in range(len(all_words) - 1):
        w_curr = re.sub(r"[^a-z0-9]", "", all_words[idx][2].lower())
        w_next = re.sub(r"[^a-z0-9]", "", all_words[idx + 1][2].lower())
        if w_curr in {"number", "trick", "rule", "point"} and w_next in NUMBER_WORD_MAP:
            num = NUMBER_WORD_MAP[w_next]
            label = f"TRICK  #{num}"
            if not badges or badges[-1][1] != label:
                badges.append((all_words[idx][0], label))

    events = []
    for idx, (start_t, label) in enumerate(badges):
        end_t = badges[idx + 1][0] if idx + 1 < len(badges) else total_dur
        if end_t - start_t > 0.5:
            events.append((start_t, end_t, label))
    return events


def build_visual_scenes(all_words, total_dur):
    if not all_words:
        return [(0.0, total_dur, "dark psychology mind control")]

    scenes = []
    seg_start = 0.0
    bucket_words = []
    min_seg = 3.6
    max_seg = 5.0

    for s, e, w in all_words:
        bucket_words.append(w)
        dur = e - seg_start
        clean_w = re.sub(r"[^a-z0-9]", "", w.lower())
        is_break = w.endswith(("।", ".", "!", "?", ",")) or clean_w in {"number", "trick", "rule"}
        if ((dur >= min_seg and is_break) or dur >= max_seg) and (total_dur - e) >= 2.0:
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
            "and 'search_query' (3 simple English dark moody photo keywords).\n\n"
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
                    return [(str(x["prompt"]).strip(), str(x.get("search_query", "dark silhouette shadow")).strip()) for x in items]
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
                score -= 2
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
            resp = requests.get(url, headers=headers, timeout=30)
            if resp.status_code == 200 and len(resp.content) > 12000:
                with open(out_path, "wb") as f:
                    f.write(resp.content)
                if verify_decodable_image(out_path):
                    return out_path
        except Exception as e:
            print(f"Pollinations attempt {idx+1} failed: {e}")
        time.sleep(1.5)
    return None


def fetch_unique_stock_photo(search_query, out_path, used_urls):
    headers = {"User-Agent": "PsychologyReelsBot/2.0 (https://github.com/iamshahjad/psychology-reels)"}
    queries_to_try = [search_query, "dark silhouette shadow", "dramatic portrait shadow", "dark night fog"]

    for q in queries_to_try:
        # 1. Openverse tall vertical photographs only
        try:
            ov_url = (
                f"https://api.openverse.org/v1/images/?q={quote(q)}"
                "&aspect_ratio=tall&category=photograph&mature=false&page_size=15"
            )
            resp = requests.get(ov_url, headers=headers, timeout=15)
            if resp.status_code == 200:
                for item in resp.json().get("results", []):
                    img_url = item.get("url")
                    if not img_url or img_url in used_urls:
                        continue
                    w, h = item.get("width") or 0, item.get("height") or 0
                    if w and h and w > h:
                        continue
                    used_urls.add(img_url)
                    img_resp = requests.get(img_url, headers=headers, timeout=18)
                    if img_resp.status_code == 200 and len(img_resp.content) > 15000:
                        with open(out_path, "wb") as f:
                            f.write(img_resp.content)
                        if verify_decodable_image(out_path):
                            return out_path
        except Exception as e:
            print(f"Openverse note ({q}): {e}")

        # 2. Wikimedia Commons fallback
        try:
            wm_url = (
                "https://commons.wikimedia.org/w/api.php?action=query&generator=search"
                f"&gsrsearch=filetype:bitmap+{quote(q)}&gsrnamespace=6&gsrlimit=12"
                "&prop=imageinfo&iiprop=url&iiurlwidth=1080&format=json"
            )
            resp = requests.get(wm_url, headers=headers, timeout=15)
            if resp.status_code == 200:
                for page in resp.json().get("query", {}).get("pages", {}).values():
                    info = page.get("imageinfo", [{}])[0]
                    img_url = info.get("thumburl") or info.get("url")
                    if not img_url or img_url in used_urls:
                        continue
                    used_urls.add(img_url)
                    img_resp = requests.get(img_url, headers=headers, timeout=18)
                    if img_resp.status_code == 200 and len(img_resp.content) > 15000:
                        with open(out_path, "wb") as f:
                            f.write(img_resp.content)
                        if verify_decodable_image(out_path):
                            return out_path
        except Exception as e:
            print(f"Wikimedia note ({q}): {e}")

    return None


def build_animated_scene_clip(idx, img_path, seg_dur, out_clip):
    if not img_path or not os.path.exists(img_path):
        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", f"color=c=#0a111a:s=1080x1920:r=30:d={seg_dur:.3f}",
            "-vf", "noise=alls=20:allf=t+u,vignette=PI/3,setsar=1",
            "-c:v", "libx264", "-preset", "fast", "-crf", "22",
            "-pix_fmt", "yuv420p", out_clip
        ]
        subprocess.run(cmd, check=True)
        return out_clip

    frames = max(15, int(round(seg_dur * 30)))
    f_denom = max(frames - 1, 1)

    # Punchy cinematic camera motion
    motions = [
        f"z='1.0+0.22*min(on/{f_denom},1)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
        f"z='1.22-0.22*min(on/{f_denom},1)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'",
        f"z='1.18':x='(iw-iw/zoom)*min(on/{f_denom},1)':y='ih/2-(ih/zoom/2)'",
        f"z='1.08+0.14*min(on/{f_denom},1)':x='(iw-iw/zoom)*(1-min(on/{f_denom},1))':y='ih/2-(ih/zoom/2)'",
    ]
    zp = motions[idx % len(motions)]

    vf = (
        f"scale=2160:3840:force_original_aspect_ratio=increase,crop=2160:3840,"
        f"crop=1980:3520,"
        f"zoompan={zp}:d={frames}:s=1080x1920:fps=30,"
        f"eq=brightness=-0.12:contrast=1.22:saturation=0.82,"
        f"colorbalance=bs=0.06:bm=0.03:rs=-0.04,"
        f"noise=alls=9:allf=t,"
        f"vignette=PI/4,fade=t=in:st=0:d=0.12:color=black,setsar=1"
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
    trick_badges = detect_trick_badges(all_words, audio_dur + 0.5)

    ass_header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Noto Sans,98,&H00FFFFFF,&H002626FF,&H00000000,&HB0000000,-1,0,0,0,100,100,1,0,1,9,5,2,70,70,450,1
Style: Header,Noto Sans,46,&H00FFFFFF,&H002626FF,&H001E1EE6,&HB0000000,-1,0,0,0,100,100,4,0,3,14,0,8,60,60,130,1
Style: TrickBadge,Noto Sans,50,&H00FFFFFF,&H002626FF,&H002020E8,&H002020E8,-1,0,0,0,100,100,3,0,3,16,0,2,60,60,615,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [ass_header]

    # Permanent Top Topic Banner
    lines.append(
        f"Dialogue: 2,0:00:00.00,{format_ass_time(audio_dur + 0.5)},Header,,0,0,0,,  {TOP_BANNER_TEXT}  "
    )

    # Dynamic Trick #1, #2, #3, #4 Pop-up Badges
    for start_t, end_t, label in trick_badges:
        badge_anim = r"{\fscx118\fscy118\t(0,110,\fscx100\fscy100)}  " + label + "  "
        lines.append(
            f"Dialogue: 2,{format_ass_time(start_t)},{format_ass_time(end_t)},TrickBadge,,0,0,0,,{badge_anim}"
        )

    # Main Punchy Captions
    for idx, (s, e, txt) in enumerate(chunks):
        next_s = chunks[idx + 1][0] if idx + 1 < len(chunks) else audio_dur
        end_time = max(e, next_s)
        styled_txt = style_caption_words(txt)
        pop_anim = r"{\fscx126\fscy126\t(0,80,\fscx100\fscy100)}" + styled_txt
        lines.append(
            f"Dialogue: 1,{format_ass_time(s)},{format_ass_time(end_time)},Default,,0,0,0,,{pop_anim}"
        )

    with open("captions.ass", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    return audio_dur, all_words


def build_mixed_audio(total_dur, cut_times):
    # 1. Rhythmic dark thriller pulse + sub-bass drone
    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"sine=frequency=55:sample_rate=44100:duration={total_dur:.2f}",
        "-f", "lavfi", "-i", f"sine=frequency=82.4:sample_rate=44100:duration={total_dur:.2f}",
        "-f", "lavfi", "-i", f"anoisesrc=color=brown:sample_rate=44100:duration={total_dur:.2f}",
        "-filter_complex",
        "[0:a]volume=0.45,tremolo=f=2.1:d=0.80[b1];"
        "[1:a]volume=0.22,tremolo=f=0.55:d=0.75[b2];"
        "[2:a]lowpass=f=160,volume=0.30[n1];"
        "[b1][b2][n1]amix=inputs=3:duration=first[out]",
        "-map", "[out]", "-ac", "2", "auto_bgm.wav"
    ], check=True)

    # 2. Single 0.35s cinematic whoosh + sub-thump SFX
    subprocess.run([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "sine=frequency=72:sample_rate=44100:duration=0.35",
        "-f", "lavfi", "-i", "anoisesrc=color=pink:sample_rate=44100:duration=0.35",
        "-filter_complex",
        "[0:a]afade=t=out:st=0.03:d=0.32,volume=0.85[sub];"
        "[1:a]lowpass=f=1200,highpass=f=250,afade=t=in:st=0:d=0.10,afade=t=out:st=0.12:d=0.23,volume=0.45[wh];"
        "[sub][wh]amix=inputs=2:duration=first[out]",
        "-map", "[out]", "-ac", "2", "sfx_hit.wav"
    ], check=True)

    # 3. Mix Voice + Dark BGM + Scene-Transition SFX
    cmd = [
        "ffmpeg", "-y",
        "-i", "voice.mp3",
        "-stream_loop", "-1", "-i", "auto_bgm.wav"
    ]
    filter_parts = [
        "[0:a]volume=1.35[va]",
        "[1:a]volume=0.26[ba]"
    ]
    mix_labels = ["[va]", "[ba]"]

    valid_cuts = [t for t in cut_times if 0.2 <= t <= (total_dur - 0.4)]
    for idx, t_sec in enumerate(valid_cuts):
        in_idx = idx + 2
        ms = int(round(t_sec * 1000))
        cmd.extend(["-i", "sfx_hit.wav"])
        filter_parts.append(f"[{in_idx}:a]adelay={ms}|{ms},volume=0.45[sfx{idx}]")
        mix_labels.append(f"[sfx{idx}]")

    filter_parts.append(f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:duration=first[aout]")
    cmd.extend([
        "-filter_complex", ";".join(filter_parts),
        "-map", "[aout]", "-t", f"{total_dur:.2f}",
        "-c:a", "aac", "-b:a", "128k", "mixed_audio.m4a"
    ])
    subprocess.run(cmd, check=True)
    return "mixed_audio.m4a"


def render_reel(audio_dur, all_words):
    total_dur = min(audio_dur + 0.5, 59.5)
    scenes = build_visual_scenes(all_words, total_dur)
    specs = build_scene_specs(scenes)
    base_seed = int(datetime.now().timestamp()) % 100000

    used_urls = set()
    scene_clips = []

    for i, ((s_start, s_end, seg_text), (prompt, stock_q)) in enumerate(zip(scenes, specs)):
        seg_dur = max(0.5, s_end - s_start)
        print(f"Scene {i+1}/{len(scenes)} [{seg_text[:40]}...]")
        out_img = f"scene_{i}.jpg"
        img_path = fetch_pollinations_image(prompt, out_img, base_seed + i * 41)
        if not img_path:
            print(f"Scene {i+1}: Fetching unique vertical dark photo for '{stock_q}'")
            img_path = fetch_unique_stock_photo(stock_q, out_img, used_urls)

        clip_path = build_animated_scene_clip(i, img_path, seg_dur, f"scene_{i}.mp4")
        scene_clips.append(clip_path)

    with open("clips.txt", "w", encoding="utf-8") as f:
        for c in scene_clips:
            f.write(f"file '{c}'\n")

    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "clips.txt", "-c", "copy", "merged_video.mp4"],
        check=True
    )

    cut_times = [s_start for (s_start, _, _) in scenes]
    mixed_audio = build_mixed_audio(total_dur, cut_times)

    # Captions + Top Banner + Trick Badges + Animated Bottom Red Progress Bar
    vf_final = (
        f"ass=captions.ass,"
        f"drawbox=x=0:y=ih-12:w='iw*min(t/{total_dur:.2f},1)':h=12:color=0xE61E1E@0.90:t=fill"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", "merged_video.mp4",
        "-i", mixed_audio,
        "-vf", vf_final,
        "-map", "0:v",
        "-map", "1:a",
        "-t", f"{total_dur:.2f}",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "22",
        "-pix_fmt", "yuv420p",
        "-c:a", "copy",
        "final_reel.mp4"
    ]
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    script = get_script()
    duration, word_timings = asyncio.run(generate_voice_and_subs(script))
    render_reel(duration, word_timings)
    print("Reel successfully generated: final_reel.mp4")
