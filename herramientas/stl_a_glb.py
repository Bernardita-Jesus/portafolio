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
#   python3 herramientas/stl_a_glb.py panel-kicad <panel.stl> <placa.glb> <alto cuerpo mm> recursos/popusintes-<nombre>.glb
#       el panel con la placa exportada desde KiCad con sus componentes, por ejemplo:
#         kicad-cli pcb export glb --subst-models --include-silkscreen --include-soldermask --include-pads
#           --include-tracks --user-origin <centro de la placa, ej. 42.5x80mm> -o placa.glb <placa>.kicad_pcb
#       la placa va centrada detrás del panel con el header arriba (como en <modulo>_panel.scad) y con su cara de
#       componentes a <alto cuerpo> del panel (el cuerpo de los jacks), así jacks y potenciómetros pasan por sus
#       perforaciones. La placa se aleja del panel hacia atrás y vuelve a montarse (animación en el .glb)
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

    def pieza(self, nombre, tris, color, desplazar=(0, 0, 0)):
        pos, nor, idx = malla(tris, desplazar)
        ap = self.accesor(self.vista(struct.pack('<%df' % (3 * len(pos)), *[c for p in pos for c in p]), 34962),
                          5126, len(pos), 'VEC3', [min(p[i] for p in pos) for i in range(3)], [max(p[i] for p in pos) for i in range(3)])
        an = self.accesor(self.vista(struct.pack('<%df' % (3 * len(nor)), *[c for p in nor for c in p]), 34962), 5126, len(nor), 'VEC3')
        grande = len(pos) > 65535
        ai = self.accesor(self.vista(struct.pack('<%d%s' % (len(idx), 'I' if grande else 'H'), *idx), 34963),
                          5125 if grande else 5123, len(idx), 'SCALAR')
        self.g['materials'].append(dict(name=nombre, pbrMetallicRoughness=dict(baseColorFactor=color, metallicFactor=0.0, roughnessFactor=0.75)))
        self.g['meshes'].append(dict(name=nombre, primitives=[dict(attributes=dict(POSITION=ap, NORMAL=an), indices=ai,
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

def centrar(tris):
    xs = [p[0] for t in tris for p in t]; ys = [p[1] for t in tris for p in t]
    return (-(min(xs) + max(xs)) / 2, -(min(ys) + max(ys)) / 2)

if __name__ == '__main__':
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
    elif modo == 'panel-kicad':
        DE_PIE = True
        panel = leer_stl(sys.argv[2])
        d = open(sys.argv[3], 'rb').read()
        largo_json = struct.unpack('<I', d[12:16])[0]
        g.g = json.loads(d[20:20 + largo_json])
        g.bin = bytearray(d[20 + largo_json + 8:20 + largo_json + 8 + struct.unpack('<I', d[20 + largo_json:24 + largo_json])[0]])
        # máscara de soldadura negra, como las placas de popusintes (KiCad la exporta verde y semitransparente)
        for m in g.g['materials']:
            c = m.get('pbrMetallicRoughness', {}).get('baseColorFactor')
            if c and [round(x, 2) for x in c] == [0.08, 0.2, 0.14, 0.83]:
                m['pbrMetallicRoughness']['baseColorFactor'] = [0.012, 0.012, 0.014, 0.97]
        escena = g.g['scenes'][g.g.get('scene', 0)]
        raices = escena['nodes']
        # placa: de KiCad (x, y hacia arriba = lado de componentes, z = y de KiCad hacia abajo) a panel parado:
        # giro de 90° en X (componentes hacia el panel, header arriba); su cara de arriba queda a alto_cuerpo del panel
        alto_cuerpo = float(sys.argv[4]) / 1000
        cara = 0.0016                                            # cara de componentes en KiCad (y = grosor de la placa)
        montada = -(cara + alto_cuerpo)
        afuera = montada - 0.035                                 # 3,5 cm más atrás
        g.g['nodes'].append(dict(name='placa', children=raices, rotation=[0.7071068, 0, 0, 0.7071068], translation=[0, 0, afuera]))
        placa = len(g.g['nodes']) - 1
        escena['nodes'] = [placa]
        g.g['scene'] = g.g.get('scene', 0)
        px, py = centrar(panel)
        nodo_panel = g.pieza('panel', panel, CORAL, (px, py, 0))
        g.g['scenes'][0]['nodes'] = escena['nodes'] if g.g['scene'] == 0 else g.g['scenes'][0]['nodes']
        # animación: afuera, se acerca y se monta (jacks y ejes entran en sus perforaciones), queda, se vuelve a alejar
        tiempos = [0, 1.2, 2.8, 5.0, 6.6, 7.2]
        zs = [afuera, afuera, montada, montada, afuera, afuera]
        ct, cv = [], []
        for k in range(len(tiempos) - 1):
            for j in range(12):
                f = j / 12; f = f * f * (3 - 2 * f)
                ct.append(tiempos[k] + (tiempos[k + 1] - tiempos[k]) * j / 12)
                cv.append((0, 0, zs[k] + (zs[k + 1] - zs[k]) * f))
        ct.append(tiempos[-1]); cv.append((0, 0, zs[-1]))
        at = g.accesor(g.vista(struct.pack('<%df' % len(ct), *ct)), 5126, len(ct), 'SCALAR', [0.0], [tiempos[-1]])
        av = g.accesor(g.vista(struct.pack('<%df' % (3 * len(cv)), *[c for v in cv for c in v])), 5126, len(cv), 'VEC3')
        g.g['animations'] = [dict(name='montaje-placa', samplers=[dict(input=at, output=av, interpolation='LINEAR')],
                                  channels=[dict(sampler=0, target=dict(node=placa, path='translation'))])]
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
