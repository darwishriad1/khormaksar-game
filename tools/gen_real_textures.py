#!/usr/bin/env python3
"""Generate v4.0 photographic PBR textures from licensed real assets.
Sources: Poly Haven CC0 textures + Wikimedia Commons CC photos of Aden
(see assets/game/CREDITS.txt). Facade atlases follow the UV contract:
upper tile = 9m x 3.1m (3 windows), ground tile = 8m x 3.4m (2 shops).
Upper atlas: 3x3 = 9 Adeni variants. Ground atlas: 3x2 = 6 shop variants.
Emissive atlases: black background, lit windows/shop glass only.
"""
import os, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageOps

random.seed(43)
SRC = os.path.expanduser('~/workspace/khormaksar-real-assets')
OUT = os.path.expanduser('~/workspace/khormaksar-apk/assets/game/tex')
os.makedirs(OUT, exist_ok=True)
FONT = '/usr/share/fonts/truetype/noto/NotoKufiArabic-Bold.ttf'
FONT2 = '/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf'

def load(p): return Image.open(os.path.join(SRC, p)).convert('RGB')
def save(im, name, q=82):
    im.save(os.path.join(OUT, name), quality=q, optimize=True)
    print(name, im.size, os.path.getsize(os.path.join(OUT, name)) // 1024, 'KB')

beige = load('textures/beige_wall_001_diff_1k.jpg')
block = load('textures/concrete_block_wall_diff_1k.jpg')
pavement = load('textures/concrete_pavement_diff_1k.jpg')
shutter = load('textures/painted_metal_shutter_diff_1k.jpg')
maalla = load('wikimedia/maalla_plaza_facades.jpg')          # CC BY 3.0 الدياني
colonial = load('wikimedia/aden_street_colonial_facades.jpg')  # CC BY-SA 3.0 Jialiang Gao
bank = load('wikimedia/national_bank_aden_facade.jpg')       # CC BY-SA 4.0 Somayaalabdali

def tile(base, w, h, tint=None, bright=1.0):
    im = Image.new('RGB', (w, h))
    bw, bh = base.size
    for y in range(0, h, bh):
        for x in range(0, w, bw):
            im.paste(base, (x, y))
    if tint:
        im = Image.blend(im, Image.new('RGB', (w, h), tint), 0.45)
    if bright != 1.0:
        im = ImageEnhance.Brightness(im).enhance(bright)
    return im

def grime(im, n=26, alpha=46):
    ov = Image.new('RGBA', im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    w, h = im.size
    for _ in range(n):
        x = random.uniform(0, w); y0 = random.uniform(0, h * .3); ln = y0 + random.uniform(h * .25, h)
        d.rectangle([x, y0, x + random.uniform(3, 16), ln],
                    fill=(88, 70, 48, random.randint(14, alpha)))
    for _ in range(10):
        x, y = random.uniform(0, w), random.uniform(0, h)
        r = random.uniform(20, 90)
        d.ellipse([x - r, y - r * .4, x + r, y + r * .4], fill=(96, 78, 52, 22))
    return Image.alpha_composite(im.convert('RGBA'), ov).convert('RGB')

def window_crop(src, box, w, h, tint=None):
    c = src.crop(box).resize((w, h), Image.LANCZOS)
    if tint: c = Image.blend(c, Image.new('RGB', (w, h), tint), 0.18)
    return c

# real window units cropped from the Ma'alla Plaza photo (green glass + AC)
WIN_CROPS = [(1155, 278, 1320, 353), (900, 375, 1050, 443), (1388, 405, 1583, 480),
             (645, 480, 780, 540), (1155, 518, 1320, 585), (1388, 150, 1560, 215)]
AC_CROP = (1328, 270, 1395, 325)

def draw_window(cell, emis, x, y, w, h, style, lit):
    d = ImageDraw.Draw(cell); de = ImageDraw.Draw(emis)
    # recess shadow + frame
    d.rectangle([x - 7, y - 7, x + w + 7, y + h + 7], fill=(70, 60, 46))
    d.rectangle([x - 3, y - 3, x + w + 3, y + h + 3], fill=(238, 232, 218))
    if style == 'photo':
        cell.paste(window_crop(maalla, random.choice(WIN_CROPS), w, h), (x, y))
    elif style == 'arch':  # colonial arched window crop
        cell.paste(window_crop(colonial, (330, 620, 560, 980), w, h), (x, y))
    elif style == 'curtain':
        cell.paste(window_crop(maalla, random.choice(WIN_CROPS), w, h, (210, 225, 215)), (x, y))
        for i in range(0, w, 14):
            d.line([x + i, y, x + i, y + h], fill=(225, 232, 224), width=5)
    elif style == 'shuttered':
        cell.paste(shutter.resize((w, h)), (x, y))
    else:  # dark glass with sky reflection gradient
        for i in range(h):
            t = i / h
            d.line([x, y + i, x + w, y + i],
                   fill=(int(96 - 52 * t), int(138 - 62 * t), int(152 - 58 * t)))
        ov = Image.new('RGBA', cell.size, (0,0,0,0)); od = ImageDraw.Draw(ov)
        od.polygon([(x + 10, y + h), (x + w * .52, y), (x + w * .68, y), (x + w * .28, y + h)],
                  fill=(235, 244, 246, 70))
        cell.paste(Image.alpha_composite(cell.convert('RGBA'), ov).convert('RGB'), (0,0))
        d = ImageDraw.Draw(cell)
    d.rectangle([x, y, x + w, y + h], outline=(74, 66, 52), width=4)
    d.line([x + w // 2, y, x + w // 2, y + h], fill=(74, 66, 52), width=3)
    # sill
    d.rectangle([x - 9, y + h + 4, x + w + 9, y + h + 13], fill=(226, 218, 200))
    d.rectangle([x - 9, y + h + 13, x + w + 9, y + h + 17], fill=(120, 106, 84))
    if lit:
        for i in range(h):
            t = i / h
            de.line([x, y + i, x + w, y + i],
                    fill=(255, int(196 - 60 * t), int(110 - 50 * t)))
        de.rectangle([x, y, x + w, y + h], outline=(40, 26, 10), width=4)
        de.line([x + w // 2, y, x + w // 2, y + h], fill=(40, 26, 10), width=3)

def draw_ac(cell, x, y, w=64, h=48):
    cell.paste(window_crop(maalla, AC_CROP, w, h), (x, y))
    d = ImageDraw.Draw(cell)
    d.rectangle([x, y, x + w, y + h], outline=(90, 90, 86), width=2)
    d.rectangle([x + 3, y + h, x + w - 3, y + h + 7], fill=(60, 54, 44))

def draw_balcony(cell, x, y, w):
    d = ImageDraw.Draw(cell)
    d.rectangle([x - 14, y, x + w + 14, y + 12], fill=(214, 204, 184))       # slab
    d.rectangle([x - 14, y + 12, x + w + 14, y + 18], fill=(110, 98, 78))
    d.line([x - 12, y - 52, x + w + 12, y - 52], fill=(52, 50, 46), width=5)  # rail
    for i in range(9):
        bx = x - 12 + i * (w + 24) // 8
        d.line([bx, y - 52, bx, y], fill=(52, 50, 46), width=3)

UPPER_STYLES = [
    # (base, tint, window style, balcony, ac prob)
    (beige, (246, 238, 220), 'photo', False, .8),      # cream modern (Ma'alla-like)
    (beige, (238, 224, 196), 'curtain', True, .6),     # balconies + curtains
    (block, (232, 226, 214), 'glass', False, .7),      # concrete block white
    (beige, (244, 226, 178), 'photo', True, .5),       # pale yellow
    (colonial.crop((60, 40, 1080, 700)), None, 'baseonly', False, .15),  # colonial stone
    (beige, (228, 214, 200), 'shuttered', False, .9),  # shuttered + AC heavy
    (pavement, (240, 234, 222), 'glass', True, .6),    # aged white concrete
    (beige, (236, 210, 188), 'curtain', False, .75),   # warm beige
    (bank.crop((1260, 270, 1840, 590)), None, 'baseonly', False, .3),  # bank stone
]

def upper_cell(idx):
    W, H = 1024, 512
    base, tint, style, balcony, acp = UPPER_STYLES[idx]
    cell = tile(base.resize((512, 512)) if base.size[0] > 900 else base, W, H, tint)
    cell = grime(cell)
    emis = Image.new('RGB', (W, H), (0, 0, 0))
    d = ImageDraw.Draw(cell)
    d.rectangle([0, 0, W, 16], fill=(0, 0, 0))  # placeholder overwritten below
    # cornice top + slab line bottom (floor separation)
    cell.paste(tile(beige, W, 20, (252, 246, 232)), (0, 0))
    d = ImageDraw.Draw(cell)
    d.rectangle([0, 18, W, 24], fill=(130, 116, 92))
    d.rectangle([0, H - 22, W, H], fill=(150, 134, 108))
    d.rectangle([0, H - 26, W, H - 22], fill=(96, 84, 64))
    for i in range(3):
        x = 52 + i * 330; w = 226; y = 92; h = 216
        if style == 'baseonly':
            if random.random() < .6:
                de = ImageDraw.Draw(emis)
                de.rectangle([x + 20, y + 30, x + w - 20, y + h - 40], fill=(255, 190, 105))
        else:
            draw_window(cell, emis, x, y, w, h, style, lit=random.random() < .62)
        if balcony: draw_balcony(cell, x, y + h + 34, w)
        if random.random() < acp:
            draw_ac(cell, x + w - 58, y + h + 26)
        if random.random() < .3:  # satellite dish hint
            dx, dy = x + 16, y + h + 30
            d.ellipse([dx, dy, dx + 56, dy + 40], fill=(226, 228, 226), outline=(120, 122, 120), width=2)
            d.line([dx + 28, dy + 20, dx + 44, dy + 6], fill=(90, 92, 90), width=3)
    return cell, emis

SHOP_SIGNS = [
    ('الراشد سوبرماركت', '#0e6b7a'), ('مطعم جمال', '#8a3b1e'),
    ('الكريمي للصرافة', '#20503c'), ('سوبرماركت الخير', '#274b73'),
    ('مطعم الطويل', '#7a2e2e'), ('بهارات ومطاحن عادل', '#5c4a1e'),
    ('دلع كرشك', '#a03a5a'), ('معامل رمزي للتصوير', '#33424e'),
    ('مطعم الكورنيش', '#0e5a6b'), ('بقالة النور', '#3a6b2e'),
    ('حلويات عدن', '#8a5a1e'), ('مكتبة الأمل', '#4a3a7a'),
]

def ground_cell(idx):
    W, H = 1024, 512
    bases = [(beige, (244, 236, 218)), (block, (236, 230, 218)), (beige, (240, 226, 196)),
             (pavement, (238, 232, 220)), (beige, (232, 218, 200)), (block, (228, 220, 206))]
    base, tint = bases[idx]
    cell = grime(tile(base, W, H, tint), n=34, alpha=60)
    emis = Image.new('RGB', (W, H), (0, 0, 0))
    d = ImageDraw.Draw(cell); de = ImageDraw.Draw(emis)
    for i in range(2):
        x = 26 + i * 512; w = 460
        name, col = SHOP_SIGNS[idx * 2 + i]
        # sign band with real Arabic shop name
        d.rectangle([x, 18, x + w, 104], fill=col)
        d.rectangle([x, 104, x + w, 112], fill=(255, 211, 77))
        f = ImageFont.truetype(FONT, 52)
        while d.textlength(name, font=f) > w - 36 and f.size > 26:
            f = ImageFont.truetype(FONT, f.size - 4)
        d.text((x + w / 2, 62), name, font=f, fill='white', anchor='mm',
               direction='rtl', language='ar')
        de.rectangle([x, 18, x + w, 104], fill=(70, 52, 26))
        de.text((x + w / 2, 62), name, font=f, fill=(255, 214, 130), anchor='mm',
                direction='rtl', language='ar')
        kind = (idx + i) % 3
        if kind == 0:  # open glass shopfront with goods shelves
            for yy in range(128, H - 30):
                t = (yy - 128) / (H - 158)
                d.line([x, yy, x + w, yy], fill=(int(74 - 34 * t), int(104 - 44 * t), int(110 - 42 * t)))
            for s in range(3):
                sy = 210 + s * 86
                d.rectangle([x + 14, sy, x + w - 14, sy + 8], fill=(60, 50, 38))
                for b in range(9):
                    c = random.choice([(201, 79, 79), (79, 138, 201), (89, 176, 106),
                                       (224, 182, 79), (232, 226, 210), (160, 90, 160)])
                    bx = x + 24 + b * (w - 60) // 9
                    d.rectangle([bx, sy - 42, bx + 30, sy], fill=c)
            ov = Image.new('RGBA', cell.size, (0,0,0,0)); od = ImageDraw.Draw(ov)
            od.polygon([(x + 40, H - 30), (x + w * .48, 128), (x + w * .62, 128), (x + w * .32, H - 30)],
                      fill=(240, 248, 250, 52))
            cell.paste(Image.alpha_composite(cell.convert('RGBA'), ov).convert('RGB'), (0,0))
            d = ImageDraw.Draw(cell)
            # re-draw shelves over reflection lightly
            d.rectangle([x, 128, x + w, H - 30], outline=(62, 54, 42), width=6)
            d.line([x + w // 2, 128, x + w // 2, H - 30], fill=(62, 54, 42), width=5)
            for yy in range(128, H - 30):
                t = (yy - 128) / (H - 158)
                de.line([x, yy, x + w, yy], fill=(255, int(205 - 70 * t), int(125 - 60 * t)))
        elif kind == 1:  # closed painted metal shutter (real CC0 photo)
            cell.paste(shutter.resize((w, H - 158)), (x, 128))
            d = ImageDraw.Draw(cell)
            d.rectangle([x, 128, x + w, H - 30], outline=(70, 72, 74), width=6)
            d.rectangle([x + w // 2 - 40, H - 92, x + w // 2 + 40, H - 78], fill=(52, 54, 56))
        else:  # arched Adeni doorway (Ma'alla arcade crop) + door
            d.rectangle([x, 128, x + w, H - 30], fill=(226, 216, 196))
            for ax in (x + 40, x + w // 2 + 20):
                aw = w // 2 - 70
                d.pieslice([ax, 150, ax + aw, 150 + aw], 180, 360, fill=(52, 44, 36))
                d.rectangle([ax, 150 + aw // 2, ax + aw, H - 30], fill=(52, 44, 36))
                d.rectangle([ax + 14, 210, ax + aw - 14, H - 30], fill=(96, 70, 44))
                d.line([ax + aw // 2, 210, ax + aw // 2, H - 30], fill=(60, 42, 26), width=5)
                d.ellipse([ax + aw // 2 - 16, 330, ax + aw // 2 - 4, 342], fill=(220, 200, 150))
                d.ellipse([ax + aw // 2 + 4, 330, ax + aw // 2 + 16, 342], fill=(220, 200, 150))
            d.rectangle([x, 128, x + w, H - 30], outline=(96, 84, 64), width=6)
            de.rectangle([x + w * .3, 220, x + w * .7, H - 30], fill=(120, 84, 40))
    d.rectangle([0, H - 30, W, H], fill=(88, 76, 58))  # plinth / pavement edge
    return cell, emis

def atlas(cells, cols, rows, name, emis_name):
    cw, ch = cells[0][0].size
    A = Image.new('RGB', (cw * cols, ch * rows)); E = Image.new('RGB', (cw * cols, ch * rows))
    for i, (c, e) in enumerate(cells):
        A.paste(c, ((i % cols) * cw, (i // cols) * ch))
        E.paste(e, ((i % cols) * cw, (i // cols) * ch))
    save(A, name, 84)
    save(E.resize((A.size[0] // 2, A.size[1] // 2), Image.LANCZOS), emis_name, 80)
    bump = ImageOps.autocontrast(A.convert('L')).filter(ImageFilter.GaussianBlur(1.2))
    save(bump.resize((A.size[0] // 2, A.size[1] // 2), Image.LANCZOS).convert('RGB'),
         name.replace('.jpg', '_bump.jpg'), 78)

atlas([upper_cell(i) for i in range(9)], 3, 3, 'upper_atlas.jpg', 'upper_emis.jpg')
atlas([ground_cell(i) for i in range(6)], 3, 2, 'ground_atlas.jpg', 'ground_emis.jpg')

# ---- ground / road / coast PBR sets (Poly Haven CC0, resized) ----
def pbr(src_name, out_name, size=512, tint=None, bright=1.0):
    im = load('textures/' + src_name).resize((size, size), Image.LANCZOS)
    if tint: im = Image.blend(im, Image.new('RGB', (size, size), tint), 0.22)
    if bright != 1.0: im = ImageEnhance.Brightness(im).enhance(bright)
    save(im, out_name, 84)

pbr('asphalt_02_diff_1k.jpg', 'asphalt.jpg', 512, bright=0.92)
pbr('asphalt_02_nor_gl_1k.jpg', 'asphalt_n.jpg', 512)
pbr('asphalt_02_rough_1k.jpg', 'asphalt_r.jpg', 256)
pbr('concrete_pavement_diff_1k.jpg', 'pavement.jpg', 512, tint=(216, 206, 186))
pbr('concrete_pavement_nor_gl_1k.jpg', 'pavement_n.jpg', 512)
pbr('coast_sand_01_diff_1k.jpg', 'sand.jpg', 512, tint=(232, 214, 170))
pbr('coast_sand_01_nor_gl_1k.jpg', 'sand_n.jpg', 512)
pbr('dark_rock_diff_1k.jpg', 'rock.jpg', 512, tint=(150, 128, 104), bright=1.12)
pbr('dark_rock_nor_gl_1k.jpg', 'rock_n.jpg', 512)
pbr('concrete_pavement_diff_1k.jpg', 'roof.jpg', 512, tint=(176, 162, 142), bright=0.96)
pbr('beige_wall_001_diff_1k.jpg', 'wall.jpg', 256, tint=(240, 232, 214))

# ---- real photos: menu hero (Abyan aerial, Khormaksar), env sunset, credits thumb ----
hero = load('wikimedia/abyan_beach_aerial_khormaksar.jpg')
save(hero.resize((1280, 960), Image.LANCZOS), 'hero.jpg', 84)
env = load('wikimedia/aden_yemen_cc0.jpg')  # CC0 sunset over Aden sea
save(env.resize((1024, 512), Image.LANCZOS), 'env.jpg', 82)
print('done')
