# Convierte los .stl exportados desde OpenSCAD (cajas y paneles Popusíntesis, caja bote) a .glb para model-viewer.
# Python puro (sin numpy). OpenSCAD usa Z hacia arriba y milímetros; glTF usa Y hacia arriba y metros.
# Uso (desde la raíz del portafolio):
#   python3 herramientas/stl_a_glb.py modulo <caja.stl> <panel.stl> recursos/popusintes-<nombre>.glb
#       caja y panel juntos, de pie con el panel al frente: el panel se separa de la caja y vuelve a calzar (animación en el .glb)
#   python3 herramientas/stl_a_glb.py panel <panel.stl> recursos/popusintes-<nombre>.glb
#       solo el panel, de pie y quieto (cada panel irá con su PCB, que se agregará después)
#   python3 herramientas/stl_a_glb.py panel-pcb <panel.stl> <foto-pcb.jpg> <largo mm> <ancho mm> recursos/popusintes-<nombre>.glb
#       el panel con su PCB, que tiene la foto de la placa como cara (estilo escáner 3D de baja fidelidad). La foto va
#       recortada y enderezada, con el lado largo horizontal y su borde izquierdo hacia arriba del panel. La PCB parte al
#       lado del panel mostrando sus componentes, se desliza detrás de él (su posición montada) y vuelve a salir
#   python3 herramientas/stl_a_glb.py panel-kicad <panel.stl> <placa.glb> <alto cuerpo mm> recursos/popusintes-<nombre>.glb [<placa.kicad_pcb> <centro>]
#       el panel con la placa exportada desde KiCad con sus componentes, por ejemplo:
#         kicad-cli pcb export glb --subst-models --include-silkscreen --include-soldermask --include-pads
#           --include-tracks --user-origin <centro de la placa, ej. 42.5x80mm> -o placa.glb <placa>.kicad_pcb
#       la placa va centrada detrás del panel con el header arriba (como en <modulo>_panel.scad) y con su cara de
#       componentes a <alto cuerpo> del panel (el cuerpo de los jacks), así jacks y potenciómetros pasan por sus
#       perforaciones. La placa se aleja del panel hacia atrás y vuelve a montarse (animación en el .glb). Con la placa
#       de KiCad y su centro (el mismo de --user-origin), una vez montada le pone a cada potenciómetro una tapa de perilla
#       Topper Knob Jade y a cada jack una golilla y una tuerca. La animación (8,5 s, como tacto48): armado, cada pieza
#       se separa un poco en su dirección, queda separada y vuelve a juntarse
#   python3 herramientas/stl_a_glb.py placa <placa.glb> recursos/popusintes-placa-<nombre>.glb
#       una placa sola, exportada desde KiCad como en panel-kicad (centrada con --user-origin), acostada con sus
#       componentes hacia arriba y con la máscara de soldadura negra
#   python3 herramientas/stl_a_glb.py placa-de-pie <placa.glb> recursos/popusintes-<nombre>.glb
#       la placa sola, parada como iría detrás de su panel (como en panel-kicad, sin panel ni animación)
#   python3 herramientas/stl_a_glb.py panel-y-placa <panel.stl> <placa.glb> <ancho placa mm> recursos/popusintes-<nombre>.glb
#       el panel con la placa parada a su lado, sin montar ni animación (cuando el panel todavía no calza con la placa)
#   cualquier modo con placa de KiCad acepta además --hasl-negra, --hasl-morada o --hasl-azul (pads plateados,
#   serigrafía blanca y máscara negra mate, morada o azul, como las placas fabricadas de suma, chufe y chufebu)
#   python3 herramientas/stl_a_glb.py simple <pieza.stl> recursos/pieza.glb
#   python3 herramientas/stl_a_glb.py bote <bote.stl> recursos/bote-rev-x.glb <panel.stl> [<panel.stl> ...]
#       caja bote amarilla con paneles atornillados sobre los rieles, de izquierda a derecha: bajan de a uno,
#       quedan montados y después vuelven a subir todos juntos (animación en el .glb)
# Los .stl salen de ./scripts/exportar-stl.sh en popusintes-cajas-paneles y de hardware/*-fab/ en bote.
import json, struct, sys

# rosado #f85a7b (en lineal), tomado de la foto de un florero impreso en filamento rosado
CORAL = [0.939, 0.102, 0.198, 1.0]
CORAL_CAJA = [0.75, 0.08, 0.16, 1.0]     # la caja un poco más oscura, para que se distinga del panel
AMARILLO = [0.98, 0.86, 0.04, 1.0]       # PLA amarillo de las fotos de bote
NEGRO_PCB = [0.012, 0.012, 0.014, 1.0]   # bordes y cara de atrás de la PCB
ALTO_3U = 128.4                          # alto de un panel 3U (mm)
import os
TEXTURA_CAPAS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'texturas', 'capas-impresion-normal.jpg')
HOLGURA_BOTE = 2.2                       # pared de 2 mm + la mitad de los 0.4 mm de holgura del asiento

def leer_stl(ruta):
    d = open(ruta, 'rb').read()
    n = struct.unpack('<I', d[80:84])[0]
    if d[:5] == b'solid' and 84 + 50 * n != len(d):     # STL en texto (ASCII)
        vs = [tuple(float(c) for c in l.split()[1:4]) for l in d.decode().splitlines() if l.strip().startswith('vertex')]
        return [vs[i:i + 3] for i in range(0, len(vs), 3)]
    tris = []
    for i in range(n):
        v = struct.unpack_from('<12f', d, 84 + i * 50)
        tris.append([(v[3], v[4], v[5]), (v[6], v[7], v[8]), (v[9], v[10], v[11])])
    return tris

DE_PIE = False   # True: la pieza queda parada con su cara de arriba hacia el frente (los módulos, para verlos como en el rack)

def a_gltf(p, desplazar=(0, 0, 0)):
    x, y, z = p[0] + desplazar[0], p[1] + desplazar[1], p[2] + desplazar[2]
    if DE_PIE:
        return (x / 1000, y / 1000, z / 1000)    # el Z de OpenSCAD apunta hacia la cámara, mm -> m
    return (x / 1000, z / 1000, -y / 1000)       # Z arriba -> Y arriba, mm -> m

def malla(tris, desplazar):
    """Vértices compartidos por posición y normal (caras planas: normales por triángulo)."""
    indice, pos, nor, idx = {}, [], [], []
    for t in tris:
        a, b, c = (a_gltf(p, desplazar) for p in t)
        u = [b[i] - a[i] for i in range(3)]; w = [c[i] - a[i] for i in range(3)]
        n = [u[1]*w[2] - u[2]*w[1], u[2]*w[0] - u[0]*w[2], u[0]*w[1] - u[1]*w[0]]
        largo = (n[0]**2 + n[1]**2 + n[2]**2) ** 0.5
        if largo == 0:
            continue
        n = [k / largo for k in n]
        for p in (a, b, c):
            clave = (round(p[0], 6), round(p[1], 6), round(p[2], 6), round(n[0], 3), round(n[1], 3), round(n[2], 3))
            if clave not in indice:
                indice[clave] = len(pos); pos.append(p); nor.append(n)
            idx.append(indice[clave])
    return pos, nor, idx

class Glb:
    def __init__(self):
        self.bin = bytearray()
        self.g = dict(asset=dict(version='2.0', generator='portafolio/herramientas/stl_a_glb.py'),
                      scene=0, scenes=[dict(nodes=[])], nodes=[], meshes=[], materials=[],
                      accessors=[], bufferViews=[], buffers=[])

    def vista(self, datos, objetivo=None):
        while len(self.bin) % 4: self.bin.append(0)
        v = dict(buffer=0, byteOffset=len(self.bin), byteLength=len(datos))
        if objetivo: v['target'] = objetivo
        self.bin += datos
        self.g['bufferViews'].append(v)
        return len(self.g['bufferViews']) - 1

    def accesor(self, vista, tipo_comp, cuenta, tipo, minimo=None, maximo=None):
        a = dict(bufferView=vista, componentType=tipo_comp, count=cuenta, type=tipo)
        if minimo is not None: a['min'] = minimo; a['max'] = maximo
        self.g['accessors'].append(a)
        return len(self.g['accessors']) - 1

    def textura(self, ruta):
        """Agrega una imagen (jpg) como textura, una sola vez por ruta, y devuelve su índice."""
        self.texturas = getattr(self, 'texturas', {})
        if ruta not in self.texturas:
            vista = self.vista(open(ruta, 'rb').read())
            for clave in ('images', 'textures', 'samplers'): self.g.setdefault(clave, [])
            self.g['images'].append(dict(bufferView=vista, mimeType='image/jpeg'))
            self.g['samplers'].append(dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497))
            self.g['textures'].append(dict(source=len(self.g['images']) - 1, sampler=len(self.g['samplers']) - 1))
            self.texturas[ruta] = len(self.g['textures']) - 1
        return self.texturas[ruta]

    def pieza(self, nombre, tris, color, desplazar=(0, 0, 0), impresa=False):
        # impresa: PLA impreso en 3D como el molde de la maceta (proyectos/maceta.html): brillo de plástico (aspereza
        # 0.38) y las capas de 0,2 mm como relieve (mapa normal de herramientas/texturas, escala 0.35). En las paredes
        # las capas son horizontales (v = alto); en las caras planas quedan en diagonal, como el relleno de arriba
        pos, nor, idx = malla(tris, desplazar)
        ap = self.accesor(self.vista(struct.pack('<%df' % (3 * len(pos)), *[c for p in pos for c in p]), 34962),
                          5126, len(pos), 'VEC3', [min(p[i] for p in pos) for i in range(3)], [max(p[i] for p in pos) for i in range(3)])
        an = self.accesor(self.vista(struct.pack('<%df' % (3 * len(nor)), *[c for p in nor for c in p]), 34962), 5126, len(nor), 'VEC3')
        grande = len(pos) > 65535
        ai = self.accesor(self.vista(struct.pack('<%d%s' % (len(idx), 'I' if grande else 'H'), *idx), 34963),
                          5125 if grande else 5123, len(idx), 'SCALAR')
        atributos = dict(POSITION=ap, NORMAL=an)
        material = dict(name=nombre, pbrMetallicRoughness=dict(baseColorFactor=color, metallicFactor=0.0, roughnessFactor=0.75))
        if impresa:
            capa = 12.8 / 1000                 # una vuelta de la textura = 64 capas de 0,2 mm = 12,8 mm
            uv = []
            arriba = 1                         # el eje de impresión (alto de la pieza) es y en glTF
            for p, n in zip(pos, nor):
                if abs(n[arriba]) > 0.7:       # cara plana (piso, borde de arriba): capas en diagonal
                    uv += [(p[0] - p[2]) / capa, (p[0] + p[2]) / capa]
                else:                          # pared: capas horizontales
                    uv += [(p[0] + p[2]) / capa, p[arriba] / capa]
            atributos['TEXCOORD_0'] = self.accesor(self.vista(struct.pack('<%df' % len(uv), *uv), 34962), 5126, len(pos), 'VEC2')
            material['pbrMetallicRoughness']['roughnessFactor'] = 0.38
            material['normalTexture'] = dict(index=self.textura(TEXTURA_CAPAS), texCoord=0, scale=0.35)
        self.g['materials'].append(material)
        self.g['meshes'].append(dict(name=nombre, primitives=[dict(attributes=atributos, indices=ai,
                                                                   material=len(self.g['materials']) - 1)]))
        self.g['nodes'].append(dict(name=nombre, mesh=len(self.g['meshes']) - 1))
        nodo = len(self.g['nodes']) - 1
        self.g['scenes'][0]['nodes'].append(nodo)
        return nodo

    def mover(self, nodo, tiempos, alturas, duracion):
        # desplaza el nodo hacia afuera (hacia arriba, o hacia la cámara si va de pie) según los tiempos (0 a 1)
        t = [k * duracion for k in tiempos]
        at = self.accesor(self.vista(struct.pack('<%df' % len(t), *t)), 5126, len(t), 'SCALAR', [t[0]], [t[-1]])
        valores = [c for h in alturas for c in ((0, 0, h) if DE_PIE else (0, h, 0))]
        av = self.accesor(self.vista(struct.pack('<%df' % len(valores), *valores)), 5126, len(alturas), 'VEC3')
        if 'animations' not in self.g:
            self.g['animations'] = [dict(name='montaje', samplers=[], channels=[])]
        anim = self.g['animations'][0]
        anim['samplers'].append(dict(input=at, output=av, interpolation='LINEAR'))
        anim['channels'].append(dict(sampler=len(anim['samplers']) - 1, target=dict(node=nodo, path='translation')))

    def placa(self, nombre, ancho, largo, grosor, foto, acostada=False, canto=NEGRO_PCB):
        """PCB parada (m): caja de ancho x largo x grosor centrada en el origen; la cara +Z lleva la foto.
        Acostada: la cara con foto mira hacia arriba, el largo va de izquierda a derecha (borde izquierdo de la foto
        a la izquierda) y el ancho hacia el fondo (borde de arriba de la foto al fondo)."""
        w, l, g = ancho / 2, largo / 2, grosor / 2
        # cara con foto: arriba de la foto = derecha de la placa, izquierda de la foto = arriba de la placa
        frente = [(-w, l, g), (w, l, g), (w, -l, g), (-w, -l, g)]
        uv = [(0, 1), (0, 0), (1, 0), (1, 1)]
        caras = [  # el resto, en negro: atrás y los cuatro cantos (vértices en orden antihorario visto desde afuera)
            ([(w, l, -g), (-w, l, -g), (-w, -l, -g), (w, -l, -g)], (0, 0, -1)),
            ([(-w, l, -g), (w, l, -g), (w, l, g), (-w, l, g)], (0, 1, 0)),
            ([(-w, -l, g), (w, -l, g), (w, -l, -g), (-w, -l, -g)], (0, -1, 0)),
            ([(w, l, g), (w, l, -g), (w, -l, -g), (w, -l, g)], (1, 0, 0)),
            ([(-w, l, -g), (-w, l, g), (-w, -l, g), (-w, -l, -g)], (-1, 0, 0)),
        ]
        def prim(verts, normales, idx, material, uvs=None):
            if acostada:   # giro (x, y, z) -> (-y, z, -x): la cara +Z queda hacia arriba
                verts = [(-v[1], v[2], -v[0]) for v in verts]
                normales = [(-v[1], v[2], -v[0]) for v in normales]
            ap = self.accesor(self.vista(struct.pack('<%df' % (3 * len(verts)), *[c for v in verts for c in v]), 34962), 5126,
                              len(verts), 'VEC3', [min(v[i] for v in verts) for i in range(3)], [max(v[i] for v in verts) for i in range(3)])
            an = self.accesor(self.vista(struct.pack('<%df' % (3 * len(normales)), *[c for v in normales for c in v]), 34962), 5126, len(normales), 'VEC3')
            ai = self.accesor(self.vista(struct.pack('<%dH' % len(idx), *idx), 34963), 5123, len(idx), 'SCALAR')
            atr = dict(POSITION=ap, NORMAL=an)
            if uvs:
                atr['TEXCOORD_0'] = self.accesor(self.vista(struct.pack('<%df' % (2 * len(uvs)), *[c for v in uvs for c in v]), 34962), 5126, len(uvs), 'VEC2')
            return dict(attributes=atr, indices=ai, material=material)
        # material con la foto
        self.g.setdefault('images', []).append(dict(bufferView=self.vista(open(foto, 'rb').read()), mimeType='image/jpeg'))
        self.g.setdefault('samplers', []).append(dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071))
        self.g.setdefault('textures', []).append(dict(sampler=len(self.g['samplers']) - 1, source=len(self.g['images']) - 1))
        self.g['materials'].append(dict(name=nombre + '-foto', pbrMetallicRoughness=dict(
            baseColorTexture=dict(index=len(self.g['textures']) - 1), metallicFactor=0.0, roughnessFactor=0.6)))
        m_foto = len(self.g['materials']) - 1
        self.g['materials'].append(dict(name=nombre + '-canto', pbrMetallicRoughness=dict(baseColorFactor=canto, metallicFactor=0.0, roughnessFactor=0.6)))
        m_negro = len(self.g['materials']) - 1
        primitivas = [prim(frente, [(0, 0, 1)] * 4, [0, 2, 1, 0, 3, 2], m_foto, uv)]
        verts, normales, idx = [], [], []
        for quad, n in caras:
            b = len(verts); verts += quad; normales += [n] * 4; idx += [b, b + 2, b + 1, b, b + 3, b + 2]
        primitivas.append(prim(verts, normales, idx, m_negro))
        self.g['meshes'].append(dict(name=nombre, primitives=primitivas))
        self.g['nodes'].append(dict(name=nombre, mesh=len(self.g['meshes']) - 1))
        nodo = len(self.g['nodes']) - 1
        self.g['scenes'][0]['nodes'].append(nodo)
        return nodo

    def subir_y_bajar(self, nodo, alto, duracion=4.0):
        # quieto calzado, sube, queda arriba, baja y vuelve a calzar
        self.mover(nodo, [0, 0.3, 0.45, 0.7, 0.85, 1.0], [0, 0, alto, alto, 0, 0], duracion)

    def guardar(self, ruta):
        while len(self.bin) % 4: self.bin.append(0)
        self.g['buffers'] = [dict(byteLength=len(self.bin))]
        j = json.dumps(self.g, separators=(',', ':')).encode()
        while len(j) % 4: j += b' '
        total = 12 + 8 + len(j) + 8 + len(self.bin)
        with open(ruta, 'wb') as f:
            f.write(struct.pack('<III', 0x46546C67, 2, total))
            f.write(struct.pack('<II', len(j), 0x4E4F534A)); f.write(j)
            f.write(struct.pack('<II', len(self.bin), 0x004E4942)); f.write(self.bin)

def unir_glb(g, ruta, nombre):
    """Agrega el contenido de otro .glb (mallas, materiales, nodos; sin animaciones) a g, bajo un nodo nuevo llamado
    nombre que no queda en la escena. Devuelve ese nodo, en su posición de reposo (los módulos quedan montados)."""
    d = open(ruta, 'rb').read()
    largo_json = struct.unpack('<I', d[12:16])[0]
    o = json.loads(d[20:20 + largo_json])
    binario = d[20 + largo_json + 8:20 + largo_json + 8 + struct.unpack('<I', d[20 + largo_json:24 + largo_json])[0]]
    while len(g.bin) % 4: g.bin.append(0)
    base_bin, base_vista, base_acc = len(g.bin), len(g.g['bufferViews']), len(g.g['accessors'])
    base_mat, base_malla, base_nodo = len(g.g['materials']), len(g.g['meshes']), len(g.g['nodes'])
    g.bin += binario
    for v in o['bufferViews']:
        g.g['bufferViews'].append(dict(v, buffer=0, byteOffset=v.get('byteOffset', 0) + base_bin))
    for a in o['accessors']:
        g.g['accessors'].append(dict(a, bufferView=a['bufferView'] + base_vista))
    g.g['materials'] += o.get('materials', [])
    for m in o['meshes']:
        prims = []
        for p in m['primitives']:
            q = dict(p, attributes={k: i + base_acc for k, i in p['attributes'].items()})
            if 'indices' in q: q['indices'] += base_acc
            if 'material' in q: q['material'] += base_mat
            prims.append(q)
        g.g['meshes'].append(dict(m, primitives=prims))
    for n in o['nodes']:
        q = dict(n)
        if 'mesh' in q: q['mesh'] += base_malla
        if 'children' in q: q['children'] = [c + base_nodo for c in q['children']]
        g.g['nodes'].append(q)
    raices = [r + base_nodo for r in o['scenes'][o.get('scene', 0)]['nodes']]
    g.g['nodes'].append(dict(name=nombre, children=raices))
    return len(g.g['nodes']) - 1

def copiar_nodos(g, nodo):
    """Copia un nodo y sus hijos (las copias usan las mismas mallas). Devuelve la copia."""
    q = dict(g.g['nodes'][nodo])
    if 'children' in q:
        q['children'] = [copiar_nodos(g, c) for c in q['children']]
    g.g['nodes'].append(q)
    return len(g.g['nodes']) - 1

def ancho_malla(g, nodo):
    """Ancho en x (m) de la malla de un nodo con ese nombre dentro del subárbol (para el panel de un módulo)."""
    n = g.g['nodes'][nodo]
    if 'mesh' in n:
        a = g.g['accessors'][g.g['meshes'][n['mesh']]['primitives'][0]['attributes']['POSITION']]
        return a['max'][0] - a['min'][0]
    return 0

def leer_kicad(g, ruta):
    """Carga un .glb exportado desde KiCad y deja su máscara de soldadura negra, como las placas de popusintes
    (KiCad la exporta verde y semitransparente)."""
    d = open(ruta, 'rb').read()
    largo_json = struct.unpack('<I', d[12:16])[0]
    g.g = json.loads(d[20:20 + largo_json])
    g.bin = bytearray(d[20 + largo_json + 8:20 + largo_json + 8 + struct.unpack('<I', d[20 + largo_json:24 + largo_json])[0]])
    for m in g.g['materials']:
        pbr = m.get('pbrMetallicRoughness', {})
        c = [round(x, 2) for x in pbr.get('baseColorFactor', [])]
        if c == [0.08, 0.2, 0.14, 0.83]:                         # máscara de soldadura
            pbr['baseColorFactor'] = [0.012, 0.012, 0.014, 0.97]
            if ACABADO:
                pbr.update(baseColorFactor=ACABADO['mascara'], roughnessFactor=ACABADO['aspereza'])
        elif ACABADO and c == [0.7, 0.61, 0.0, 1.0]:             # cobre de pads y pistas: estañado HASL, plateado
            pbr.update(baseColorFactor=[0.80, 0.80, 0.78, 1.0], metallicFactor=1.0, roughnessFactor=0.32)
        elif ACABADO and c == [0.42, 0.45, 0.29, 0.98]:          # núcleo FR4 (los cantos)
            pbr.update(baseColorFactor=ACABADO['canto'])
        elif ACABADO and c == [1.0, 1.0, 1.0, 0.9]:              # serigrafía: blanca y opaca
            pbr.update(baseColorFactor=[0.92, 0.92, 0.90, 1.0])
        if ACABADO and pbr.get('baseColorFactor', [1, 1, 1, 1])[3] == 1.0:
            m.pop('alphaMode', None)                             # opaca de verdad: si no, se ve la cara de atrás a través

# tapa de perilla Topper Knob de Thonk, color Jade: cilindro con estrías verticales y una línea blanca que baja por un
# costado y cruza la tapa hasta el centro. Medidas estimadas de la foto del producto (no están publicadas)
JADE = [0.064, 0.637, 0.527, 1.0]        # #48d1c0 en lineal
BLANCO_TAPA = [0.86, 0.86, 0.80, 1.0]
TAPA_DIAMETRO, TAPA_ALTO = 9.5, 18.0     # mm
TAPA_ESTRIAS = 24

def tapa_perilla():
    """Triángulos (mm, eje en +z, base en z = 0) del cuerpo estriado y de la línea blanca, que apunta hacia arriba (+y)."""
    from math import cos, sin, pi
    r, h, n = TAPA_DIAMETRO / 2, TAPA_ALTO, TAPA_ESTRIAS * 2
    bisel = 0.7                                                  # canto redondeado de arriba
    def radio(i): return r if (i // 1) % 2 == 0 else r - 0.28  # estrías: radio alternado
    anillo = lambda rr, z: [(rr(i) * cos(2 * pi * i / n), rr(i) * sin(2 * pi * i / n), z) for i in range(n)]
    abajo, medio = anillo(radio, 0), anillo(radio, h - bisel)
    arriba = anillo(lambda i: r - bisel, h)
    cuerpo = []
    for i in range(n):
        k = (i + 1) % n
        for a, b in ((abajo, medio), (medio, arriba)):
            cuerpo += [[a[i], a[k], b[k]], [a[i], b[k], b[i]]]
        cuerpo += [[(0, 0, h), arriba[i], arriba[k]], [(0, 0, 0), abajo[k], abajo[i]]]
    def caja(x0, x1, y0, y1, z0, z1):
        v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
        caras = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
        return [t for a, b, c, d in caras for t in ([v[a], v[b], v[c]], [v[a], v[c], v[d]])]
    ancho = 0.8                                                  # media línea (1,6 mm)
    linea = caja(-ancho, ancho, r - 0.35, r + 0.2, 0.6, h - bisel + 0.2)          # costado
    linea += caja(-ancho, ancho, 1.2, r - 0.35, h - 0.1, h + 0.2)                 # sobre la tapa, hasta cerca del centro
    return cuerpo, linea

def piezas_kicad(ruta, centro, referencia, huella=''):
    """Centros de los footprints de una placa de KiCad cuya referencia calza con el patrón (RV\\d+ potenciómetros, J\\d+
    jacks) y cuya huella contiene huella, en mm respecto de centro ('42.5x80'), con y hacia arriba."""
    import re
    cx, cy = (float(c) for c in centro.lower().replace('mm', '').split('x'))
    puntos = []
    for bloque in open(ruta).read().split('\n\t(footprint ')[1:]:
        ref = re.search(r'\(property "Reference" "([^"]+)"', bloque)
        if ref and re.fullmatch(referencia, ref.group(1)) and huella in bloque.split('\n', 1)[0]:
            x, y = (float(c) for c in re.search(r'\(at ([-\d.]+) ([-\d.]+)', bloque).groups())
            puntos.append((x - cx, -(y - cy)))
    return puntos

# golilla y tuerca de cada jack (Thonkiconn, rosca M6): plateadas, calzan en el rebaje de 10 mm del panel
METAL = [0.80, 0.80, 0.78, 1.0]
GOLILLA = dict(exterior=8.5, interior=6.2, alto=0.5)
TUERCA = dict(diametro=7.9, interior=6.0, alto=2.0)

def anillo_prisma(radio_exterior, radio_interior, alto, lados=36):
    """Triángulos (mm, eje en +z, base en z = 0) de un anillo: radio_exterior(ángulo) da el borde de afuera (círculo o
    hexágono), el agujero es un círculo."""
    from math import cos, sin, pi
    fuera = [(radio_exterior(2 * pi * i / lados), 2 * pi * i / lados) for i in range(lados)]
    pf = lambda i, z: (fuera[i][0] * cos(fuera[i][1]), fuera[i][0] * sin(fuera[i][1]), z)
    pd = lambda i, z: (radio_interior * cos(2 * pi * i / lados), radio_interior * sin(2 * pi * i / lados), z)
    tris = []
    for i in range(lados):
        k = (i + 1) % lados
        tris += [[pf(i, 0), pf(k, 0), pf(k, alto)], [pf(i, 0), pf(k, alto), pf(i, alto)]]      # borde de afuera
        tris += [[pd(i, 0), pd(i, alto), pd(k, alto)], [pd(i, 0), pd(k, alto), pd(k, 0)]]      # agujero
        tris += [[pf(i, alto), pf(k, alto), pd(k, alto)], [pf(i, alto), pd(k, alto), pd(i, alto)]]  # cara de arriba
        tris += [[pf(i, 0), pd(k, 0), pf(k, 0)], [pf(i, 0), pd(i, 0), pd(k, 0)]]                # cara de abajo
    return tris

def golilla():
    return anillo_prisma(lambda a: GOLILLA['exterior'] / 2, GOLILLA['interior'] / 2, GOLILLA['alto'])

def tuerca():
    """La tuerca del Thonkiconn es redonda, no hexagonal: un anillo con el borde moleteado (estrías finas)."""
    from math import cos
    r, hondo, estrias = TUERCA['diametro'] / 2, 0.12, 40
    return anillo_prisma(lambda a: r - hondo * (1 - cos(estrias * a)) / 2, TUERCA['interior'] / 2, TUERCA['alto'], lados=estrias * 4)

def centrar(tris):
    xs = [p[0] for t in tris for p in t]; ys = [p[1] for t in tris for p in t]
    return (-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2)

# acabado de las placas fabricadas de popusintes, tomado de sus fotos: pads y pistas estañados (HASL, plateados) y
# serigrafía blanca opaca, con la máscara de su color. --hasl-negra: suma rev-b (máscara negra mate, cantos negros);
# --hasl-morada: chufe y atenu rev-b (máscara morada, cantos claros de la fibra de la placa); --hasl-azul: chufebu rev-b
ACABADOS = {
    '--hasl-negra': dict(mascara=[0.008, 0.008, 0.009, 1.0], aspereza=0.75, canto=[0.02, 0.02, 0.022, 1.0]),
    '--hasl-morada': dict(mascara=[0.141, 0.017, 0.352, 1.0], aspereza=0.55, canto=[0.50, 0.40, 0.26, 1.0]),
    '--hasl-azul': dict(mascara=[0.005, 0.070, 0.305, 1.0], aspereza=0.5, canto=[0.03, 0.06, 0.16, 1.0]),
}
ACABADO = None

if __name__ == '__main__':
    for opcion in ACABADOS:
        if opcion in sys.argv:
            sys.argv.remove(opcion)
            ACABADO = ACABADOS[opcion]
    modo = sys.argv[1]
    g = Glb()
    if modo == 'modulo':
        DE_PIE = True
        caja, panel = leer_stl(sys.argv[2]), leer_stl(sys.argv[3])
        cx, cy = centrar(caja)
        alto_caja = max(p[2] for t in caja for p in t)
        g.pieza('caja', caja, CORAL_CAJA, (cx, cy, 0))
        px, py = centrar(panel)
        nodo = g.pieza('panel', panel, CORAL, (px, py, alto_caja))     # el panel se apoya sobre la caja
        g.subir_y_bajar(nodo, 0.03)    # 3 cm hacia afuera
        g.guardar(sys.argv[4])
    elif modo == 'panel':
        DE_PIE = True
        panel = leer_stl(sys.argv[2])
        px, py = centrar(panel)
        g.pieza('panel', panel, CORAL, (px, py, 0))
        g.guardar(sys.argv[3])
    elif modo == 'panel-pcb':
        DE_PIE = True
        panel = leer_stl(sys.argv[2])
        foto, largo, ancho = sys.argv[3], float(sys.argv[4]) / 1000, float(sys.argv[5]) / 1000
        px, py = centrar(panel)
        g.pieza('panel', panel, CORAL, (px, py, 0))
        ancho_panel = max(p[0] for t in panel for p in t) / 1000
        nodo = g.placa('pcb', ancho, largo, 0.0016, foto)
        detras = -0.010                                    # la cara con componentes queda a 1 cm de la parte de atrás del panel
        al_lado = ancho_panel / 2 + 0.008 + ancho / 2      # al lado del panel, separada 8 mm
        g.g['nodes'][nodo]['translation'] = [al_lado, 0, detras]   # posición de reposo (también para encuadrar la cámara)
        tiempos = [0, 1.5, 2.7, 4.5, 5.7, 6.5]
        xs = [al_lado, al_lado, 0, 0, al_lado, al_lado]
        claves_t, claves_v = [], []
        for k in range(len(tiempos) - 1):                  # deslizamientos con aceleración y frenado
            for j in range(12):
                f = j / 12; f = f * f * (3 - 2 * f)
                claves_t.append(tiempos[k] + (tiempos[k + 1] - tiempos[k]) * j / 12)
                claves_v.append((xs[k] + (xs[k + 1] - xs[k]) * f, 0, detras))
        claves_t.append(tiempos[-1]); claves_v.append((xs[-1], 0, detras))
        at = g.accesor(g.vista(struct.pack('<%df' % len(claves_t), *claves_t)), 5126, len(claves_t), 'SCALAR', [0.0], [tiempos[-1]])
        av = g.accesor(g.vista(struct.pack('<%df' % (3 * len(claves_v)), *[c for v in claves_v for c in v])), 5126, len(claves_v), 'VEC3')
        g.g['animations'] = [dict(name='montaje-pcb', samplers=[dict(input=at, output=av, interpolation='LINEAR')],
                                  channels=[dict(sampler=0, target=dict(node=nodo, path='translation'))])]
        g.guardar(sys.argv[6])
    elif modo == 'placa':
        leer_kicad(g, sys.argv[2])
        g.g['asset'] = dict(version='2.0', generator='portafolio/herramientas/stl_a_glb.py (placa exportada desde KiCad)')
        g.guardar(sys.argv[3])
    elif modo == 'placa-de-pie':
        # como en panel-kicad, pero sin panel ni animación: la placa parada, con sus componentes hacia el frente
        # (para los módulos cuyo panel todavía no calza con la placa)
        leer_kicad(g, sys.argv[2])
        escena = g.g['scenes'][g.g.get('scene', 0)]
        g.g['nodes'].append(dict(name='placa', children=escena['nodes'], rotation=[0.7071068, 0, 0, 0.7071068]))
        escena['nodes'] = [len(g.g['nodes']) - 1]
        g.g['asset'] = dict(version='2.0', generator='portafolio/herramientas/stl_a_glb.py (placa exportada desde KiCad)')
        g.guardar(sys.argv[3])
    elif modo == 'panel-y-placa':
        # el panel y, a su derecha, la placa parada con los componentes hacia el frente, quietos y sin montar
        # (para los módulos cuyo panel todavía no calza con su placa)
        DE_PIE = True
        panel = leer_stl(sys.argv[2])
        leer_kicad(g, sys.argv[3])
        ancho_placa = float(sys.argv[4]) / 1000
        escena = g.g['scenes'][g.g.get('scene', 0)]
        ancho_panel = (max(p[0] for t in panel for p in t) - min(p[0] for t in panel for p in t)) / 1000
        g.g['nodes'].append(dict(name='placa', children=escena['nodes'], rotation=[0.7071068, 0, 0, 0.7071068],
                                 translation=[ancho_panel / 2 + 0.014 + ancho_placa / 2, 0, -0.004]))
        escena['nodes'] = [len(g.g['nodes']) - 1]
        g.g['scene'] = g.g.get('scene', 0)
        px, py = centrar(panel)
        g.pieza('panel', panel, CORAL, (px, py, 0))
        g.g['asset'] = dict(version='2.0', generator='portafolio/herramientas/stl_a_glb.py (placa exportada desde KiCad)')
        g.guardar(sys.argv[5])
    elif modo == 'panel-kicad':
        # el módulo armado: la placa detrás del panel (jacks y ejes pasan por sus perforaciones), las tapas de las perillas
        # y, en cada jack, golilla y tuerca; se separa un poco y vuelve a juntarse, como tacto48
        from math import sin, cos, pi
        DE_PIE = True
        panel = leer_stl(sys.argv[2])
        leer_kicad(g, sys.argv[3])
        escena = g.g['scenes'][g.g.get('scene', 0)]
        raices = escena['nodes']
        # placa: de KiCad (x, y hacia arriba = lado de componentes, z = y de KiCad hacia abajo) a panel parado:
        # giro de 90° en X (componentes hacia el panel, header arriba); su cara de arriba queda a alto_cuerpo del panel
        alto_cuerpo = float(sys.argv[4]) / 1000
        cara = 0.0016                                            # cara de componentes en KiCad (y = grosor de la placa)
        montada = (0, 0, -(cara + alto_cuerpo))
        g.g['nodes'].append(dict(name='placa', children=raices, rotation=[0.7071068, 0, 0, 0.7071068], translation=list(montada)))
        placa = len(g.g['nodes']) - 1
        escena['nodes'] = [placa]
        g.g['scene'] = g.g.get('scene', 0)
        px, py = centrar(panel)
        g.pieza('panel', panel, CORAL, (px, py, 0))
        g.g['scenes'][0]['nodes'] = escena['nodes'] if g.g['scene'] == 0 else g.g['scenes'][0]['nodes']
        g.g['animations'] = [dict(name='montaje', samplers=[], channels=[])]
        # como tacto48: armado, cada pieza se separa un poco en su dirección (la placa hacia atrás, tapas, tuercas y
        # golillas hacia adelante), queda separada y vuelve a juntarse; nada desaparece
        TOTAL, SEPARA, SEPARADO, JUNTA = 8.5, 1.5, 3.9, 6.4

        def canal(nodo, camino, claves):
            claves = sorted(claves)
            t = [c[0] for c in claves]
            v = [x for c in claves for x in c[1]]
            tipo = 'VEC4' if camino == 'rotation' else 'VEC3'
            at = g.accesor(g.vista(struct.pack('<%df' % len(t), *t)), 5126, len(t), 'SCALAR', [t[0]], [t[-1]])
            av = g.accesor(g.vista(struct.pack('<%df' % len(v), *v)), 5126, len(claves), tipo)
            a = g.g['animations'][0]
            a['samplers'].append(dict(input=at, output=av, interpolation='LINEAR'))
            a['channels'].append(dict(sampler=len(a['samplers']) - 1, target=dict(node=nodo, path=camino)))

        def ida_y_vuelta(nodo, junto, separado, pasos=16):
            """Junto hasta SEPARA, se separa hasta SEPARADO, queda, y vuelve a juntarse al final del ciclo."""
            claves = [(0, junto), (SEPARA, junto)]
            for t0, t1, a, b in ((SEPARA, SEPARADO, junto, separado), (JUNTA, TOTAL, separado, junto)):
                for k in range(1, pasos + 1):
                    f = k / pasos; f = f * f * (3 - 2 * f)
                    claves.append((t0 + (t1 - t0) * k / pasos, tuple(a[i] + (b[i] - a[i]) * f for i in range(3))))
                if t1 == SEPARADO: claves.append((JUNTA, separado))
            canal(nodo, 'translation', claves)

        ida_y_vuelta(placa, montada, (0, 0, montada[2] - 0.045))      # la placa se aleja 4,5 cm hacia atrás

        # tapas, golillas y tuercas (opcional, con la placa de KiCad y su centro, el mismo de --user-origin)
        if len(sys.argv) > 6:
            frente = max(p[2] for t in panel for p in t)                 # cara de adelante del panel (mm)
            fondo_rebaje = frente - 1.8                                  # fondo del rebaje alrededor de cada jack
            def malla_sola(nombre, tris, color, metal=False):
                nodo = g.pieza(nombre, tris, color)
                g.g['scenes'][0]['nodes'].remove(nodo); g.g['nodes'].pop()
                if metal:
                    g.g['materials'][-1]['pbrMetallicRoughness'].update(metallicFactor=1.0, roughnessFactor=0.3)
                return len(g.g['meshes']) - 1
            cuerpo, linea = tapa_perilla()
            m_tapa, m_linea = malla_sola('tapa', cuerpo, JADE), malla_sola('tapa-linea', linea, BLANCO_TAPA)
            m_golilla, m_tuerca = malla_sola('golilla', golilla(), METAL, True), malla_sola('tuerca', tuerca(), METAL, True)
            piezas = []                                                  # (malla, x, y, z de la base, gira)
            for x, y in piezas_kicad(sys.argv[6], sys.argv[7], r'RV\d+'):
                piezas += [(m_tapa, x, y, frente + 0.8, False), (m_linea, x, y, frente + 0.8, False)]
            for x, y in piezas_kicad(sys.argv[6], sys.argv[7], r'J\d+', 'Jack'):
                piezas += [(m_golilla, x, y, fondo_rebaje, False), (m_tuerca, x, y, fondo_rebaje + GOLILLA['alto'], True)]
            sale = {m_tapa: 18.0, m_linea: 18.0, m_tuerca: 10.0, m_golilla: 10.0}  # mm hacia adelante (golilla y tuerca juntas)
            for malla_id, x, y, z, gira in piezas:
                g.g['nodes'].append(dict(name=g.g['meshes'][malla_id]['name'], mesh=malla_id, translation=[x / 1000, y / 1000, z / 1000]))
                nodo = len(g.g['nodes']) - 1
                g.g['scenes'][0]['nodes'].append(nodo)
                ida_y_vuelta(nodo, (x / 1000, y / 1000, z / 1000), (x / 1000, y / 1000, (z + sale[malla_id]) / 1000))
                if gira:                                                 # la tuerca da dos vueltas al soltarse y al apretarse
                    rot = [(0, (0, 0, 0, 1)), (SEPARA, (0, 0, 0, 1))]
                    for t0, t1, a0, a1 in ((SEPARA, SEPARADO, 0, 4 * pi), (JUNTA, TOTAL, 4 * pi, 0)):
                        for k in range(1, 25):
                            f = k / 24; f = f * f * (3 - 2 * f)
                            a = a0 + (a1 - a0) * f
                            rot.append((t0 + (t1 - t0) * k / 24, (0, 0, sin(a / 2), cos(a / 2))))
                        if t1 == SEPARADO: rot.append((JUNTA, rot[-1][1]))
                    canal(nodo, 'rotation', rot)
        g.g['asset'] = dict(version='2.0', generator='portafolio/herramientas/stl_a_glb.py (placa exportada desde KiCad)')
        g.guardar(sys.argv[5])
    elif modo == 'bote':
        caja = leer_stl(sys.argv[2])
        cx, cy = centrar(caja)
        alto = max(p[2] for t in caja for p in t)     # los paneles quedan al ras del borde de la caja
        g.pieza('bote', caja, AMARILLO, (cx, cy, 0))
        x = HOLGURA_BOTE
        paneles = sys.argv[4:]
        for i, ruta in enumerate(paneles):
            panel = leer_stl(ruta)
            nombre = ruta.split('/')[-1].replace('_panel.stl', '').replace('.stl', '')
            nodo = g.pieza(nombre, panel, CORAL, (cx + x, cy + HOLGURA_BOTE, alto - 2.4))
            x += max(p[0] for t in panel for p in t)
            # cada panel baja en su turno, quedan todos montados y después suben juntos
            paso = 0.45 / len(paneles)
            baja = 0.05 + i * paso
            g.mover(nodo, [0, baja, baja + paso, 0.8, 0.92, 1.0], [0.035, 0.035, 0, 0, 0.035, 0.035], 9.0)
        g.guardar(sys.argv[3])
    else:
        tris = leer_stl(sys.argv[2])
        cx, cy = centrar(tris)
        g.pieza('bote', tris, CORAL, (cx, cy, 0))
        g.guardar(sys.argv[3])
