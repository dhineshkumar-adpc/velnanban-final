"""ui/assets/icon.ico -> MSIX-க்கு வேண்டிய Assets PNG logos.
pip install pillow
Run: python make_store_logos.py
உங்க icon.ico உள்ள படத்தை (murugan படம் இருந்தா அதையும்) base-ஆ வச்சு
நடுவுல வைச்சு, Store கேட்கிற exact pixel size-க்கு pad/resize செய்யும்."""
from pathlib import Path
from PIL import Image

SRC = Path("ui/assets/icon.ico")       # வேற படம் வச்சா இங்க மாத்து (எ.கா ui/assets/murugan.png)
OUT = Path("assets")
OUT.mkdir(exist_ok=True)

# (filename, square canvas size, logo size inside it) — Store இந்த exact pixel அளவுகளை எதிர்பார்க்கும்
SIZES = {
    "Square44x44Logo.png":   (44, 44, 32),
    "Square150x150Logo.png": (150, 150, 110),
    "StoreLogo.png":         (50, 50, 38),
    "Wide310x150Logo.png":   (310, 150, 110),   # இது rectangle; logo நடுவுல
}

base = Image.open(SRC).convert("RGBA")
# icon.ico-ல பல sizes இருக்கும்; மிகப்பெரிய ஒண்ணு எடு
if getattr(base, "n_frames", 1) > 1:
    base.seek(0)
largest = max(Image.open(SRC).convert("RGBA").resize((s, s)) for s in (256,))
src_img = base if base.size[0] >= 256 else base.resize((256, 256), Image.LANCZOS)

for name, (cw, ch, logo) in SIZES.items():
    canvas = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))   # transparent background
    icon = src_img.resize((logo, logo), Image.LANCZOS)
    canvas.paste(icon, ((cw - logo) // 2, (ch - logo) // 2), icon)
    canvas.save(OUT / name)
    print("wrote", OUT / name, canvas.size)
