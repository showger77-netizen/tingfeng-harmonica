"""Rasterize the shapes of assets/mark.svg at high resolution for app launchers."""
from pathlib import Path
from PIL import Image, ImageDraw

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
S = 48
size = (48*S, 48*S)
teal, ivory = '#16584c', '#faf8e8'
canvas = Image.new('RGBA', size)
ImageDraw.Draw(canvas).rounded_rectangle((S, S, 47*S, 47*S), 14*S, teal)
harp = Image.new('RGBA', size)
draw = ImageDraw.Draw(harp)
draw.rounded_rectangle((9*S, 16*S, 39*S, 32*S), 3*S, ivory)
draw.rectangle((10*S, 22*S, 38*S, 29*S), teal)
for x in [10, 15, 21, 27, 33, 38]:
    draw.rectangle(((x-1)*S, 21*S, (x+1)*S, 29*S), ivory)
draw.rounded_rectangle((11*S, 18*S, 25*S, 20*S), S, '#ec9b48')
canvas.alpha_composite(harp.rotate(14, Image.Resampling.BICUBIC))
for pixels in (192, 512):
    canvas.resize((pixels, pixels), Image.Resampling.LANCZOS).save(
        ASSETS / f'icon-{pixels}.png', optimize=True)
