"""Render a personalized card. Requires Python 3, Pillow and FFmpeg."""
import argparse
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont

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
        if field.get("required"):
            value = values.get(field["key"], "")
            if not isinstance(value, str) or not value.strip() or len(value) > field["max"] or "\n" in value:
                raise ValueError(f"Invalid field: {field['key']}")
    note, = TEMPLATE["animation_layer"]["elements"]
    palette = TEMPLATE["animation_layer"]["palettes"]["classic"]
    greeting = Image.new("RGBA", (CANVAS["width"], CANVAS["height"]))
    for line in note["lines"]:
        text = line["text"] if "text" in line else values[line["key"]]
        draw_line(greeting, text, line["center"], line["size"], note["width"], palette["ink"])

    with TemporaryDirectory() as tmp:
        greeting.save(Path(tmp) / "greeting.png")
        segment = TEMPLATE["video_layer"]["segments"][0]
        cmd = [os.getenv("FFMPEG", "ffmpeg"), "-y", "-i", str(ROOT / segment["file"])]
        title = TEMPLATE["animation_layer"]["opening_title"]
        for overlay in (ROOT / title["file"], Path(tmp) / "greeting.png"):
            cmd += ["-loop", "1", "-framerate", str(CANVAS["fps"]), "-i", str(overlay)]
        graph = [
            f"[1:v]format=rgba,fade=t=out:st={title['fade_out_at']}:d={title['fade_out_duration']}:alpha=1[title]",
            f"[2:v]format=rgba,fade=t=in:st={note['appear']}:d={note['fade_in']}:alpha=1[note]",
            "[0:v][title]overlay=shortest=1[opening]",
            "[opening][note]overlay=shortest=1[v]",
        ]
        audio = TEMPLATE["audio_layer"]
        cmd += ["-i", str(ROOT / audio["bgm"]["default"])]
        graph.append("[3:a]aresample=48000,apad[music]")
        if values.get("voice"):
            cmd += ["-i", values["voice"]]
            voice = audio["voice"]
            start = voice["at"]
            end = start + voice["max"]
            gain = 10 ** (voice["duck_bgm_db"] / 20)
            graph += [
                f"[music]volume='if(between(t,{start},{end}),{gain},1)':eval=frame[ducked]",
                f"[4:a]aresample=48000,atrim=duration={voice['max']},adelay={round(start*1000)}:all=1[voice]",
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
