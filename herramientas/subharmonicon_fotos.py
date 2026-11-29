# Subharmonicon estilo escáner 3D de baja fidelidad / modelado 2010:
# volúmenes simples cuyas caras son recortes de una foto, con la perspectiva corregida.
# Foto: herramientas/fotos/subharmonicon.jpg (fondo naranjo, vista desde adelante a la izquierda).
# Uso (desde la raíz del portafolio):
#   python3 herramientas/subharmonicon_fotos.py herramientas/fotos recursos/subharmonicon.glb
# Para revisar las texturas: agregar un tercer argumento con una carpeta y se guardan ahí como PNG.
import io, json, struct, sys
import numpy as np
from PIL import Image

FOTOS, SALIDA = sys.argv[1], sys.argv[2]
REVISAR = sys.argv[3] if len(sys.argv) > 3 else None

def coef(dst, src):
    """Coeficientes de PIL PERSPECTIVE: puntos de salida (dst) -> puntos de la foto (src)."""
    A, B = [], []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); B.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); B.append(v)
    return np.linalg.solve(np.array(A, float), np.array(B, float)).tolist()

def rectificar(img, quad, w, h):  # quad: arriba-izq, arriba-der, abajo-der, abajo-izq
    return img.transform((w, h), Image.PERSPECTIVE, coef([(0, 0), (w, 0), (w, h), (0, h)], quad), Image.BICUBIC)

def jpg(img, calidad=84):
    b = io.BytesIO(); img.save(b, 'JPEG', quality=calidad); return b.getvalue()

# --- medidas (m) ---
W = 0.304              # ancho del panel (60HP)
G = 0.013              # grosor de cada lateral de madera
D = 0.125              # profundidad
HF, HB = 0.04, 0.09    # alto adelante / atrás
CH, CZ = 0.035, 0.015  # chaflán trasero inferior: empieza a esta altura y llega al suelo CZ hacia adelante
M = 0.004              # cuánto sobresalen los laterales
# perfil lateral (z, y), z+ = adelante. Los índices importan: 0 = frente, 1 = panel
perfil = [(D / 2, 0), (D / 2, HF), (-D / 2, HB), (-D / 2, CH), (-D / 2 + CZ, 0)]
perfil_madera = [(D / 2 + M, 0), (D / 2 + M, HF + M), (-D / 2 - M, HB + M), (-D / 2 - M, CH), (-D / 2 + CZ, 0)]

# --- texturas desde la foto (coordenadas en píxeles de la foto) ---
foto = Image.open(f'{FOTOS}/subharmonicon.jpg').convert('RGB')
# panel: atrás-izq, atrás-der, adelante-der, adelante-izq
panel = rectificar(foto, [(508, 762), (1592, 436), (1900, 772), (782, 1210)], 2048, 864)
# frente negro: arriba-izq, arriba-der, abajo-der, abajo-izq
frente = rectificar(foto, [(784, 1218), (1898, 780), (1856, 902), (788, 1342)], 1024, 128)
# lateral de madera, en coordenadas del perfil: la textura cubre z ∈ [-D/2-M, D/2+M], y ∈ [0, HB+M]
TW, TH = 512, 384
def px(z, y): return ((z + D / 2 + M) / (D + 2 * M) * TW, (1 - y / (HB + M)) * TH)
madera = foto.transform((TW, TH), Image.PERSPECTIVE, coef(
    [px(-D / 2 - M, HB + M), px(D / 2 + M, HF + M), px(D / 2 + M, 0), px(-D / 2 - M, CH)],
    [(472, 760), (754, 1204), (729, 1363), (496, 976)]), Image.BICUBIC)

# --- geometría ---
prims = {}
def agregar(mat, P, N, UV, I):
    p = prims.setdefault(mat, [[], [], [], []])
    base = sum(len(x) for x in p[0])
    p[0].append(np.array(P, float)); p[1].append(np.array(N, float)); p[2].append(np.array(UV, float)); p[3].append(np.array(I) + base)

def cara(mat, pts, n, uvs):
    pts = np.array(pts, float); I = []
    for k in range(1, len(pts) - 1):  # abanico (caras convexas)
        t = [0, k, k + 1]
        if np.dot(np.cross(pts[k] - pts[0], pts[k + 1] - pts[0]), n) < 0: t = [0, k + 1, k]
        I += t
    agregar(mat, pts, [n] * len(pts), uvs, I)

def prisma(x0, x1, prof, mat_lados, uv_lado, borde, especiales={}):
    """Extruye el perfil entre x0 y x1. especiales[k] = (material, uvs) para la cara del borde k;
    sus puntos van ordenados izq-final, der-final, der-inicio, izq-inicio (arriba-izq de la imagen primero)."""
    for k in range(len(prof)):
        (z1, y1), (z2, y2) = prof[k], prof[(k + 1) % len(prof)]
        n = np.array([0, z2 - z1, -(y2 - y1)]); n /= np.linalg.norm(n)
        if np.dot(n, [0, (y1 + y2) / 2 - HB / 2.5, (z1 + z2) / 2]) < 0: n = -n
        mat, uvs = especiales.get(k, borde)
        cara(mat, [[x0, y2, z2], [x1, y2, z2], [x1, y1, z1], [x0, y1, z1]], n, uvs)
    for x, s in ((x0, -1), (x1, 1)):
        cara(mat_lados, [[x, y, z] for z, y in prof], np.array([s, 0, 0.0]), [uv_lado(z, y) for z, y in prof])

RECT = [[0, 0], [1, 0], [1, 1], [0, 1]]
uv_madera = lambda z, y: [px(z, y)[0] / TW, px(z, y)[1] / TH]
for s in (-1, 1):
    a, b = sorted((s * W / 2, s * (W / 2 + G)))
    prisma(a, b, perfil_madera, 'madera', uv_madera, ('madera', [[0.3, 0.55], [0.7, 0.55], [0.7, 0.6], [0.3, 0.6]]))
# cuerpo: borde 1 = panel (arriba de la imagen = atrás), borde 0 = frente (arriba de la imagen = borde del panel)
prisma(-W / 2, W / 2, perfil, 'cuerpo', lambda z, y: [0, 0], ('cuerpo', [[0, 0]] * 4),
       {1: ('panel', RECT), 0: ('frente', [[0, 0], [1, 0], [1, 1], [0, 1]])})

# --- GLB ---
binario = bytearray(); vistas = []; accesorios = []
def vista(datos, destino=None):
    while len(binario) % 4: binario.append(0)
    off = len(binario); binario.extend(datos)
    v = dict(buffer=0, byteOffset=off, byteLength=len(datos))
    if destino: v['target'] = destino
    vistas.append(v); return len(vistas) - 1
def accesorio(arr, tipo, comp, destino, minmax=False):
    a = dict(bufferView=vista(arr.tobytes(), destino), componentType=comp, count=len(arr), type=tipo)
    if minmax: a['min'] = arr.min(0).tolist(); a['max'] = arr.max(0).tolist()
    accesorios.append(a); return len(accesorios) - 1

TEX = {'panel': panel, 'frente': frente, 'madera': madera}
imagenes, texturas, materiales, primitivas = [], [], [], []
for nombre, (P, N, UV, I) in prims.items():
    if nombre in TEX:
        imagenes.append(dict(bufferView=vista(jpg(TEX[nombre])), mimeType='image/jpeg'))
        texturas.append(dict(source=len(imagenes) - 1, sampler=0))
        pbr = dict(baseColorTexture=dict(index=len(texturas) - 1), metallicFactor=0, roughnessFactor=0.9)
    else:
        pbr = dict(baseColorFactor=[0.03, 0.03, 0.035, 1], metallicFactor=0, roughnessFactor=0.8)
    materiales.append(dict(name=nombre, pbrMetallicRoughness=pbr))
    attrs = dict(POSITION=accesorio(np.concatenate(P).astype(np.float32), 'VEC3', 5126, 34962, True),
                 NORMAL=accesorio(np.concatenate(N).astype(np.float32), 'VEC3', 5126, 34962),
                 TEXCOORD_0=accesorio(np.concatenate(UV).astype(np.float32), 'VEC2', 5126, 34962))
    primitivas.append(dict(attributes=attrs, indices=accesorio(np.concatenate(I).astype(np.uint16), 'SCALAR', 5123, 34963),
                           material=len(materiales) - 1))
while len(binario) % 4: binario.append(0)

gltf = dict(asset=dict(version='2.0', generator='herramientas/subharmonicon_fotos.py'), scene=0, scenes=[dict(nodes=[0])],
            nodes=[dict(mesh=0, name='subharmonicon')], meshes=[dict(primitives=primitivas)],
            materials=materiales, textures=texturas, images=imagenes,
            samplers=[dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)],
            accessors=accesorios, bufferViews=vistas, buffers=[dict(byteLength=len(binario))])
js = json.dumps(gltf, separators=(',', ':')).encode(); js += b' ' * ((4 - len(js) % 4) % 4)
with open(SALIDA, 'wb') as f:
    f.write(struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(binario)))
    f.write(struct.pack('<II', len(js), 0x4E4F534A)); f.write(js)
    f.write(struct.pack('<II', len(binario), 0x004E4942)); f.write(binario)
if REVISAR:
    for nombre, img in TEX.items(): img.save(f'{REVISAR}/{nombre}.png')
print('ok', 28 + len(js) + len(binario), 'bytes')
