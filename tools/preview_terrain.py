#!/usr/bin/env python3
"""Render a hillshade preview of the generated wreck terrain so it can be checked by eye."""
import json
import os

import numpy as np
from PIL import Image

# Reads terrain_100m.png / terrain_info.json from ../data (as written by
# make_wreck_terrain.py, and where the scenario loads them from). Previews go to a
# "terrain_preview" subdirectory so they never mix with the shipped meshes.
_HERE = os.path.dirname(os.path.abspath(__file__))
_DATA = os.path.join(_HERE, '..', 'data')
HERE = os.path.abspath(_DATA if os.path.isdir(_DATA) else _HERE)
_OUT = os.path.join(HERE, 'terrain_preview')
os.makedirs(_OUT, exist_ok=True)
info = json.load(open(os.path.join(HERE, 'terrain_info.json')))

img = np.array(Image.open(os.path.join(HERE, 'terrain_100m.png'))).astype(np.float64)
spread = info['xml_height']
z = (1.0 - img / 65535.0) * spread      # heightfield it will read, 0..spread (+up)

cell = info['cell_m']
gy, gx = np.gradient(z * -1.0, cell)    # NED: height up = z down, so negate for relief
# hillshade from the north-west
az, alt = np.deg2rad(315.0), np.deg2rad(35.0)
slope = np.pi / 2.0 - np.arctan(np.hypot(gx, gy))
aspect = np.arctan2(-gx, gy)
shade = (np.sin(alt) * np.sin(slope)
         + np.cos(alt) * np.cos(slope) * np.cos(az - aspect))
shade = np.clip(shade, 0, 1)

# height tint: low sand -> lighter, wreck/wreck-high -> pale
lo, hi = float(z.min()), float(z.max())
t = (z - lo) / max(hi - lo, 1e-9)
rgb = np.stack([
    0.42 + 0.45 * t,          # R
    0.40 + 0.44 * t,          # G
    0.30 + 0.46 * t,          # B  (wreck reads brighter/greyer)
], axis=-1)
rgb = rgb * (0.35 + 0.75 * shade)[..., None]
rgb = np.clip(rgb, 0, 1)

out = (rgb * 255).astype(np.uint8)
Image.fromarray(out).save(os.path.join(_OUT, 'hillshade.png'))

# annotated overview (subsampled) with the pinger and wreck axes marked
small = Image.fromarray(out).resize((600, 600), Image.LANCZOS)
small.save(os.path.join(_OUT, 'hillshade_small.png'))

px, py, pz = info['pinger_ned']
S = info['size_m']
def to_px(x, y, n=600):
    return int((x + S / 2) / S * n), int((y + S / 2) / S * n)

arr = np.array(small)
ix, iy = to_px(px, py)
for dx in range(-6, 7):
    for dy in range(-6, 7):
        if dx * dx + dy * dy <= 36:
            xx, yy = ix + dx, iy + dy
            if 0 <= xx < 600 and 0 <= yy < 600:
                arr[yy, xx] = [255, 40, 40]
Image.fromarray(arr).save(os.path.join(_OUT, 'annotated.png'))

print(f'wrote {_OUT}/hillshade.png (1024), hillshade_small.png, annotated.png')
print(f'z (heightfield, +up) range 0..{hi:.2f} m ; relief shading from NW')
print(f'pinger marked at pixel {to_px(px, py)} in the 600px preview')
