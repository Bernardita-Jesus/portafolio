# Instrumento con forma de caja, estilo escáner 3D de baja fidelidad / modelado 2010:
# cada cara visible en la foto se recorta, se le corrige la perspectiva y se usa como textura.
# Las caras que no se ven en la foto usan un color plano (o el espejo de la cara opuesta).
# Uso (desde la raíz del portafolio):
#   python3 herramientas/caja_con_fotos.py focusrite recursos/focusrite-scarlett-2i2.glb [carpeta para revisar texturas]
#   python3 herramientas/caja_con_fotos.py zoom recursos/zoom-h4essential.glb
#   python3 herramientas/caja_con_fotos.py roland recursos/roland-mobile-cube.glb
#   python3 herramientas/caja_con_fotos.py presonus recursos/presonus-tubepre-v2.glb
#   python3 herramientas/caja_con_fotos.py littlebits recursos/littlebits-korg-synth-kit.glb
#   python3 herramientas/caja_con_fotos.py puerta recursos/puerta.glb
#   python3 herramientas/caja_con_fotos.py fresadora recursos/fresadora.glb
#   python3 herramientas/caja_con_fotos.py tabla recursos/tabla.glb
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
    'roland': dict(
        # amplificador Roland Mobile Cube (28,2 x 18,5 x 11,2 cm), foto desde adelante a la izquierda
        foto='herramientas/fotos/roland-mobile-cube.jpg',
        piezas=[
            dict(
                medidas=(0.282, 0.185, 0.112),
                frente=[(237, 523), (1290, 425), (1335, 1145), (250, 1290)],      # rejilla con el logo
                tapa=dict(foto='herramientas/fotos/roland-mobile-cube-tapa.jpg',  # panel de perillas, foto desde arriba
                          quad=[(42, 282), (758, 282), (758, 468), (42, 468)]),
                izquierda=[(160, 510), (237, 523), (250, 1290), (153, 1170)],     # entradas y salidas
                derecha='espejo izquierda', atras=[0.17, 0.18, 0.2], abajo=[0.12, 0.12, 0.13],
                sin_blanco=(40, 42, 46),
                tamano=dict(frente=(1024, 672), tapa=(1024, 300), izquierda=(256, 420)),
            ),
            # correa: plano a media profundidad, prolongando hacia arriba la perspectiva del frente; recortada y extruida
            dict(tipo='recorte', quad=[(190, 7), (1222, -62), (1247, 336), (198, 429)], tamano=(768, 324),   # termina sobre las perillas
                 medidas=(0.282, 0.108), posicion=(0, 0.205, 0), profundidad=0.028),
            # anclajes de la correa: unen sus extremos con la tapa (bloques del color de la correa)
            *[dict(medidas=(0.022, 0.026, 0.028), posicion=(x, 0.183, 0), **{c: [0.05, 0.05, 0.055] for c in
                   ('frente', 'atras', 'izquierda', 'derecha', 'tapa', 'abajo')}) for x in (-0.113, 0.123)],
        ],
    ),
    'presonus': dict(
        # preamplificador PreSonus TubePre V2: frente de una foto recta, tapa y costado de una foto en 3/4 (500 x 192 px)
        foto='herramientas/fotos/presonus-tubepre-v2.jpg',
        medidas=(0.16, 0.05, 0.14),
        frente=dict(foto='herramientas/fotos/presonus-tubepre-v2-frente.jpg',
                    quad=[(197, 289), (1352, 294), (1350, 649), (199, 653)]),
        tapa=[(200, 9), (465, 28), (318, 63), (33, 39)],
        derecha=[(318, 63), (465, 28), (470, 137), (325, 173)],      # tapa lateral plateada con el logo
        izquierda='espejo derecha',
        atras=[0.45, 0.46, 0.48], abajo=[0.15, 0.15, 0.16],
        tamano=dict(frente=(1024, 320), tapa=(512, 448), derecha=(448, 160)),
    ),
    'littlebits': dict(
        # caja del littleBits Korg Synth Kit, abierta: bandeja con los módulos vista desde arriba y la tapa levantada atrás
        foto='herramientas/fotos/littlebits-korg-synth-kit-abierta.jpg',
        piezas=[
            dict(  # base: la bandeja es la cara de arriba
                medidas=(0.38, 0.045, 0.13),
                tapa=[(82, 135), (442, 137), (435, 247), (82, 245)],
                frente=[0.93, 0.92, 0.89], atras=[0.93, 0.92, 0.89], izquierda=[0.93, 0.92, 0.89],
                derecha=[0.93, 0.92, 0.89], abajo=[0.9, 0.9, 0.9],
                tamano=dict(tapa=(1024, 312)),
            ),
            dict(  # tapa abierta: por dentro "welcome to littleBits", por fuera la tapa dorada de la otra foto
                medidas=(0.384, 0.004, 0.134), posicion=(0, 0.045, 0),
                rotacion_x=-100, bisagra=(0, 0.045, -0.067),
                abajo=[(77, 30), (460, 37), (442, 137), (82, 135)],
                tapa=dict(foto='herramientas/fotos/littlebits-korg-synth-kit.jpg', quad=[(68, 95), (508, 96), (540, 183), (37, 184)]),
                frente=[0.52, 0.43, 0.2], atras=[0.52, 0.43, 0.2], izquierda=[0.52, 0.43, 0.2], derecha=[0.52, 0.43, 0.2],
                tamano=dict(abajo=(1024, 280), tapa=(1024, 340)),
            ),
        ],
    ),
    'puerta': dict(
        # puerta de madera para "Quejumbre": silueta recortada de la foto (los vidrios quedan transparentes) y extruida;
        # gira en su bisagra izquierda: está abierta hacia adelante, se cierra de golpe (empuja a la grabadora) y vuelve a abrirse
        foto='herramientas/fotos/puerta.jpg',
        piezas=[dict(tipo='recorte', rect='auto', alto=2.0, bisagra_izquierda=True, profundidad=0.045, escala=0.6, celda=4)],
        animacion=[(0.0, -80), (1.0, -80), (1.2, 0), (1.35, -12), (1.5, 0), (2.4, 0), (3.0, -80)],
    ),
    'fresadora': dict(
        # fresadora para "Madera mecanizada" (no es un instrumento): dos siluetas recortadas de fotos con fondo blanco,
        # extruidas y cruzadas en cruz (truco típico de 2010), para que desde cualquier ángulo se vea la forma real y no una caja
        foto='herramientas/fotos/fresadora-bateria.jpg',
        piezas=[
            dict(tipo='recorte', rect=(10, 100, 462, 690), alto=0.3, posicion=(0, 0, 0), profundidad=0.03, escala=0.8, celda=5),
            dict(tipo='recorte', foto='herramientas/fotos/fresadora.jpg', rect='auto', alto=0.3, posicion=(0, 0, 0),
                 profundidad=0.03, escala=0.8, celda=5, rotacion_y=90),
        ],
    ),
    'tabla': dict(
        # tabla de madera que golpea la fresadora: la cara de arriba es la foto, los cantos color madera
        foto='herramientas/fotos/tabla.jpg',
        medidas=(0.6, 0.03, 0.39),   # más grande que la fresadora
        tapa=[(105, 548), (238, 50), (570, 98), (455, 605)],
        frente=[0.8, 0.64, 0.44], atras=[0.8, 0.64, 0.44], izquierda=[0.76, 0.6, 0.4], derecha=[0.76, 0.6, 0.4],
        abajo=[0.7, 0.55, 0.37],
        tamano=dict(tapa=(800, 520)),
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
            # micrófonos X/Y: silueta recortada de la foto (el fondo blanco se vuelve transparente)
            # y extruida hacia atrás con todo el grosor del cuerpo, para que no parezca una lámina
            dict(tipo='recorte', rect=(362, 0, 888, 290), medidas=(0.0724, 0.04), posicion=(0, 0.1306, 0), profundidad=0.037),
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
indice_recorte = {}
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
        foto_r = Image.open(pieza['foto']).convert('RGB') if 'foto' in pieza else foto
        clave = ('recorte', str(pieza.get('foto')), str(pieza.get('rect', pieza.get('quad'))), bool(pieza.get('espejo')))
        if clave not in texturas_img:
            if 'quad' in pieza:  # zona con perspectiva: se rectifica (lo que cae fuera de la foto queda blanco = transparente)
                tw, th = pieza['tamano']
                base = foto_r.transform((tw, th), Image.PERSPECTIVE, coef([(0, 0), (tw, 0), (tw, th), (0, th)], pieza['quad']),
                                      Image.BICUBIC, fillcolor=(255, 255, 255))
            elif pieza['rect'] == 'auto':  # recorta solo lo que no es fondo blanco
                arr = np.asarray(foto_r).astype(int).sum(-1) < 690
                filas, cols = np.where(arr.any(1))[0], np.where(arr.any(0))[0]
                base = foto_r.crop((cols.min(), filas.min(), cols.max() + 1, filas.max() + 1))
            else:
                base = foto_r.crop(pieza['rect'])
            if pieza.get('espejo'): base = base.transpose(Image.FLIP_LEFT_RIGHT)
            if 'escala' in pieza:  # textura más chica = archivo más liviano
                base = base.resize((round(base.width * pieza['escala']), round(base.height * pieza['escala'])), Image.LANCZOS)
            rgba = np.asarray(base.convert('RGBA')).copy()
            rgba[..., 3] = np.where(rgba[..., :3].astype(int).sum(-1) > 690, 0, 255)
            texturas_img[clave] = Image.fromarray(rgba)
            imagenes.append(dict(bufferView=vista(png(texturas_img[clave])), mimeType='image/png'))
            texturas.append(dict(source=len(imagenes) - 1, sampler=0)); indice_recorte[clave] = len(texturas) - 1
        tex_i = indice_recorte[clave]
        materiales.append(dict(name=f'{ip}-recorte', doubleSided=True, alphaMode='MASK', alphaCutoff=0.5,
                               pbrMetallicRoughness=dict(baseColorTexture=dict(index=tex_i), metallicFactor=0, roughnessFactor=0.6)))
        if 'alto' in pieza:  # el ancho sale de la proporción de la foto
            fh_, fw_ = np.asarray(texturas_img[clave]).shape[:2]
            h = pieza['alto']; w = h * fw_ / fh_
        else:
            w, h = pieza['medidas']
        cx, cy, cz = pieza.get('posicion', (0, 0, 0))
        if pieza.get('bisagra_izquierda'):  # el borde izquierdo queda en x = 0 (para girar como una puerta)
            cx = w / 2
        d = pieza.get('profundidad', 0)
        mat = len(materiales) - 1
        ty = np.radians(pieza.get('rotacion_y', 0))   # gira la silueta en el eje vertical (para cruzar dos siluetas)
        Ry = np.array([[np.cos(ty), 0, np.sin(ty)], [0, 1, 0], [-np.sin(ty), 0, np.cos(ty)]])
        def girar(P, N, c=np.array([cx, 0, cz])):
            return (np.atleast_2d(P) - c) @ Ry.T + c, np.atleast_2d(N) @ Ry.T
        for zc in ({cz + d / 2, cz - d / 2} if d else {cz}):  # tapa de adelante y de atrás
            Pq, Nq = girar(np.array([[cx - w / 2, cy + h, zc], [cx + w / 2, cy + h, zc], [cx + w / 2, cy, zc], [cx - w / 2, cy, zc]]),
                           np.array([[0, 0, 1 if zc >= cz else -1]]))
            agregar_quad(Pq, Nq[0], RECT, mat)
        if d:
            # paredes: se recorre la silueta en una grilla de celdas y cada borde lleno/vacío se extruye en z;
            # cada pared toma el color de la foto en esa celda (todas sus esquinas usan el mismo UV)
            CEL = pieza.get('celda', 4)  # px de la foto por celda
            alfa = np.asarray(texturas_img[clave])[..., 3].astype(float) / 255
            fh, fw = alfa.shape; nx, ny = fw // CEL, fh // CEL
            lleno = alfa[:ny * CEL, :nx * CEL].reshape(ny, CEL, nx, CEL).mean((1, 3)) > 0.5
            P, N, UV, I = [], [], [], []
            def pared(x0, y0, x1, y1, n, u, v):
                k = len(P)
                for (x, y), z in (((x0, y0), cz + d / 2), ((x1, y1), cz + d / 2), ((x1, y1), cz - d / 2), ((x0, y0), cz - d / 2)):
                    P.append([cx - w / 2 + x / fw * w, cy + h - y / fh * h, z]); N.append(n); UV.append([u, v])
                t = [k, k + 1, k + 2, k, k + 2, k + 3]
                if np.dot(np.cross(np.subtract(P[k + 1], P[k]), np.subtract(P[k + 2], P[k])), n) < 0: t = [k, k + 2, k + 1, k, k + 3, k + 2]
                I.extend(t)
            for j in range(ny):
                for i in range(nx):
                    if not lleno[j, i]: continue
                    u, v = (i + 0.5) / nx, (j + 0.5) / ny
                    x0, x1, y0, y1 = i * CEL, (i + 1) * CEL, j * CEL, (j + 1) * CEL
                    if i == 0 or not lleno[j, i - 1]: pared(x0, y0, x0, y1, [-1, 0, 0], u, v)
                    if i == nx - 1 or not lleno[j, i + 1]: pared(x1, y0, x1, y1, [1, 0, 0], u, v)
                    if j == 0 or not lleno[j - 1, i]: pared(x0, y0, x1, y0, [0, 1, 0], u, v)
                    if j == ny - 1 or not lleno[j + 1, i]: pared(x0, y1, x1, y1, [0, -1, 0], u, v)
            materiales.append(dict(name=f'{ip}-paredes', pbrMetallicRoughness=dict(
                baseColorTexture=dict(index=tex_i), metallicFactor=0, roughnessFactor=0.6)))
            P, N = girar(np.array(P, float), np.array(N, float))
            primitivas.append(dict(attributes=dict(
                POSITION=accesorio(np.array(P, np.float32), 'VEC3', 5126, 34962, True),
                NORMAL=accesorio(np.array(N, np.float32), 'VEC3', 5126, 34962),
                TEXCOORD_0=accesorio(np.array(UV, np.float32), 'VEC2', 5126, 34962)),
                indices=accesorio(np.array(I, np.uint32), 'SCALAR', 5125, 34963), material=len(materiales) - 1))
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
                if 'sin_blanco' in pieza:  # solo el fondo blanco que toca el borde de la foto (no las letras blancas)
                    w, h = img.size
                    borde = [(x, 0) for x in range(w)] + [(x, h - 1) for x in range(w)] + \
                            [(0, y) for y in range(h)] + [(w - 1, y) for y in range(h)]
                    for xy in borde[::2]:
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
        P = np.array(pts, float) + [cx, cy, cz]; nn = np.array(n, float)
        if 'rotacion_x' in pieza:  # gira la pieza en el eje x alrededor de una bisagra (por ejemplo, una tapa abierta)
            t = np.radians(pieza['rotacion_x']); R = np.array([[1, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]])
            piv = np.array(pieza['bisagra'], float); P = (P - piv) @ R.T + piv; nn = R @ nn
        agregar_quad(P, nn, uv, len(materiales) - 1)
while len(binario) % 4: binario.append(0)

animaciones = []
if 'animacion' in cfg:  # giro en el eje y alrededor del origen (la bisagra): claves = [(segundos, grados), ...]
    claves = cfg['animacion']
    tiempos = np.array([c[0] for c in claves], np.float32)
    rot = np.array([[0, np.sin(np.radians(g) / 2), 0, np.cos(np.radians(g) / 2)] for _, g in claves], np.float32)
    a_t = len(accesorios); accesorios.append(dict(bufferView=vista(tiempos.tobytes()), componentType=5126, count=len(tiempos),
                                                  type='SCALAR', min=[float(tiempos.min())], max=[float(tiempos.max())]))
    a_r = len(accesorios); accesorios.append(dict(bufferView=vista(rot.tobytes()), componentType=5126, count=len(rot), type='VEC4'))
    animaciones.append(dict(name='giro', samplers=[dict(input=a_t, output=a_r, interpolation='LINEAR')],
                            channels=[dict(sampler=0, target=dict(node=0, path='rotation'))]))
    while len(binario) % 4: binario.append(0)

gltf = dict(asset=dict(version='2.0', generator='herramientas/caja_con_fotos.py'), scene=0, scenes=[dict(nodes=[0])],
            nodes=[dict(mesh=0, name=nombre)], meshes=[dict(primitives=primitivas)],
            materials=materiales, textures=texturas, images=imagenes,
            samplers=[dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)],
            accessors=accesorios, bufferViews=vistas, buffers=[dict(byteLength=len(binario))])
if animaciones: gltf['animations'] = animaciones
js = json.dumps(gltf, separators=(',', ':')).encode(); js += b' ' * ((4 - len(js) % 4) % 4)
with open(SALIDA, 'wb') as f:
    f.write(struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(binario)))
    f.write(struct.pack('<II', len(js), 0x4E4F534A)); f.write(js)
    f.write(struct.pack('<II', len(binario), 0x004E4942)); f.write(binario)
if REVISAR:
    for k, (clave, img) in enumerate(texturas_img.items()): img.save(f'{REVISAR}/{nombre}-{k}.png')
print('ok', 28 + len(js) + len(binario), 'bytes')
