"""Render a personalized card. Requires Python 3, Pillow and FFmpeg."""
import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent
TEMPLATE = json.loads((ROOT / "animation/template.json").read_text())
CANVAS = TEMPLATE["canvas"]


def draw_line(image, value, center, size, width, color):
    draw = ImageDraw.Draw(image)
    while True:
        font = ImageFont.truetype(str(ROOT / TEMPLATE["animation_layer"]["font"]), size)
        if draw.textlength(value, font=font) <= width:
            break
        size -= 1
    draw.text(center, value, font=font, fill=color, anchor="mm")


def render(values, output):
    for field in TEMPLATE["order_form"]:
        if field.get("required") and field.get("type") != "image":
            value = values.get(field["key"], "")
            if not isinstance(value, str) or not value.strip() or len(value) > field["max"] or "\n" in value:
                raise ValueError(f"Invalid field: {field['key']}")
    photo, note = TEMPLATE["animation_layer"]["elements"]
    palette = TEMPLATE["animation_layer"]["palettes"]["classic"]
    with Image.open(ROOT / TEMPLATE["animation_layer"]["fixed_title"]["file"]) as title:
        greeting = title.convert("RGBA")
    x, y, width, height = photo["rect"]
    draw = ImageDraw.Draw(greeting)
    draw.rounded_rectangle((x, y, x + width - 1, y + height - 1), radius=7,
                           fill="#fff8ea", outline="#cba566", width=2)
    with Image.open(values[photo["field"]]) as original:
        portrait = ImageOps.fit(ImageOps.exif_transpose(original).convert("RGB"),
                                (width - 16, height - 16), method=Image.Resampling.LANCZOS)
        greeting.paste(portrait, (x + 8, y + 8))
    for line in note["lines"]:
        text = line.get("prefix", "") + values[line["key"]]
        draw_line(greeting, text, line["center"], line["size"], note["width"], palette["ink"])

    with TemporaryDirectory() as tmp:
        greeting.save(Path(tmp) / "greeting.png")
        segment = TEMPLATE["video_layer"]["segments"][0]
        cmd = [os.getenv("FFMPEG", "ffmpeg"), "-y", "-i", str(ROOT / segment["file"])]
        cmd += ["-loop", "1", "-framerate", str(CANVAS["fps"]), "-i", str(Path(tmp) / "greeting.png")]
        track = TEMPLATE["animation_layer"]["tracking"]
        scale = f"min({track['scale_max']},{track['scale_start']}+{track['scale_per_second']}*max(0,t-{track['scale_at']}))"
        cx, cy = track["center"]
        width, height = CANVAS["width"], CANVAS["height"]
        graph = [
            f"[1:v]format=rgba,fade=t=in:st={note['appear']}:d={note['fade_in']}:alpha=1,"
            f"scale=w='2*trunc({width}*{scale}/2)':h='2*trunc({height}*{scale}/2)':eval=frame[note]",
            f"[0:v][note]overlay=x={cx}-w/2:y={cy}-h/2:shortest=1[v]",
        ]
        audio = TEMPLATE["audio_layer"]
        cmd += ["-i", str(ROOT / audio["bgm"]["default"])]
        graph.append("[2:a]aresample=48000,apad[music]")
        if values.get("voice"):
            cmd += ["-i", values["voice"]]
            voice = audio["voice"]
            start = voice["at"]
            end = start + voice["max"]
            gain = 10 ** (voice["duck_bgm_db"] / 20)
            graph += [
                f"[music]volume='if(between(t,{start},{end}),{gain},1)':eval=frame[ducked]",
                f"[3:a]aresample=48000,atrim=duration={voice['max']},adelay={round(start*1000)}:all=1[voice]",
                "[ducked][voice]amix=inputs=2:duration=first:normalize=0,alimiter[a]",
            ]
        else:
            graph.append("[music]anull[a]")
        cmd += ["-filter_complex", ";".join(graph), "-map", "[v]", "-map", "[a]",
                "-c:a", "aac", "-b:a", "160k"]
        cmd += ["-t", str(segment["dur"]), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output)]
        subprocess.run(cmd, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("config", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    render(json.loads(args.config.read_text()), args.output)
