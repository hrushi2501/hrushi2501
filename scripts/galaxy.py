"""Run with Pillow from the repository root to regenerate both README animations."""
from functools import lru_cache
from math import atan2, cos, sin, pi, exp, log, hypot
from pathlib import Path
import os
from random import Random

from PIL import Image, ImageDraw, ImageFont

SIZE = (900, 458)
CENTER = (431, 229)
FRAMES = 192
FRAME_MS = 50
COLORS = {
    'dark': '0d1117 304986 547ae1 74acff a9deff d5ebff 9184ef ff83ad efad68 ffe2ad fffaf1',
    'light': 'ffffff 9bafe0 465fb2 2152b0 005b91 163567 6244ad b11f58 a8531b 753c16 121e36',
}
rng = Random(2501)
fonts = [ImageFont.truetype(os.getenv('GALAXY_FONT', '/System/Library/Fonts/Menlo.ttc'), size)
         for size in (11, 13, 15, 19, 24)]


@lru_cache(None)
def glyph(char, size):
    mask = Image.new('L', (26, 26))
    draw = ImageDraw.Draw(mask)
    box = draw.textbbox((0, 0), char, font=fonts[size])
    draw.text((13-(box[2]+box[0])/2, 13-(box[3]+box[1])/2), char, 255, font=fonts[size])
    if char in '_-':
        # Center both strokes on the same row and keep highlights legible at half size.
        stroke = mask.crop(mask.getbbox()).resize((8 if char == '_' else 6, 2))
        mask = Image.new('L', (26, 26))
        mask.paste(stroke, (13-stroke.width//2, 12))
    return mask


def mark(image, x, y, char, size, color):
    left, top = round(x)-13, round(y)-13
    image.paste(color, (left, top, left+26, top+26), glyph(char, size))


def blend(a, b, weight):
    return tuple(round(x+(y-x)*weight) for x, y in zip(a, b))


def ridge(r):
    return 3.32*log(r) - .52 + .055*sin(15*r)


def project(r, angle):
    x, y = 302*r*cos(angle), 199*r*sin(angle)
    return CENTER[0]+.985*x+.173*y, CENTER[1]-.173*x+.985*y


def distribution():
    # A fixed grid keeps the horizontal strokes aligned as the arms sweep past.
    sky, disk = [], []
    for row in range(-20, 21):
        for col in range(-51, 56):
            x, y = col*8, row*11
            u, v = (.985*x-.173*y)/302, (.173*x+.985*y)/199
            r = hypot(u, v)
            px, py = CENTER[0]+x, CENTER[1]+y
            if rng.random() < .035:
                sky.append((px, py, rng.choice('..........+*'), rng.choice((2,5,10))))
            if not 0 < r < 1.13:
                continue
            theta = atan2(v, u)
            phase = theta-ridge(r)
            width = .19 + .029/r
            bulge = exp(-.5*(hypot(u, .82*v)/.113)**2)
            edge = min(1, (1.13-r)*5)
            disk.append((px, py, r, phase, width, bulge, edge, rng.random()))
    return sky, disk


sky, disk = distribution()


def draw_disk(frame, t, colors):
    # Half a turn exchanges the two arms, closing the loop without reversing.
    rotation = pi*t
    for x, y, r, phase, width, bulge, edge, grain in disk:
        angle = phase + rotation
        distance = (angle+pi/2)%pi-pi/2
        arm = exp(-.5*(distance/width)**2)
        filament = exp(-.5*((distance-.52)/.105)**2)
        dust = exp(-.5*((distance-.31)/.075)**2)
        # Broader diffuse disk, with knots of light along the main ridges.
        clumps = .84 + .16*cos(34*r + 2*angle)
        intensity = edge*(arm*clumps+.39*filament+.21*exp(-2*r))*(1-.87*dust)
        intensity *= (1-bulge)*(.58+.52*grain)
        if bulge > .06 and bulge > intensity*.85:
            char = '.' if grain < .32 else '-' if grain < .72 else '+'
            hue = 9 if grain > .63 else 8
            light = (.08+.78*bulge)*(.72+.28*grain)
            mark(frame, x, y, char, 1, blend(colors[0], colors[hue], light))
            continue
        if intensity < .055:
            continue
        # The brightest blue-white clusters trace the ridges. Small pockets
        # of pink emission sit within them, away from the faint interarm dust.
        if intensity < .16:
            hue = 1
        elif arm > .64 and abs(sin(19*r+2*angle)) < .16:
            hue = 7
        elif distance < -.11:
            hue = 6 if grain > .64 else 2
        else:
            hue = 4 if intensity > .60 else 3
        char = '.' if grain < .16 else '_' if grain < .8 else '-'
        if grain > .92 and intensity > .53:
            char, hue = '*', 10
        elif grain > .82 and intensity > .6:
            char, hue = '+', 5
        # Lift fine strokes on narrow screens while retaining dark dust lanes.
        strength = min(1, 1.52 * intensity**.72) * (1-.55*bulge)
        color = blend(colors[0], colors[hue], strength)
        mark(frame, x, y, char, 1, color)


# Opposite stars exchange places after half a turn, just like the two arms.
tracers = []
for _ in range(43):
    radius = rng.uniform(.14, 1.02)
    azimuth = ridge(radius) + rng.gauss(0, .17)
    # A softened flat rotation curve, rounded to half-turns so paired
    # tracers swap places or return home exactly at the loop boundary.
    half_turns = round(.91 / hypot(.18, radius))
    tracers.append((radius, azimuth, rng.choice('......+*'), half_turns))


def draw_background_objects(base, colors):
    # Quasar with two tapered jets.
    for direction in (-1, 1):
        for step in range(1, 6):
            offset = direction * step
            tint = blend(colors[0], colors[6], 1 - step/6)
            mark(base, 103+5*offset, 86-6*offset, '.', 2, tint)
        mark(base, 103+8*direction, 86, '-', 1, colors[7])
    mark(base, 103, 86, '*', 3, colors[10])

    # Compact blue neutron star with a narrow pair of polar beams.
    for direction in (-1, 1):
        for step in range(1, 4):
            offset = direction * step
            mark(base, 807+3*offset, 372+6*offset, '.', 1, colors[4-step])
    mark(base, 807, 372, '+', 3, colors[4])
    mark(base, 807, 372, '*', 1, colors[10])


def render(t, colors, base):
    frame = base.copy()
    draw_disk(frame, t, colors)
    for radius, azimuth, char, half_turns in tracers:
        tint = colors[9] if radius < .25 else colors[10]
        color = blend(colors[0], tint, min(.91, .32+radius))
        for arm in (0, pi):
            x, y = project(radius, azimuth + arm - half_turns*pi*t)
            mark(frame, x, y, char, 2, color)
    mark(frame, *CENTER, '*', 2, blend(colors[0], colors[9], .8))
    return frame


def export(theme):
    colors = [tuple(bytes.fromhex(c)) for c in COLORS[theme].split()]
    base = Image.new('RGB', SIZE, colors[0])
    for y in range(9, SIZE[1], 11):
        for x in range(23, SIZE[0]-22, 8):
            level = .13 + .09*cos(x*.027+y*.21) + .06*sin(x*.042-y*.06)
            if level > .085:
                mark(base, x, y, '_', 1, blend(colors[0], colors[1], level*.48))
    for x, y, char, hue in sky:
        mark(base, x, y, char, 1, colors[hue])
    draw_background_objects(base, colors)
    palette = Image.new('P',(1,1))
    shades = [blend(colors[0],c,i/16) for c in colors[1:] for i in range(1,17)]
    palette.putpalette(bytes(channel for color in [colors[0]]+shades for channel in color))
    frames = [render(i/FRAMES,colors,base).quantize(palette=palette,dither=Image.Dither.NONE)
              for i in range(FRAMES)]
    frames[0].save(Path('assets')/f'spiral-galaxy-{theme}.gif',save_all=True,
                   append_images=frames[1:],duration=FRAME_MS,loop=0,optimize=True)


if __name__ == '__main__':
    for name in COLORS:
        export(name)
