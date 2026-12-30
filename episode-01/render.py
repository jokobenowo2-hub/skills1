#!/usr/bin/env python3
"""Render Episode 01 as a vertical MP4 with FFmpeg. No generated media or API key."""
import os, subprocess, json, pathlib, sys

audio = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "media/episode-01.mp3")
out = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else "episode-01.mp4")
if not audio.exists():
    raise SystemExit(f"Audio tidak ditemukan: {audio}")
probe = subprocess.check_output([
    "ffprobe","-v","error","-show_entries","format=duration",
    "-of","json",str(audio)
], text=True)
duration = float(json.loads(probe)["format"]["duration"])
font = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
tmp = pathlib.Path("episode-01/.render-tmp")
tmp.mkdir(parents=True, exist_ok=True)
# Scene cards are visual chapter markers, not word-timed subtitles.
cards = [
    ("USHUL FIQIH", "DARI MANA HUKUM SYARIAT DIKETAHUI?", 0.00, 0.13),
    ("ASHL", "DASAR TEMPAT SESUATU DIBANGUN", 0.13, 0.29),
    ("FAR' / FURU'", "CABANG YANG DIBANGUN DI ATAS DASAR", 0.29, 0.40),
    ("FIQIH", "MENGETAHUI HUKUM-HUKUM SYARIAT", 0.40, 0.59),
    ("USHUL FIQIH", "DALIL + METODE BERDALIL", 0.59, 0.77),
    ("ANALOGI SEDERHANA", "FIQIH = MASAKAN JADI  |  USHUL = RESEP", 0.77, 0.90),
    ("EPISODE 02", "TUJUH PEMBAGIAN HUKUM SYARIAT", 0.90, 1.00),
]
filters = [
    "drawbox=x=0:y=0:w=iw:h=ih:color=0x081321@0.22:t=fill",
    "drawbox=x=70:y=220:w=940:h=2:color=0xC9A45C@0.8:t=fill",
    "drawbox=x=70:y=1600:w=940:h=2:color=0xC9A45C@0.55:t=fill",
    f"drawtext=fontfile={font}:text='AL-WARAQAT  •  PENGANTAR':fontcolor=0xC9A45C:fontsize=27:x=(w-text_w)/2:y=125",
]
for i,(heading,sub,start,end) in enumerate(cards):
    hfile=tmp/f"h{i}.txt"; sfile=tmp/f"s{i}.txt"
    hfile.write_text(heading, encoding="utf-8"); sfile.write_text(sub, encoding="utf-8")
    t0=duration*start; t1=duration*end
    en=f"between(t,{t0:.3f},{t1:.3f})"
    filters.append(f"drawtext=fontfile={bold}:textfile='{hfile}':fontcolor=0xF4E7C8:fontsize=76:line_spacing=12:x=(w-text_w)/2:y=760-text_h:enable='{en}'")
    filters.append(f"drawtext=fontfile={font}:textfile='{sfile}':fontcolor=white:fontsize=34:line_spacing=12:box=1:boxcolor=0x102238@0.78:boxborderw=28:x=(w-text_w)/2:y=900:enable='{en}'")
filters.append("drawtext=fontfile="+font+":text='SERIAL BELAJAR USHUL FIQIH':fontcolor=0xC9A45C:fontsize=24:x=(w-text_w)/2:y=1715")
vf=",".join(filters)
cmd=[
 "ffmpeg","-y","-f","lavfi","-i",f"color=c=0x101D2D:s=1080x1920:r=30:d={duration:.3f}",
 "-i",str(audio),"-vf",vf,"-t",f"{duration:.3f}","-r","30",
 "-c:v","libx264","-preset","medium","-crf","20","-pix_fmt","yuv420p",
 "-c:a","aac","-b:a","192k","-shortest","-movflags","+faststart",str(out)
]
subprocess.run(cmd, check=True)
check=subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration:stream=codec_name,width,height","-of","json",str(out)],text=True)
print(json.dumps({"output":str(out),"audio_duration_seconds":round(duration,2),"probe":json.loads(check)},ensure_ascii=False,indent=2))
