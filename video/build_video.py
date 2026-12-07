"""把 team 视频素材拼成一条成片。

用法：
    1. 把素材按下面的名字放进 video/raw/
    2. python video/build_video.py            # 合成
    3. 成片在 video/final/food-manager-demo.mp4

每个片段支持三种情况：
    - 只有视频（video），原声保留
    - 视频 + 单独配音（video + voice），用配音替换原声
    - 只有配音（voice + card），用一张卡片当画面，长度自动等于配音长度
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "raw"
ASSETS = ROOT / "assets"
FINAL = ROOT / "final"
OUT = FINAL / "food-manager-demo.mp4"

FFMPEG = shutil.which("ffmpeg") or r"C:\Users\曹祥泰\.local\bin\ffmpeg.exe"
FFPROBE = shutil.which("ffprobe") or str(Path(FFMPEG).with_name("ffprobe.exe"))

W, H, FPS = 1920, 1080, 30

# 顺序即成片顺序；文件名找不到的片段会被跳过并提示
SEGMENTS = [
    {"id": "01_intro", "video": "01_intro.mp4", "owner": "陈英凯豪"},
    {"id": "02_demo", "video": "02_demo.mp4", "owner": "曹祥泰"},
    {"id": "03_xue", "video": "03_xue.mp4", "voice": "03_xue_voice.m4a",
     "card": "card_xue.png", "owner": "薛丁铭"},
    {"id": "04_wu", "video": "04_wu.mp4", "voice": "04_wu_voice.m4a",
     "card": "card_wu.png", "owner": "吴昊阳"},
    {"id": "05_git", "video": "05_git.mp4", "owner": "曹祥泰"},
    {"id": "06_outro", "video": "06_outro.mp4", "owner": "陈英凯豪"},
]


def run(args: list[str]) -> None:
    proc = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise RuntimeError(f"命令失败: {' '.join(args[:6])} …\n{proc.stderr[-2000:]}")


def duration(path: Path) -> float:
    proc = subprocess.run(
        [FFPROBE, "-v", "error", "-show_entries", "format=duration",
         "-of", "json", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return float(json.loads(proc.stdout)["format"]["duration"])


def has_audio(path: Path) -> bool:
    proc = subprocess.run(
        [FFPROBE, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
         "-of", "json", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return bool(json.loads(proc.stdout).get("streams"))


def still_clip(png: Path, seconds: float, out: Path) -> None:
    """静止图 → 指定时长的无声片段。"""
    run([FFMPEG, "-y", "-loop", "1", "-i", str(png), "-t", f"{seconds:.3f}",
         "-vf", f"scale={W}:{H}:force_original_aspect_ratio=decrease,"
                f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=0x0F1B2D,fps={FPS},format=yuv420p",
         "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "20", str(out)])


def normalize(seg: dict, out: Path) -> float:
    """把一个片段统一到 1080p30 + 立体声 AAC，返回时长。"""
    video = RAW / seg["video"] if seg.get("video") and (RAW / seg["video"]).exists() else None
    voice = RAW / seg["voice"] if seg.get("voice") and (RAW / seg["voice"]).exists() else None

    if video is None and voice is None:
        raise FileNotFoundError(f"{seg['id']}: 找不到素材")

    scale = (f"scale={W}:{H}:force_original_aspect_ratio=decrease,"
             f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps={FPS},format=yuv420p")

    if video is not None:
        if voice is not None:                      # 视频 + 外挂配音
            run([FFMPEG, "-y", "-i", str(video), "-i", str(voice),
                 "-vf", scale,
                 "-map", "0:v:0", "-map", "1:a:0",
                 "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                 "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                 "-shortest", str(out)])
        else:                                      # 只用视频原声；没有音轨就补静音
            if has_audio(video):
                run([FFMPEG, "-y", "-i", str(video), "-vf", scale,
                     "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                     "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                     str(out)])
            else:
                dur = duration(video)
                run([FFMPEG, "-y", "-i", str(video),
                     "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
                     "-vf", scale, "-map", "0:v:0", "-map", "1:a:0", "-t", f"{dur:.3f}",
                     "-c:v", "libx264", "-preset", "medium", "-crf", "20",
                     "-c:a", "aac", "-b:a", "192k", str(out)])
    else:                                          # 只有配音 → 卡片当画面
        card = ASSETS / seg["card"]
        dur = duration(voice)
        run([FFMPEG, "-y", "-loop", "1", "-i", str(card), "-i", str(voice),
             "-vf", f"{scale}", "-map", "0:v:0", "-map", "1:a:0", "-t", f"{dur:.3f}",
             "-c:v", "libx264", "-preset", "medium", "-crf", "20",
             "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", str(out)])
    return duration(out)


def main() -> int:
    FINAL.mkdir(parents=True, exist_ok=True)
    if not RAW.exists():
        print(f"素材目录不存在：{RAW}")
        return 1

    # 固定在 video/_work 里工作：临时目录用 mkdtemp 会带 0700 的 DACL，
    # 在沙箱里 ffmpeg 反而写不进去，所以用普通目录 + 固定文件名。
    tmp = ROOT / "_work"
    tmp.mkdir(exist_ok=True)
    for old in tmp.glob("*.mp4"):
        old.unlink(missing_ok=True)
    for old in tmp.glob("list.txt"):
        old.unlink(missing_ok=True)
    parts: list[Path] = []
    total = 0.0

    # 片头卡 2.5 秒
    title = ASSETS / "title.png"
    if title.exists():
        clip = tmp / "00_title.mp4"
        still_clip(title, 2.5, clip)
        parts.append(clip)
        total += 2.5

    for i, seg in enumerate(SEGMENTS, start=1):
        try:
            clip = tmp / f"{seg['id']}.mp4"
            dur = normalize(seg, clip)
        except FileNotFoundError as exc:
            print(f"跳过 {exc}")
            continue
        except RuntimeError as exc:
            print(f"失败 {seg['id']}: {exc}")
            return 2
        parts.append(clip)
        total += dur
        print(f"  + {seg['id']:<10} {dur:6.2f}s  ({seg['owner']})")

    # 片尾 References 5 秒
    refs = ASSETS / "references.png"
    if refs.exists():
        clip = tmp / "99_references.mp4"
        still_clip(refs, 5.0, clip)
        parts.append(clip)
        total += 5.0

    if not parts:
        print("没有任何素材，先往 video/raw/ 里放文件")
        return 1

    listing = tmp / "list.txt"
    listing.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")

    run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
         "-c:v", "libx264", "-preset", "medium", "-crf", "20",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(OUT)])

    print(f"\n成片：{OUT}")
    print(f"时长：{duration(OUT):.1f}s（预计 {total:.1f}s）")
    for leftover in tmp.glob("*.mp4"):
        leftover.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
