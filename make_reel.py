import asyncio
import os
import subprocess
from datetime import datetime, timedelta, timezone
import edge_tts
import pandas as pd

SHEET_CSV_URL = "https://docs.google.com/spreadsheets/d/e/2PACX-1vTOGm9EL60tmmo-8wcSZk0BA2Mm1KF4j4GGAjGxcvdYh1YUKRnt1XCR0NpESlwhVc5KASgh6kp-flyJ/pub?output=csv"

# Male voice: "hi-IN-MadhurNeural" | Female voice: "hi-IN-SwaraNeural"
VOICE = "hi-IN-MadhurNeural"


def get_script():
    df = pd.read_csv(SHEET_CSV_URL)
    df.columns = [c.strip().lower() for c in df.columns]
    df = df.dropna(subset=["script"])

    ist_now = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    today_str = ist_now.strftime("%Y-%m-%d")

    matched = df[df["date"].astype(str).str.strip() == today_str]
    if not matched.empty:
        return str(matched.iloc[0]["script"]).strip()
    return str(df.iloc[0]["script"]).strip()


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


async def generate_voice_and_subs(script_text):
    try:
        communicate = edge_tts.Communicate(script_text, VOICE, rate="+4%", boundary="WordBoundary")
    except TypeError:
        communicate = edge_tts.Communicate(script_text, VOICE, rate="+4%")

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

    chunks = []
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

        for i in range(0, len(all_words), 3):
            group = all_words[i:i + 3]
            c_start = group[0][0]
            c_end = group[-1][1]
            c_text = " ".join(w[2] for w in group).upper()
            chunks.append((c_start, c_end, c_text))
    else:
        words = script_text.split()
        total_groups = max(1, (len(words) + 2) // 3)
        step = audio_dur / total_groups
        for idx, i in enumerate(range(0, len(words), 3)):
            c_text = " ".join(words[i:i + 3]).upper()
            chunks.append((idx * step, (idx + 1) * step, c_text))

    ass_header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Noto Sans,72,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,6,3,5,60,60,100,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [ass_header]
    for idx, (s, e, txt) in enumerate(chunks):
        next_s = chunks[idx + 1][0] if idx + 1 < len(chunks) else audio_dur
        end_time = max(e, next_s)
        clean_txt = txt.replace("{", "").replace("}", "")
        pop_anim = r"{\fscx118\fscy118\t(0,90,\fscx100\fscy100)}" + clean_txt
        lines.append(
            f"Dialogue: 0,{format_ass_time(s)},{format_ass_time(end_time)},Default,,0,0,0,,{pop_anim}"
        )

    with open("captions.ass", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    return audio_dur


def render_reel(audio_dur):
    total_dur = min(audio_dur + 0.6, 59.5)
    has_music = os.path.exists("music.mp3")

    vf = (
        "scale=1080:1920:force_original_aspect_ratio=increase,"
        "crop=1080:1920,"
        "eq=brightness=-0.14:contrast=1.08,"
        "ass=captions.ass"
    )

    cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", "bg.mp4", "-i", "voice.mp3"]

    if has_music:
        cmd.extend(["-stream_loop", "-1", "-i", "music.mp3"])
        af = "[1:a]volume=1.25[v];[2:a]volume=0.14[m];[v][m]amix=inputs=2:duration=first[aout]"
    else:
        af = "[1:a]volume=1.25[aout]"

    cmd.extend([
        "-filter_complex", f"[0:v]{vf}[vout];{af}",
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
    ])

    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    script = get_script()
    duration = asyncio.run(generate_voice_and_subs(script))
    render_reel(duration)
    print("Reel successfully generated: final_reel.mp4")
