"""Render a personalized card. Requires Python 3, Pillow and FFmpeg."""
import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter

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
    frame = Image.new("RGBA", (width, height), "#fffdf6")
    with Image.open(values[photo["field"]]) as original:
        portrait = ImageOps.fit(ImageOps.exif_transpose(original).convert("RGB"),
                                (width - 24, width - 24), method=Image.Resampling.LANCZOS)
        frame.paste(portrait, (12, 12))
    frame = frame.rotate(photo["rotation"], resample=Image.Resampling.BICUBIC, expand=True)
    x += (width - frame.width) // 2
    shadow = Image.new("RGBA", greeting.size, (37, 22, 20, 0))
    opacity = Image.new("L", greeting.size)
    opacity.paste(frame.getchannel("A").point(lambda alpha: round(alpha * .24)), (x + 3, y + 7))
    shadow.putalpha(opacity.filter(ImageFilter.GaussianBlur(8)))
    greeting.alpha_composite(shadow)
    greeting.alpha_composite(frame, (x, y))
    for line in note["lines"]:
        text = line.get("prefix", "") + values[line["key"]]
        draw_line(greeting, text, line["center"], line["size"], note["width"], palette["ink"])

    with TemporaryDirectory() as tmp:
        greeting.save(Path(tmp) / "greeting.png")
        segment = TEMPLATE["video_layer"]["segments"][0]
        cmd = [os.getenv("FFMPEG", "ffmpeg"), "-y", "-i", str(ROOT / segment["file"])]
        cmd += ["-loop", "1", "-framerate", str(CANVAS["fps"]), "-i", str(Path(tmp) / "greeting.png")]
        graph = [
            f"[1:v]format=rgba,fade=t=in:st={note['appear']}:d={note['fade_in']}:alpha=1[note]",
            "[0:v][note]overlay=shortest=1[v]",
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
