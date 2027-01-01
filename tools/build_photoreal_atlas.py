from PIL import Image, ImageOps, ImageEnhance, ImageFilter, ImageDraw
from pathlib import Path

root = Path(__file__).resolve().parents[1]
tex = root / 'assets' / 'game' / 'tex'
src = Path('/mnt/data/a_large_composite_image_of_urban_building_facades.png')
im = Image.open(src).convert('RGB')
assert im.size == (1024, 1536), im.size

# Build a 4-column x 6-row atlas matching the game's existing UV contract.
# Rows 0-2 are residential/commercial upper floors; rows 3-5 are shopfronts.
W, H = 3072, 2304
cell_w, cell_h = W // 4, H // 6
atlas = Image.new('RGB', (W, H), (190, 184, 170))
for row in range(6):
    for col in range(4):
        tile = im.crop((col*256, row*256, (col+1)*256, (row+1)*256))
        # Slightly widen each photographic facade to fit the game's wall UV ratio.
        tile = tile.resize((cell_w, cell_h), Image.Resampling.LANCZOS)
        tile = ImageEnhance.Color(tile).enhance(0.92)
        tile = ImageEnhance.Contrast(tile).enhance(1.06)
        # Very subtle edge-safe sharpening for distant mobile rendering.
        tile = tile.filter(ImageFilter.UnsharpMask(radius=1.2, percent=55, threshold=4))
        atlas.paste(tile, (col*cell_w, row*cell_h))

atlas_path = tex / 'city_facades_real.jpg'
atlas.save(atlas_path, 'JPEG', quality=94, optimize=True, progressive=True)

# Create a restrained photographic bump map: retain wall/window relief without
# turning shadows or printed details into excessive surface displacement.
gray = ImageOps.grayscale(atlas)
blur = gray.filter(ImageFilter.GaussianBlur(2.2))
# High-frequency relief blended with neutral mid-grey.
high = Image.blend(gray, blur, 0.58)
high = ImageEnhance.Contrast(high).enhance(0.72)
high = Image.blend(high, Image.new('L', high.size, 128), 0.28)
high.save(tex / 'city_facades_bump.jpg', 'JPEG', quality=90, optimize=True, progressive=True)

# Night emissive mask: shop interiors and illuminated windows glow softly,
# while masonry remains dark. The same atlas UV coordinates are preserved.
em = Image.new('RGB', atlas.size, (0,0,0))
pix = atlas.load(); ep = em.load()
for y in range(H):
    for x in range(W):
        r,g,b = pix[x,y]
        # Bright warm interior/window pixels only; suppress pale stone.
        warm = max(0, min(1, (r - 105) / 115)) * max(0, min(1, (g - 85) / 135))
        colorish = 1.0 if (r > b*1.04 and g > b*0.98) else 0.28
        v = int(105 * warm * colorish)
        if v > 10:
            ep[x,y] = (v, int(v*0.72), int(v*0.42))
em.save(tex / 'city_facades_emissive.jpg', 'JPEG', quality=88, optimize=True, progressive=True)

print('atlas', atlas.size, atlas_path.stat().st_size)
for name in ['city_facades_bump.jpg','city_facades_emissive.jpg']:
    p=tex/name; print(name, p.stat().st_size)
