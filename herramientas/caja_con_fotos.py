# Instrumento con forma de caja, estilo escáner 3D de baja fidelidad / modelado 2010:
# cada cara visible en la foto se recorta, se le corrige la perspectiva y se usa como textura.
# Las caras que no se ven en la foto usan un color plano (o el espejo de la cara opuesta).
# Uso (desde la raíz del portafolio):
#   python3 herramientas/caja_con_fotos.py focusrite recursos/focusrite-scarlett-2i2.glb [carpeta para revisar texturas]
#   python3 herramientas/caja_con_fotos.py zoom recursos/zoom-h4essential.glb
import io, json, struct, sys
import numpy as np
from PIL import Image, ImageDraw

# Esquinas en píxeles de la foto, cada cara en orden: arriba-izq, arriba-der, abajo-der, abajo-izq
# (vista desde afuera de la caja; en la tapa "arriba" es el borde de atrás).
INSTRUMENTOS = {
    'focusrite': dict(
        foto='herramientas/fotos/focusrite-scarlett-2i2.jpg',
        medidas=(0.175, 0.043, 0.099),            # ancho, alto, profundidad (m) de la Scarlett 2i2
        tapa=[(149, 97), (589, 214), (492, 414), (12, 268)],
        frente=dict(foto='herramientas/fotos/focusrite-scarlett-2i2-frente.jpg', quad=[(38, 41), (531, 41), (531, 166), (38, 166)]),  # foto de frente
        sin_blanco=(150, 18, 24),   # las esquinas redondeadas (fondo blanco) se pintan de rojo
        derecha=[(500, 414), (590, 214), (586, 290), (491, 497)],
        izquierda='espejo derecha',
        atras=[0.62, 0.06, 0.08],                  # color plano (rojo)
        abajo=[0.08, 0.08, 0.08],
        tamano=dict(tapa=(1024, 580), frente=(1024, 252), derecha=(512, 220)),
    ),
    'zoom': dict(
        # foto de frente, sin perspectiva (1250 x 1250 px); escala: 0.073 m / 530 px
        foto='herramientas/fotos/zoom-h4essential-frente.jpg',
        piezas=[
            dict(  # cuerpo, parado: el frente es la cara con la pantalla
                medidas=(0.073, 0.132, 0.037),
                frente=[(360, 280), (890, 280), (890, 1238), (360, 1238)],
                sin_blanco=(24, 24, 27),   # el fondo blanco de las esquinas se pinta del color del cuerpo
                derecha=[0.07, 0.07, 0.08], izquierda=[0.07, 0.07, 0.08], atras=[0.06, 0.06, 0.07],
                tapa=[0.07, 0.07, 0.08], abajo=[0.06, 0.06, 0.07],
                tamano=dict(frente=(424, 766)),
            ),
            # micrófonos X/Y: lámina recortada (el fondo blanco se vuelve transparente), adelante y atrás
            dict(tipo='recorte', rect=(362, 0, 888, 290), medidas=(0.0724, 0.04), posicion=(0, 0.1306, 0.0185)),
            dict(tipo='recorte', rect=(362, 0, 888, 290), medidas=(0.0724, 0.04), posicion=(0, 0.1306, -0.0185)),
        ],
    ),
}

def coef(dst, src):
    A, B = [], []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); B.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); B.append(v)
    return np.linalg.solve(np.array(A, float), np.array(B, float)).tolist()

def rectificar(img, quad, w, h):
    return img.transform((w, h), Image.PERSPECTIVE, coef([(0, 0), (w, 0), (w, h), (0, h)], quad), Image.BICUBIC)

def jpg(img, calidad=86):
    b = io.BytesIO(); img.save(b, 'JPEG', quality=calidad); return b.getvalue()

nombre, SALIDA = sys.argv[1], sys.argv[2]
REVISAR = sys.argv[3] if len(sys.argv) > 3 else None
cfg = INSTRUMENTOS[nombre]
foto = Image.open(cfg['foto']).convert('RGB')
# Un instrumento puede tener varias piezas (cajas); sin 'piezas', todo el instrumento es una sola caja.
piezas = cfg.get('piezas', [cfg])
RECT = [[0, 0], [1, 0], [1, 1], [0, 1]]
ESPEJO = [[1, 0], [0, 0], [0, 1], [1, 1]]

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

imagenes, texturas, materiales, primitivas = [], [], [], []
texturas_img = {}
def png(img):
    b = io.BytesIO(); img.save(b, 'PNG', optimize=True); return b.getvalue()

def agregar_quad(P, n, uv, material):
    P = np.array(P, np.float32); N = np.array([n] * 4, np.float32); UV = np.array(uv, np.float32)
    I = [0, 1, 2, 0, 2, 3]
    if np.dot(np.cross(P[1] - P[0], P[2] - P[0]), n) < 0: I = [0, 2, 1, 0, 3, 2]
    primitivas.append(dict(attributes=dict(POSITION=accesorio(P, 'VEC3', 5126, 34962, True), NORMAL=accesorio(N, 'VEC3', 5126, 34962),
                                           TEXCOORD_0=accesorio(UV, 'VEC2', 5126, 34962)),
                           indices=accesorio(np.array(I, np.uint16), 'SCALAR', 5123, 34963), material=material))

for ip, pieza in enumerate(piezas):
    if pieza.get('tipo') == 'recorte':
        # lámina plana de doble cara: lo blanco de la foto queda transparente
        clave = ('recorte', pieza['rect'])  # dos láminas con el mismo recorte comparten la imagen
        if clave not in texturas_img:
            rgba = np.asarray(foto.crop(pieza['rect']).convert('RGBA')).copy()
            rgba[..., 3] = np.where(rgba[..., :3].astype(int).sum(-1) > 690, 0, 255)
            texturas_img[clave] = Image.fromarray(rgba)
            imagenes.append(dict(bufferView=vista(png(texturas_img[clave])), mimeType='image/png'))
            texturas.append(dict(source=len(imagenes) - 1, sampler=0))
        materiales.append(dict(name=f'{ip}-recorte', doubleSided=True, alphaMode='MASK', alphaCutoff=0.5,
                               pbrMetallicRoughness=dict(baseColorTexture=dict(index=len(texturas) - 1), metallicFactor=0, roughnessFactor=0.6)))
        w, h = pieza['medidas']; cx, cy, cz = pieza['posicion']
        agregar_quad([[cx - w / 2, cy + h, cz], [cx + w / 2, cy + h, cz], [cx + w / 2, cy, cz], [cx - w / 2, cy, cz]],
                     [0, 0, 1], RECT, len(materiales) - 1)
        continue
    X, Y, Z = (m / 2 for m in pieza['medidas'])  # y va de 0 a 2Y
    cx, cy, cz = pieza.get('posicion', (0, 0, 0))  # centro de la base de la pieza
    # Cada cara: esquinas 3D en el mismo orden que las de la foto (arriba-izq, arriba-der, abajo-der, abajo-izq vista desde afuera)
    CARAS = {
        'tapa':      ([[-X, 2 * Y, -Z], [X, 2 * Y, -Z], [X, 2 * Y, Z], [-X, 2 * Y, Z]], [0, 1, 0]),
        'frente':    ([[-X, 2 * Y, Z], [X, 2 * Y, Z], [X, 0, Z], [-X, 0, Z]], [0, 0, 1]),
        'derecha':   ([[X, 2 * Y, Z], [X, 2 * Y, -Z], [X, 0, -Z], [X, 0, Z]], [1, 0, 0]),
        'izquierda': ([[-X, 2 * Y, -Z], [-X, 2 * Y, Z], [-X, 0, Z], [-X, 0, -Z]], [-1, 0, 0]),
        'atras':     ([[X, 2 * Y, -Z], [-X, 2 * Y, -Z], [-X, 0, -Z], [X, 0, -Z]], [0, 0, -1]),
        'abajo':     ([[-X, 0, Z], [X, 0, Z], [X, 0, -Z], [-X, 0, -Z]], [0, -1, 0]),
    }
    indice_textura = {}
    for cara, (pts, n) in CARAS.items():
        v = pieza[cara]
        uv = RECT; origen = cara
        if isinstance(v, str):  # 'espejo <cara>' o 'misma <cara>': reutiliza la textura de otra cara
            modo, origen = v.split()
            if modo == 'espejo': uv = ESPEJO
        clave = (ip, origen)
        fuente = pieza[origen]
        if isinstance(fuente, dict):  # la cara viene de otra foto
            fuente_foto, fuente = Image.open(fuente['foto']).convert('RGB'), fuente['quad']
        else:
            fuente_foto = foto
        if isinstance(fuente, list) and isinstance(fuente[0], tuple):
            if clave not in texturas_img:
                img = rectificar(fuente_foto, fuente, *pieza['tamano'][origen])
                if 'sin_blanco' in pieza:  # solo el fondo blanco que toca las esquinas (no las letras blancas)
                    w, h = img.size
                    for xy in ((0, 0), (w - 1, 0), (w - 1, h - 1), (0, h - 1)):
                        if sum(img.getpixel(xy)) > 600:
                            ImageDraw.floodfill(img, xy, tuple(pieza['sin_blanco']), thresh=90)
                texturas_img[clave] = img
            if clave not in indice_textura:
                imagenes.append(dict(bufferView=vista(jpg(texturas_img[clave])), mimeType='image/jpeg'))
                texturas.append(dict(source=len(imagenes) - 1, sampler=0)); indice_textura[clave] = len(texturas) - 1
            pbr = dict(baseColorTexture=dict(index=indice_textura[clave]), metallicFactor=0, roughnessFactor=0.85)
        else:
            pbr = dict(baseColorFactor=list(fuente) + [1], metallicFactor=0, roughnessFactor=0.8)
        materiales.append(dict(name=f'{ip}-{cara}', pbrMetallicRoughness=pbr))
        agregar_quad(np.array(pts) + [cx, cy, cz], n, uv, len(materiales) - 1)
while len(binario) % 4: binario.append(0)

gltf = dict(asset=dict(version='2.0', generator='herramientas/caja_con_fotos.py'), scene=0, scenes=[dict(nodes=[0])],
            nodes=[dict(mesh=0, name=nombre)], meshes=[dict(primitives=primitivas)],
            materials=materiales, textures=texturas, images=imagenes,
            samplers=[dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)],
            accessors=accesorios, bufferViews=vistas, buffers=[dict(byteLength=len(binario))])
js = json.dumps(gltf, separators=(',', ':')).encode(); js += b' ' * ((4 - len(js) % 4) % 4)
with open(SALIDA, 'wb') as f:
    f.write(struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(binario)))
    f.write(struct.pack('<II', len(js), 0x4E4F534A)); f.write(js)
    f.write(struct.pack('<II', len(binario), 0x004E4942)); f.write(binario)
if REVISAR:
    for (ip, cara), img in texturas_img.items(): img.save(f'{REVISAR}/{nombre}-{ip}-{cara}.png'.replace(' ', ''))
print('ok', 28 + len(js) + len(binario), 'bytes')
