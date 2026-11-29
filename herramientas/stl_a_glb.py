# Convierte los .stl exportados desde OpenSCAD (cajas y paneles Popusíntesis, caja bote) a .glb para model-viewer.
# Python puro (sin numpy). OpenSCAD usa Z hacia arriba y milímetros; glTF usa Y hacia arriba y metros.
# Uso (desde la raíz del portafolio):
#   python3 herramientas/stl_a_glb.py modulo <caja.stl> <panel.stl> recursos/popusintes-<nombre>.glb
#       caja y panel juntos, de pie con el panel al frente: el panel se separa de la caja y vuelve a calzar (animación en el .glb)
#   python3 herramientas/stl_a_glb.py panel <panel.stl> recursos/popusintes-<nombre>.glb
#       solo el panel, de pie y quieto (cada panel irá con su PCB, que se agregará después)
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
HOLGURA_BOTE = 2.2                       # pared de 2 mm + la mitad de los 0.4 mm de holgura del asiento

def leer_stl(ruta):
    d = open(ruta, 'rb').read()
    n = struct.unpack('<I', d[80:84])[0]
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
