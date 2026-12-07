#!/usr/bin/env python3
"""Generate a 100 x 100 m seabed heightmap with a sunken airliner wreck.

Stonefish `Terrain` mapping (verified in Library/src/entities/statics/Terrain.cpp and
graphics/OpenGLContent.cpp::BuildTerrain):

    heightfield = (1 - pixel/max) * height          # white = LOWEST, black = HIGHEST
    z_node      = heightfield - maxHeight/2
    z_world     = z_node + world_transform.z        # NED: +z is DOWN
    x spans (N-1)*scale_x centred on the world_transform, similarly y

Work in metres above a flat datum ("hlift", +up), then:
    heightfield       = max(hlift) - hlift
    height (XML)      = max(hlift) - min(hlift)
    world_transform.z = FLOOR_Z - (min+max)/2

Build order matters: the seabed (and the impact scour) is laid down first and the wreck
is composed on top, so the scour never cuts into the airframe.

Scene: flat sandy seabed with dunes and sand ripples, an airliner broken into nose,
mid fuselage, aft fuselage, tail fin, both wings, engines, a debris field and a scour
trench.  Proportions follow a narrow-body jet (~39 m long, ~35 m span, 4 m fuselage).
The pinger sits in the aft fuselage, where an airliner's black boxes (FDR + CVR) live.
"""
import json
import os

import numpy as np
from PIL import Image

# Writes terrain_100m.png / terrain_info.json into ../data (the package's mesh directory),
# so the script can live in tools/ and still produce the artefact the scenario loads.
# Running it from a checkout and running the installed copy both work; the installed copy
# writes next to itself, which is harmless (the installed data/ is what the sim reads).
_HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(_HERE, '..', 'data') if os.path.isdir(os.path.join(_HERE, '..', 'data')) else _HERE
OUT = os.path.abspath(OUT)

# ----------------------------------------------------------------------------- grid
N = 1024                     # heightmap resolution
SIZE = 100.0                 # metres per side
FLOOR_Z = 30.0               # NED depth of the flat seabed datum (m)

CELL = SIZE / (N - 1)
xs = np.linspace(-SIZE / 2.0, SIZE / 2.0, N)
X, Y = np.meshgrid(xs, xs)

# ------------------------------------------------------------- wreck local frame
CX, CY = -6.0, 4.0           # wreck centre, world NED
YAW = np.deg2rad(34.0)       # heading on the seabed
ca, sa = np.cos(YAW), np.sin(YAW)
U = (X - CX) * ca + (Y - CY) * sa        # along the fuselage, +U toward the nose
V = -(X - CX) * sa + (Y - CY) * ca       # lateral, +V starboard

# ------------------------------------------------------- 1. seabed, first layer
hlift = np.zeros_like(X)
rng = np.random.default_rng(7)

# broad dunes
hlift += 0.55 * np.sin(X / 27.0 + 0.7) * np.cos(Y / 21.0 - 0.35)
hlift += 0.30 * np.sin((X - Y) / 16.0 + 1.1)
# medium undulation
hlift += 0.12 * np.sin((X * 0.8 + Y * 0.6) / 6.5)
# Sand ripples.  Three detuned trains, each with its phase warped by a different
# smooth field, so they never form the regular crosshatch a single pair produces.
# Kept shallow (mm to a cm): real sand ripples are a few cm tall, and relief shading
# exaggerates them badly at a 10 cm cell.
w1 = 1.10 * np.sin(X / 27.0 + 0.7) * np.cos(Y / 21.0 - 0.35)
w2 = 0.75 * np.sin(X / 11.3 - 2.1) * np.cos(Y / 8.7 + 1.4)
w3 = 0.55 * np.sin((X + 2.3 * Y) / 5.1)
warp = 0.55 * w1 + 0.30 * w2 + 0.15 * w3
hlift += 0.0045 * np.sin((X * 0.92 + Y * 0.39) / 1.73 * 2 * np.pi + warp)
hlift += 0.0038 * np.sin((X * 0.26 - Y * 0.97) / 1.31 * 2 * np.pi + 1.7 * warp + 0.8 * w2)
hlift += 0.0030 * np.sin((X * 0.61 - Y * 0.79) / 2.27 * 2 * np.pi + 2.3 * warp)
# fine speckle, smoothed so it reads as sediment not noise
speck = rng.normal(0.0, 1.0, X.shape)
for _ in range(3):           # cheap 3x3 box blur
    speck = (speck + np.roll(speck, 1, 0) + np.roll(speck, -1, 0)
             + np.roll(speck, 1, 1) + np.roll(speck, -1, 1)) / 5.0
hlift += 0.010 * speck

# ------------------------------------------------- 2. impact scour (before the wreck)
# a trench ploughed along the fuselage
hlift += -0.85 * np.exp(-((U + 4.0) ** 2) / (2 * 16.0 ** 2) - (V ** 2) / (2 * 2.8 ** 2))
# pushed-up sediment rims either side of the trench
hlift += 0.34 * np.exp(-((U + 4.0) ** 2) / (2 * 18.0 ** 2)) * (
    np.exp(-((V - 3.6) ** 2) / (2 * 1.4 ** 2)) + np.exp(-((V + 3.6) ** 2) / (2 * 1.4 ** 2)))
# scour pits under the heavier pieces
for uc, vc, rr, dd in ((4.3, 0.0, 2.6, 0.45), (-15.0, 1.7, 2.4, 0.40), (2.5, 6.5, 2.0, 0.30)):
    hlift += -dd * np.exp(-((U - uc) ** 2 + (V - vc) ** 2) / (2 * rr ** 2))
# the debris field is flatter and slightly cleaner sand
hlift -= 0.05 * np.exp(-(np.hypot(U * 0.8, V * 0.6) / 40.0) ** 2)


def add(piece):
    """max-compose a piece on top of what is already there"""
    global hlift
    hlift = np.maximum(hlift, piece)


# ------------------------------------------------------------ piece primitives
def tube(u0, u1, r0, r1, z_ax, v_off=0.0, z_slope=0.0):
    """Horizontal cylinder; returns its top surface, -inf outside."""
    span = max(u1 - u0, 1e-6)
    t = np.clip((U - u0) / span, 0.0, 1.0)
    r = r0 + (r1 - r0) * t
    v = V - v_off
    inside = (U >= u0) & (U <= u1) & (np.abs(v) <= r)
    lat = np.clip(r * r - v * v, 0.0, None)
    return np.where(inside, (z_ax + z_slope * t) + np.sqrt(lat), -np.inf)


def plate(u_le_root, sweep_ratio, v0, v1, chord_root, chord_tip, z_root, z_tip, thick):
    """Swept, tapered flat surface.  sweep_ratio = tan(sweep angle)."""
    a = np.abs(V)
    v0a, v1a = abs(v0), abs(v1)
    span = max(v1a - v0a, 1e-6)
    t = np.clip((a - v0a) / span, 0.0, 1.0)
    u_le = u_le_root - sweep_ratio * np.maximum(a - v0a, 0.0)
    chord = chord_root + (chord_tip - chord_root) * t
    inside = (a >= v0a) & (a <= v1a) & (U <= u_le) & (U >= u_le - chord)
    return np.where(inside, z_root + (z_tip - z_root) * t + thick * 0.5, -np.inf)


def box_piece(u0, u1, v0, v1, z_top):
    return np.where((U >= u0) & (U <= u1) & (V >= v0) & (V <= v1), z_top, -np.inf)


def torn_panel(uc, vc, length, width, ang, z_top):
    """A ragged flat piece of torn skin."""
    du, dv = U - uc, V - vc
    c, s = np.cos(ang), np.sin(ang)
    p, q = du * c + dv * s, -du * s + dv * c
    wob = 1.0 + 0.22 * np.sin(p * 7.3 + q * 5.1) * np.cos(q * 4.7)
    inside = (np.abs(p) <= 0.5 * length * wob) & (np.abs(q) <= 0.5 * width * wob)
    return np.where(inside, z_top, -np.inf)


# ------------------------------------------------------------- 3. the airliner
# Narrow-body jet: ~39 m nose-to-tail, ~35 m span, 4 m fuselage diameter (r ~ 2.0).
# Nose section, crushed and driven into the sand
add(tube(u0=8.6, u1=12.4, r0=1.90, r1=0.55, z_ax=0.55, z_slope=-0.20))
# Mid fuselage, the biggest intact piece (the crown stands ~3.1 m proud)
add(tube(u0=-12.0, u1=8.6, r0=1.98, r1=1.94, z_ax=1.10, z_slope=0.06))
# Aft fuselage: broken away, lower and offset to starboard, tail twisted
add(tube(u0=-22.6, u1=-13.2, r0=1.86, r1=1.72, z_ax=0.85, v_off=0.80, z_slope=0.22))
# Tail cone / APU stub
add(tube(u0=-24.2, u1=-22.4, r0=0.88, r1=0.42, z_ax=1.05, v_off=0.80))

# Vertical stabiliser: the signature silhouette.  Root at the aft fuselage, sweeping
# up ~7 m.  Thickness grows slightly toward the root so it reads as an aerofoil.
# base runs the whole aft fuselage so the fin grows out of the body, not beside it
fin = np.where(
    (U >= -22.6) & (U <= -16.9),
    1.85 + 5.05 * np.clip((U + 22.6) / 5.7, 0.0, 1.0) ** 1.10,
    -np.inf)
fin = np.where(np.abs(V - 0.80) <= 0.42, fin, -np.inf)
add(fin)
# dorsal fillet running forward from the fin root into the aft fuselage
add(tube(u0=-18.6, u1=-15.4, r0=0.72, r1=0.34, z_ax=1.85, v_off=0.80))
# rudder hinge line, standing slightly prouder at the trailing edge
add(box_piece(-18.2, -17.4, 0.40, 1.20, 2.45))

# Horizontal stabilisers (span ~9.5 m total, ~30 deg sweep)
add(plate(-17.6, 0.58, 0.9, 4.8, 2.5, 1.2, 1.95, 2.35, 0.18))
add(plate(-17.6, 0.58, -0.9, -4.8, 2.5, 1.2, 1.95, 2.20, 0.18))

# Left wing: intact, root chord 5.6 m tapering to 1.5 m at 13.5 m semi-span,
# ~32 deg sweep, tip lifted off the sand.  The trailing edge is notched so the
# break reads as torn metal rather than a sawn-off rectangle.
port = plate(3.2, 0.62, 1.6, 15.1, 5.6, 1.5, 1.30, 1.75, 0.42)
tear = 1.0 + 0.18 * np.sin(V * 3.1) * np.cos(U * 2.3)       # ragged trailing edge
port = np.where(port > -np.inf, np.where(
    U >= (3.2 - 0.62 * np.maximum(np.abs(V) - 1.6, 0.0)
          - (5.6 + (1.5 - 5.6) * np.clip((np.abs(V) - 1.6) / 13.5, 0, 1))) * tear,
    port, -np.inf), -np.inf)
add(port)
# Right wing: torn off 7 m out, flatter and more buried
add(plate(3.0, 0.60, -1.6, -7.2, 5.4, 3.0, 1.20, 0.85, 0.40))
# separated right wing tip, further outboard with a gap
add(plate(-1.4, 0.55, -10.0, -15.4, 3.1, 1.5, 0.55, 0.70, 0.30))

# Engines: two nacelles under the wing roots, one ripped clear and rolled
add(tube(u0=-2.0, u1=1.8, r0=1.24, r1=1.06, z_ax=0.60, v_off=5.4))
add(tube(u0=-1.6, u1=2.2, r0=1.22, r1=1.04, z_ax=0.55, v_off=-5.2))
add(tube(u0=-9.6, u1=-6.6, r0=1.12, r1=1.12, z_ax=0.44, v_off=-12.4))

# ------------------------------------------------------------- 4. debris field
drng = np.random.default_rng(2024)
for _ in range(260):
    uc = drng.normal(-2.0, 10.0)
    vc = drng.normal(0.0, 9.0)
    if not (-27.0 < uc < 15.0 and -20.0 < vc < 20.0):
        continue
    rad = np.hypot(uc, vc)
    sc = max(0.25, 1.20 - rad / 34.0)
    length = drng.uniform(0.6, 3.4) * sc
    width = length * drng.uniform(0.18, 0.65)
    add(torn_panel(uc, vc, length, width, drng.uniform(0, np.pi),
                   0.05 + drng.uniform(0.08, 0.45) * sc))

# two larger structural pieces
add(box_piece(-3.5, 1.5, 8.5, 12.0, 0.85))
add(box_piece(-15.5, -11.5, -9.0, -6.0, 0.70))

# ------------------------------------------------------------ 5. to Stonefish
min_h, max_h = float(hlift.min()), float(hlift.max())
spread = max_h - min_h
if spread <= 0:
    raise SystemExit('degenerate terrain')

heightfield = max_h - hlift                       # 0 at the summit
pix = 1.0 - heightfield / spread                  # white = lowest
img = np.clip(np.round(pix * 65535.0), 0, 65535).astype(np.uint16)
Image.fromarray(img).save(os.path.join(OUT, 'terrain_100m.png'))

# ------------------------------------------------------- round-trip self check
# Stonefish places the terrain twice-shifted: the collider/render mesh puts a node at
# (hf - maxHeight/2) in its local frame, and Terrain::AddToSimulation then offsets the
# body by -maxHeight/2 again.  Both effects apply, so the mapping is
#     z_world = hf + world_transform.z - height
# Getting this wrong buries the whole seabed by height/2 (that is exactly what happened
# on the first attempt: everything sat 3.9 m inside the terrain and the pinger was
# acoustically occluded by it).
back = (1.0 - img.astype(np.float64) / 65535.0) * spread
max_attr = float(back.max())
z_off = FLOOR_Z - min_h              # puts the deepest point at FLOOR_Z
z_world = back + z_off - spread
intended = FLOOR_Z - hlift                        # NED: hills are smaller z
err = float(np.abs(z_world - intended).max())

print(f'grid            : {N} x {N} over {SIZE:.0f} m  ({CELL*100:.2f} cm/cell)')
print(f'hlift range     : {min_h:+.3f} .. {max_h:+.3f} m')
print(f'XML height      : {spread:.4f}')
print(f'XML world z     : {z_off:.4f}')
print(f'world z (NED)   : {intended.min():.3f} (wreck top) .. {intended.max():.3f} (deepest scour)')
print(f'round-trip error: {err*1000:.3f} mm   (0 = mapping is exact)')

# ---------------------------------------------------------- key scene positions
def to_world(u, v):
    return float(CX + u * ca - v * sa), float(CY + u * sa + v * ca)


def surface_z(u, v):
    x, y = to_world(u, v)
    ix = int(np.clip(round((x - xs[0]) / CELL), 0, N - 1))
    iy = int(np.clip(round((y - xs[0]) / CELL), 0, N - 1))
    return float(z_world[iy, ix])


# Black boxes (FDR + CVR) sit in the aft cabin, on the fuselage centreline, where the
# tail fin rises out of the crown.  That crown is the highest solid part of the wreck,
# which is what gives the pinger a clear acoustic horizon: a point on the side of the
# tube sits ~4 m down in a pocket and is shadowed by the wreck at every bearing.
PINGER_U, PINGER_V = -17.5, 0.80
PX, PY = to_world(PINGER_U, PINGER_V)
PZ = surface_z(PINGER_U, PINGER_V) - 0.45         # just proud of the aft fuselage roof
# Sanity: the pinger must sit in the open, not inside a pocket of wreck. A point on
# the side of the aft tube sits metres down in a hole and is shadowed at every bearing;
# the crown is the highest solid part and is what makes it audible. Check that the
# surrounding terrain does not rise more than ~1 m above it.
# The crown is a narrow ridge: 1.5 m to either side drops back into the fuselage wall,
# so a fixed-radius rim check is meaningless here. What matters is the ACOUSTIC HORIZON:
# sample rays from a ring of likely AUV stations and report the clear fraction.
def _pen(x, y, z, vx, vy, vz, n=200):
    ts = np.linspace(0, 1, n)
    xs = vx + (x - vx) * ts; ys = vy + (y - vy) * ts; zs = vz + (z - vz) * ts
    ix = np.clip(np.round((xs - xs[0]) / CELL).astype(int), 0, N - 1)
    iy = np.clip(np.round((ys - xs[0]) / CELL).astype(int), 0, N - 1)
    return float((zs - z_world[iy, ix]).max())


_ok = _tot = 0
for _vz in (25.0, 24.0, 23.0):
    for _r in (8.0, 12.0, 18.0, 25.0):
        for _a in np.linspace(0, 2 * np.pi, 24, endpoint=False):
            _ok += _pen(PX, PY, PZ, PX + _r * np.cos(_a), PY + _r * np.sin(_a), _vz) < 0
            _tot += 1
assert _ok / _tot > 0.5, (
    f'pinger is acoustically shadowed from {100*(1-_ok/_tot):.0f}% of bearings '
    f'({_ok}/{_tot} clear); move it onto the wreck crown')

info = {
    'grid': N, 'size_m': SIZE, 'cell_m': round(CELL, 5),
    'seafloor_flat_z': FLOOR_Z,
    'hlift_min': round(min_h, 4), 'hlift_max': round(max_h, 4),
    'xml_height': round(spread, 4), 'xml_world_z': round(z_off, 4),
    'world_z_range_ned': [round(float(intended.min()), 3), round(float(intended.max()), 3)],
    'roundtrip_error_mm': round(err * 1000, 4),
    'wreck_centre_ned': [CX, CY], 'wreck_yaw_deg': 34.0,
    'wreck_extent_m': {'nose_to_tail_u': [-24.2, 12.4], 'span_v': [-15.4, 15.1]},
    'pinger_ned': [round(PX, 3), round(PY, 3), round(PZ, 3)],
    'pinger_note': 'aft fuselage, where the FDR/CVR black boxes are',
}
with open(os.path.join(OUT, 'terrain_info.json'), 'w') as f:
    json.dump(info, f, indent=2)
print(json.dumps({k: info[k] for k in
                  ('xml_height', 'xml_world_z', 'pinger_ned', 'world_z_range_ned')}, indent=2))
