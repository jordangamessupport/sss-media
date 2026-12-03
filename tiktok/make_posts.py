"""TikTok posts from the raw screen recordings: 1080x1920, 30 fps, TikTok-style text, game audio + a quiet music bed."""
import os, subprocess, sys, textwrap
from PIL import Image, ImageDraw, ImageFont

CLIPS = "/mnt/user-data/uploads/Games--Solar System Solitaire/App Store Art/clips"
CLIP = {'1': '1.MP4', '2': '2.mov', '3': '3.mov', '4': '4.MP4', '5': '5.mov', '6': '6.mov'}
MUSIC = "/mnt/user-data/outputs/preview/music.wav"
FONT = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
W, H = 1080, 1920
OUT = sys.argv[1]
B = os.path.join(OUT, "build"); os.makedirs(B, exist_ok=True)

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: print(r.stderr[-3000:]); raise SystemExit(1)

def text_png(text, path, y, size=68, maxw=960):
    """TikTok-style caption: white bold text with a black outline, centred; y = top of the block."""
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    font = ImageFont.truetype(FONT, size)
    lines = []
    for para in text.split("\n"):
        words, line = para.split(), ""
        for w in words:
            t = (line + " " + w).strip()
            if d.textlength(t, font=font) <= maxw: line = t
            else: lines.append(line); line = w
        lines.append(line)
    lh = int(size * 1.22)
    for i, ln in enumerate(lines):
        tw = d.textlength(ln, font=font)
        d.text(((W - tw) / 2, y + i * lh), ln, font=font, fill=(255, 255, 255, 255),
               stroke_width=max(4, size // 11), stroke_fill=(0, 0, 0, 255))
    im.save(path)

def piece(c, a, b, out):
    """One cut: the 1206x2622 recording fitted to 1920 high, on a blurred, darkened copy of itself."""
    src = os.path.join(CLIPS, CLIP[c])
    vf = (f"fps=30,split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:2,eq=brightness=-0.25[bg];"
          f"[b]scale=-2:{H}:flags=lanczos[fg];[bg][fg]overlay=(W-w)/2:0,setsar=1[v]")
    run(['ffmpeg', '-v', 'error', '-y', '-ss', str(a), '-to', str(b), '-i', src,
         '-filter_complex', vf, '-map', '[v]', '-map', '0:a?', '-c:v', 'libx264', '-crf', '14', '-preset', 'medium',
         '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-ar', '48000', '-ac', '2', out])
    # some recordings may lack audio: give every piece a track so concat lines up
    probe = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=index', '-of', 'csv=p=0', out], capture_output=True, text=True).stdout.strip()
    if not probe:
        tmp = out + ".a.mp4"
        run(['ffmpeg', '-v', 'error', '-y', '-i', out, '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo', '-shortest', '-c:v', 'copy', '-c:a', 'aac', tmp])
        os.replace(tmp, out)

def build(name, cuts, texts, music_db=-16):
    """cuts: [(clip, start, end)]; texts: [(text, start, end, y, size)] in output seconds."""
    parts, t = [], 0.0
    for i, (c, a, b) in enumerate(cuts):
        p = os.path.join(B, f"{name}_{i}.mp4"); piece(c, a, b, p); parts.append(p); t += b - a
    lst = os.path.join(B, f"{name}.txt"); open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
    body = os.path.join(B, f"{name}_body.mp4")
    run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', body])
    cmd = ['ffmpeg', '-v', 'error', '-y', '-i', body, '-stream_loop', '-1', '-i', MUSIC]
    pngs = []
    for k, (txt, a, b, y, size) in enumerate(texts):
        png = os.path.join(B, f"{name}_t{k}.png"); text_png(txt, png, y, size); pngs.append((png, a, b))
        cmd += ['-loop', '1', '-t', f'{t:.3f}', '-i', png]
    f, last = [], '0:v'
    for k, (png, a, b) in enumerate(pngs):
        f.append(f"[{last}][{2 + k}:v]overlay=0:0:enable='between(t,{a:.3f},{b:.3f})'[v{k}]"); last = f'v{k}'
    f.append(f"[{last}]format=yuv420p[vout]")
    f.append(f"[1:a]volume={music_db}dB,afade=t=in:d=0.4,afade=t=out:st={t - 0.6:.3f}:d=0.6[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[aout]")
    out = os.path.join(OUT, f"{name}.mp4")
    cmd += ['-filter_complex', ';'.join(f), '-map', '[vout]', '-map', '[aout]', '-t', f'{t:.3f}', '-r', '30',
            '-c:v', 'libx264', '-profile:v', 'high', '-crf', '18', '-preset', 'slow', '-pix_fmt', 'yuv420p',
            '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', out]
    run(cmd)
    print(name, f"{t:.1f}s")

TOP = 250   # clear of TikTok's top bar; the bottom ~20% and right edge hold TikTok's buttons

LAVA = 470    # over the landing scene picture (the planet's title sits above it, the score panel below)

# 1. "while they're out partying btw" (peaking format): the Sun board clearing itself
build("01_partying", [('4', 0.0, 5.2)],
      [("while they're out partying btw", 0, 5.2, LAVA, 72)])

# 2. "solitaire" vs "solitaire, but you have to land on Venus"
build("02_solitaire_vs", [('2', 0.3, 3.3), ('3', 9.0, 13.0)],
      [("solitaire", 0, 3.0, 930, 84),
       ("solitaire, but you have to land on Venus", 3.0, 7.0, LAVA, 70)])

# 3. POV: the game asks whether to land or get greedy
build("03_pov_land", [('3', 2.5, 8.6), ('3', 9.0, 12.0)],
      [("POV: 18 fuel left and the game asks if you're feeling lucky", 0, 6.1, 1320, 58),
       ("landed like a responsible adult", 6.1, 9.1, LAVA, 68)])

# 4. "genie, you have 4 wishes" (fresh format)
build("04_genie", [('1', 0.2, 2.0), ('1', 4.4, 6.4), ('5', 5.0, 7.2), ('4', 0.2, 2.6), ('6', 3.0, 5.4)],
      [("genie: you have 4 wishes", 0, 1.8, 1050, 72),
       ("wish 1: solitaire... in space", 1.8, 3.8, 930, 66),
       ("wish 2: every planet changes the rules", 3.8, 6.0, 1290, 62),
       ("wish 3: clear the board, upgrade the ship", 6.0, 8.4, 1290, 62),
       ("wish 4: unlock new ships", 8.4, 10.8, 950, 66)])
