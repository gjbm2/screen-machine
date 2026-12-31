"""Join the five 3 s pieces into the card's clip; compare.jpg: the film's frames above ours at the same spacing."""
import json, os, shutil, subprocess
from PIL import Image, ImageDraw, ImageFont
T = '/tmp/claude-1000/s/881950641706/scratchpad/goldfish-3/'
C = '/mnt/c/Users/Greg/sm-aquarium/review/goldfish-2-clip/'
K = '/mnt/c/Users/Greg/sm-aquarium/assets/goldfish/motion/rounds/'
if os.path.exists(C + 'clip.mp4') and not os.path.exists(K + 'card1_grey_clip.mp4'):
    shutil.copy(C + 'clip.mp4', K + 'card1_grey_clip.mp4'); shutil.copy(C + 'compare.jpg', K + 'card1_grey_compare.jpg')
open(T + 'k.txt', 'w').write(''.join(f"file '{T}k{n}.mp4'\n" for n in range(1, 6)))
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', T + 'k.txt', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', '-preset', 'slow', '-movflags', '+faststart', '-threads', '1', T + 'clip.mp4'], check=True)
film = ['300.6', '301.0', '301.4', '301.8', '302.2', '302.6', '304', '306', '308', '310', '312', '314.0']
ours = [float(f) - 300.6 for f in film]
W, H = 400, 225
f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 16)
out = Image.new('RGB', (W * 6, 4 * H + 60), (20, 20, 22)); d = ImageDraw.Draw(out)
d.text((6, 4), "The film (5:00.6 on), above; ours (the same spacing from the clip's start), below", fill=(255, 226, 150), font=f)
for n, (a, b) in enumerate(zip(film, ours)):
    im = Image.open(f'{T}ff/f_{a}.jpg').convert('RGB').resize((W, H))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{b:.2f}', '-i', T + 'clip.mp4', '-frames:v', '1', T + 'cf.png'], check=True)
    us = Image.open(T + 'cf.png').convert('RGB').resize((W, H))
    x, y = W * (n % 6), 30 + (n // 6) * 2 * H
    out.paste(im, (x, y)); out.paste(us, (x, y + H))
out.save(T + 'compare.jpg', quality=90)
shutil.copy(T + 'clip.mp4', C + 'clip.mp4'); shutil.copy(T + 'compare.jpg', C + 'compare.jpg')
json.dump({"view": "goldfish", "title": "Goldfish browsing", "question": "Does this move like a real goldfish?", "media": [{"file": "clip.mp4", "caption": ""}]}, open(C + 'card.json', 'w'))
print(os.path.getsize(C + 'clip.mp4') / 1e6, 'MB')
