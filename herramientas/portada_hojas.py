# Portada de Ilustración de naturaleza (index.html): dos hojas de dibujos escaneadas, enteras (con su borde rasgado),
# la de la derecha un poco sobre la de la izquierda, un poco giradas y con sombra suave, sobre el fondo de la página (4:3, como las tarjetas).
# Uso: python3 herramientas/portada_hojas.py recursos/ilustracion-naturaleza-01.webp recursos/ilustracion-naturaleza-02.webp recursos/ilustracion-naturaleza-portada.webp
# El fondo del escáner (blanco azulado) se separa del papel (cálido) por su color.
# Además de la portada completa guarda cada hoja (con su sombra) en una capa transparente del mismo tamaño,
# <salida>-hoja-1.webp y -hoja-2.webp: en index.html se apilan y al pasar el mouse cada una se mueve un poco.
import sys
import numpy as np
from PIL import Image, ImageFilter

def hoja(ruta):
    im = Image.open(ruta).convert('RGB'); a = np.asarray(im).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    fondo = (b - r >= -2) & (a.mean(-1) > 165)          # el escáner: blanco azulado; el papel es cálido
    m = Image.fromarray(((~fondo) * 255).astype('uint8')).filter(ImageFilter.GaussianBlur(1.2))
    im.putalpha(m)
    return im.crop(m.getbbox())

W, H = 1200, 900
lienzo = Image.new('RGBA', (W, H), (255, 255, 254, 255))
hojas = [hoja(sys.argv[1]), hoja(sys.argv[2])]
alto = int(H * 0.84)
xs, giros, dy = [W * 0.29, W * 0.685], [6.0, -2.0], [8, -24]
capas = []
sombras = [(6, 10), (-7, 9)]   # la de la derecha proyecta su sombra sobre la de la izquierda
for h, x, gi, d, (sx, sy) in zip(hojas, xs, giros, dy, sombras):
    h = h.resize((int(h.width * alto / h.height), alto), Image.LANCZOS).rotate(gi, expand=True, resample=Image.BICUBIC)
    sombra = Image.new('RGBA', h.size, (40, 40, 50, 0)); sombra.putalpha(h.getchannel('A').point(lambda v: v * 0.35))
    sombra = sombra.filter(ImageFilter.GaussianBlur(10))
    px, py = int(x - h.width / 2), int(H / 2 - h.height / 2 + d)
    lienzo.alpha_composite(sombra, (px + sx, py + sy)); lienzo.alpha_composite(h, (px, py))
    capa = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    capa.alpha_composite(sombra, (px + sx, py + sy)); capa.alpha_composite(h, (px, py))
    capas.append(capa)
lienzo.convert('RGB').save(sys.argv[3], 'WEBP', quality=86)
for i, capa in enumerate(capas, 1):
    capa.save(sys.argv[3].replace('.webp', f'-hoja-{i}.webp'), 'WEBP', quality=86)
