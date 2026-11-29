# Línea temporal de bote en un solo .glb: las 5 revisiones con sus paneles Popusíntesis y una animación en loop.
# En cada revisión: aparece la caja y los paneles bajan desde fuera del cuadro uno tras otro, en escalera, de izquierda
# a derecha; quedan montados un rato, suben (también en escalera) hasta salir del cuadro, y la caja se estira o encoge
# hasta las medidas exteriores de la revisión siguiente, que la reemplaza.
# Desde rev-d la caja tiene postes en el piso, y ahí van atornilladas la fuente chufe y el bus chufebu: placas con
# la foto como cara (estilo escáner 3D de baja fidelidad), recortadas de herramientas/fotos/chufe-chufebu.jpg.
# Caja naranja y paneles celestes (colores de filamentos de Bambu Lab).
# Uso (desde la raíz del portafolio):
#   python3 herramientas/bote_linea_temporal.py <carpeta hardware de bote> <carpeta stl de popusintes-cajas-paneles> recursos/bote-linea-temporal.glb
#   python3 herramientas/bote_linea_temporal.py <carpeta hardware de bote> <carpeta stl de popusintes-cajas-paneles> recursos/bote-final.glb final
#       solo la última revisión, quieta, con los paneles montados (sin animación)
# TRAMO tiene que coincidir con el del script de proyectos/cajas-y-paneles-popusintesis.html.
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stl_a_glb as base
from stl_a_glb import Glb, leer_stl, malla, centrar, HOLGURA_BOTE

# colores en lineal (glTF): naranja #ff8637, tomado de la foto del filamento PLA Lite naranja de Bambu Lab,
# y celeste #61c0e2 para los paneles, tomado de la foto de un florero impreso en filamento celeste
NARANJA = [1.0, 0.238, 0.038, 1.0]
CELESTE = [0.119, 0.527, 0.760, 1.0]

# tiempos dentro de cada revisión (s), desde que aparece su caja
TRAMO = 10.0                      # duración de cada revisión (tiene que coincidir con el script de la página)
BAJAN = 4.2                       # hasta cuándo bajan los paneles, en escalera
CADA_BAJADA = 1.8                 # cuánto demora en bajar cada panel (se traslapan, así la escalera es continua)
SUBEN_DESDE, SUBEN_HASTA = 5.6, 7.4   # los paneles suben en escalera entre estos tiempos
CADA_SUBIDA = 1.0
CRECE_DESDE = 7.4                 # la caja se estira o encoge hacia la revisión siguiente hasta el final del tramo
ALTO_PANELES = 0.45               # cuánto suben los paneles (m): lo suficiente para salir del cuadro
P30 = ['secu', 'relo', 'recta', 'rerelo']
REVISIONES = [('a', P30 + ['envo', 'compa', 'suma']), ('b', P30), ('c', P30 + ['envo', 'compa']),
              ('d', P30 + ['envo', 'compa']), ('e', P30 + ['envo', 'compa'])]

# fuente chufe y bus chufebu (medidas y postes de bote_caja.scad): placa [x, y] en mm, esquina en la caja de rev-d y
# rev-e, alto de los postes, foto. La caja tiene pared de 2 mm, 132.8 mm de fondo exterior
PARED = 2.0
CHUFE_ESQUINA = (PARED + 1 + 4.6, 132.8 / 2 - 50.36)
PLACAS = [
    ('chufe', (50, 65), CHUFE_ESQUINA, 11, 'herramientas/fotos/chufe-pcb.jpg', [0.10, 0.03, 0.22, 1.0]),
    ('chufebu', (100, 40), (CHUFE_ESQUINA[0] + 50 + 5, 132.8 / 2 - 20), 6, 'herramientas/fotos/chufebu-pcb.jpg', [0.01, 0.06, 0.25, 1.0]),
]
# convertidor DC-DC de chufe (YLPTEC URA2412YMD-20WR3): bloque negro con la foto de su etiqueta arriba, medido sobre la foto
CONVERTIDOR = dict(x=(14, 35.5), y=(15.6, 50.7), alto=10.2, foto='herramientas/fotos/chufe-convertidor.jpg')
CON_PLACAS = ('d', 'e')

def suave(k):                     # aceleración y frenado
    return k * k * (3 - 2 * k)

def frena(k):                     # llega frenando de a poco (para que los paneles se posen suave)
    return 1 - (1 - k) ** 3

def arranca(k):                   # parte despacio y acelera
    return k ** 3

PASOS = 16                        # claves por movimiento: más claves, curva más suave

class Linea(Glb):
    def malla_id(self, nombre, tris, color, desplazar=(0, 0, 0)):
        nodo = self.pieza(nombre, tris, color, desplazar)
        self.g['scenes'][0]['nodes'].remove(nodo)
        self.g['nodes'].pop()     # la malla queda; el nodo lo crea quien la usa
        return len(self.g['meshes']) - 1

    def nodo(self, nombre, malla=None, hijos=None, traslacion=None):
        n = dict(name=nombre)
        if malla is not None: n['mesh'] = malla
        if hijos: n['children'] = hijos
        if traslacion: n['translation'] = traslacion
        self.g['nodes'].append(n)
        return len(self.g['nodes']) - 1

    def canal(self, nodo, camino, tiempos, valores):
        at = self.accesor(self.vista(struct.pack('<%df' % len(tiempos), *tiempos)), 5126, len(tiempos), 'SCALAR', [tiempos[0]], [tiempos[-1]])
        planos = [c for v in valores for c in v]
        av = self.accesor(self.vista(struct.pack('<%df' % len(planos), *planos)), 5126, len(valores), 'VEC3')
        if 'animations' not in self.g:
            self.g['animations'] = [dict(name='linea-temporal', samplers=[], channels=[])]
        a = self.g['animations'][0]
        a['samplers'].append(dict(input=at, output=av, interpolation='LINEAR'))
        a['channels'].append(dict(sampler=len(a['samplers']) - 1, target=dict(node=nodo, path=camino)))

if __name__ == '__main__':
    hardware, carpeta_stl, salida = sys.argv[1:4]
    final = sys.argv[4:5] == ['final']
    if final:
        REVISIONES = REVISIONES[-1:]
    g = Linea()
    total = TRAMO * len(REVISIONES)
    e = 0.001                     # para cambios instantáneos
    mallas_panel, anchos = {}, {}
    medidas = []
    for r, _ in REVISIONES:
        caja = leer_stl(f'{hardware}/bote-v-0-rev-{r}-fab/bote-v-0-rev-{r}.stl')
        xs = [p[0] for t in caja for p in t]; zs = [p[2] for t in caja for p in t]
        medidas.append((max(xs) - min(xs), max(zs)))
    for i, (r, paneles) in enumerate(REVISIONES):
        caja = leer_stl(f'{hardware}/bote-v-0-rev-{r}-fab/bote-v-0-rev-{r}.stl')
        cx, cy = centrar(caja)
        ancho, alto = medidas[i]
        siguiente = medidas[(i + 1) % len(REVISIONES)]
        n_caja = g.nodo('bote-rev-' + r, g.malla_id('bote-rev-' + r, caja, NARANJA, (cx, cy, 0)))
        # paneles: una malla por tipo, reutilizada en cada revisión
        hijos, x = [], HOLGURA_BOTE
        for nombre in paneles:
            if nombre not in mallas_panel:
                panel = leer_stl(f'{carpeta_stl}/{nombre}_panel.stl')
                mallas_panel[nombre] = g.malla_id(nombre, panel, CELESTE)
                anchos[nombre] = max(p[0] for t in panel for p in t)
            hijos.append(g.nodo(nombre, mallas_panel[nombre], traslacion=list(base.a_gltf((0, 0, 0), (cx + x, cy + HOLGURA_BOTE, alto - 2.4)))))
            x += anchos[nombre]
        n_paneles = g.nodo('paneles-rev-' + r, hijos=hijos)
        g.g['scenes'][0]['nodes'] += [n_caja, n_paneles]

        t0 = i * TRAMO
        ultimo = i == len(REVISIONES) - 1
        # la caja: visible durante su tramo; al final se deforma hacia las medidas de la siguiente
        tiempos, escalas = [], []
        def clave(t, v): tiempos.append(t); escalas.append(v)
        if i > 0:
            clave(0, (0, 0, 0)); clave(t0 - e, (0, 0, 0))
        clave(t0, (1, 1, 1)); clave(t0 + CRECE_DESDE, (1, 1, 1))
        for k in range(1, PASOS + 1):
            f = suave(k / PASOS)
            clave(t0 + CRECE_DESDE + (TRAMO - CRECE_DESDE - 2 * e) * k / PASOS,
                  (1 + (siguiente[0] / ancho - 1) * f, 1 + (siguiente[1] / alto - 1) * f, 1))
        clave(t0 + TRAMO - e, (0, 0, 0))
        if not ultimo:
            clave(total, (0, 0, 0))
        g.canal(n_caja, 'scale', tiempos, escalas)

        # cada panel: baja en su turno (en escalera), queda montado, sube en su turno y queda fuera del cuadro
        n = len(hijos)
        for j, hijo in enumerate(hijos):
            x0, y0, z0 = g.g['nodes'][hijo]['translation']
            tiempos, pos, esc = [], [], []
            def clave_p(t, h, v): tiempos.append(t); pos.append((x0, y0 + h, z0)); esc.append(v)
            baja = t0 + (BAJAN - CADA_BAJADA) * j / max(n - 1, 1)
            sube = t0 + SUBEN_DESDE + (SUBEN_HASTA - SUBEN_DESDE - CADA_SUBIDA) * j / max(n - 1, 1)
            if i > 0:
                clave_p(0, ALTO_PANELES, (0, 0, 0)); clave_p(t0 - e, ALTO_PANELES, (0, 0, 0))
            clave_p(t0, ALTO_PANELES, (1, 1, 1))
            if baja > t0: clave_p(baja, ALTO_PANELES, (1, 1, 1))
            for k in range(1, PASOS + 1):
                clave_p(baja + CADA_BAJADA * k / PASOS, ALTO_PANELES * (1 - frena(k / PASOS)), (1, 1, 1))
            clave_p(sube, 0, (1, 1, 1))
            for k in range(1, PASOS + 1):
                clave_p(sube + CADA_SUBIDA * k / PASOS, ALTO_PANELES * arranca(k / PASOS), (1, 1, 1))
            clave_p(t0 + TRAMO - e, ALTO_PANELES, (0, 0, 0))
            if not ultimo:
                clave_p(total, ALTO_PANELES, (0, 0, 0))
            g.canal(hijo, 'translation', tiempos, pos)
            g.canal(hijo, 'scale', tiempos, esc)
    # chufe, su convertidor y chufebu: visibles solo en las revisiones con postes
    mallas = {}
    for nombre, (px, py), esquina, poste, foto, canto in PLACAS:
        nodo = g.placa(nombre, py / 1000, px / 1000, 0.0016, foto, acostada=True, canto=canto)
        mallas[nombre] = g.g['nodes'][nodo]['mesh']
        g.g['scenes'][0]['nodes'].remove(nodo); g.g['nodes'].pop()
    cx0, cy0 = CONVERTIDOR['x'], CONVERTIDOR['y']
    nodo = g.placa('convertidor', (cy0[1] - cy0[0]) / 1000, (cx0[1] - cx0[0]) / 1000, CONVERTIDOR['alto'] / 1000,
                   CONVERTIDOR['foto'], acostada=True, canto=[0.02, 0.02, 0.02, 1.0])
    mallas['convertidor'] = g.g['nodes'][nodo]['mesh']
    g.g['scenes'][0]['nodes'].remove(nodo); g.g['nodes'].pop()
    for i, (r, _) in enumerate(REVISIONES):
        if r not in CON_PLACAS:
            continue
        caja = leer_stl(f'{hardware}/bote-v-0-rev-{r}-fab/bote-v-0-rev-{r}.stl')
        cx, cy = centrar(caja)
        t0 = i * TRAMO
        piezas = []
        for nombre, (px, py), esquina, poste, foto, canto in PLACAS:
            z = PARED + poste + 0.8                              # centro de la placa, sobre sus postes
            centro = (esquina[0] + px / 2, esquina[1] + py / 2, z)
            piezas.append((nombre, centro))
            if nombre == 'chufe':
                conv = (esquina[0] + sum(cx0) / 2, esquina[1] + sum(cy0) / 2, z + 0.8 + CONVERTIDOR['alto'] / 2)
                piezas.append(('convertidor', conv))
        for nombre, centro in piezas:
            n = g.nodo(f'{nombre}-rev-{r}', mallas[nombre], traslacion=list(base.a_gltf(centro, (cx, cy, 0))))
            g.g['scenes'][0]['nodes'].append(n)
            tiempos, esc = [], []
            if i > 0:
                tiempos += [0, t0 - e]; esc += [(0, 0, 0), (0, 0, 0)]
            tiempos += [t0, t0 + TRAMO - 2 * e, t0 + TRAMO - e]; esc += [(1, 1, 1), (1, 1, 1), (0, 0, 0)]
            if i < len(REVISIONES) - 1:
                tiempos.append(total); esc.append((0, 0, 0))
            g.canal(n, 'scale', tiempos, esc)
    if final:                     # quieta: cada pieza en su posición montada
        g.g.pop('animations', None)
    g.guardar(salida)
