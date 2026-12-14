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
#   python3 herramientas/bote_linea_temporal.py <carpeta hardware de bote> <carpeta stl de popusintes-cajas-paneles> recursos/bote-linea-temporal.glb sin-paneles
#       solo la caja cambiando de revisión en revisión (con la fuente y el bus desde rev-d), sin paneles; cada revisión
#       dura TRAMO_SIN_PANELES s (la carpeta de stl no se usa, pero se pasa igual)
#   opciones: --chufe <placa.glb> --chufebu <placa.glb> usan las placas exportadas desde KiCad (stl_a_glb.py placa, con
#       su acabado) en vez de las fotos; en final, --modulo <modulo.glb> (una o más veces, de izquierda a derecha) monta
#       los módulos con placa hechos con stl_a_glb.py panel-kicad en vez de los paneles de la lista; con módulos,
#       --panel <nombre> (una o más veces) agrega además paneles de la carpeta de stl a su izquierda, y --perillas hace
#       que las tapas de las perillas de los módulos giren un poco de un lado a otro (animación en loop de GIRO_PERILLAS s)
# La caja es celeste clarito (#95daf9), con el brillo y las capas de impresión del molde de la maceta.
# TRAMO (o TRAMO_SIN_PANELES) tiene que coincidir con el del script de proyectos/cajas-y-paneles-popusintesis.html.
import os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stl_a_glb as base
from stl_a_glb import Glb, leer_stl, malla, centrar, HOLGURA_BOTE

# colores en lineal (glTF): naranja #ff8637, tomado de la foto del filamento PLA Lite naranja de Bambu Lab,
# y celeste #61c0e2 para los paneles, tomado de la foto de un florero impreso en filamento celeste
NARANJA = [1.0, 0.238, 0.038, 1.0]
CELESTE = [0.119, 0.527, 0.760, 1.0]
CELESTE_CLARO = [0.30, 0.70, 0.95, 1.0]   # #95daf9, la caja de bote: PLA impreso, con el brillo y las capas del molde de maceta

# tiempos dentro de cada revisión (s), desde que aparece su caja
TRAMO = 10.0                      # duración de cada revisión (tiene que coincidir con el script de la página)
BAJAN = 4.2                       # hasta cuándo bajan los paneles, en escalera
CADA_BAJADA = 1.8                 # cuánto demora en bajar cada panel (se traslapan, así la escalera es continua)
SUBEN_DESDE, SUBEN_HASTA = 5.6, 7.4   # los paneles suben en escalera entre estos tiempos
CADA_SUBIDA = 1.0
CRECE_DESDE = 7.4                 # la caja se estira o encoge hacia la revisión siguiente hasta el final del tramo
TRAMO_SIN_PANELES, CRECE_SIN_PANELES = 5.0, 2.6   # sin paneles: la caja se ve un rato y se estira hacia la siguiente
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
GIRO_PERILLAS = 8.0               # s: duración del vaivén de las perillas (--perillas)

class Linea(Glb):
    def malla_id(self, nombre, tris, color, desplazar=(0, 0, 0), impresa=False):
        nodo = self.pieza(nombre, tris, color, desplazar, impresa)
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

def opcion(nombre, varias=False):
    """Saca de sys.argv las opciones --nombre <valor> (todas si varias) y devuelve sus valores."""
    valores = []
    while nombre in sys.argv:
        i = sys.argv.index(nombre)
        valores.append(sys.argv[i + 1]); del sys.argv[i:i + 2]
    return valores if varias else (valores[0] if valores else None)

if __name__ == '__main__':
    modulos = opcion('--modulo', varias=True)       # .glb de módulos con placa (panel-kicad), en vez de los paneles
    placas_kicad = {'chufe': opcion('--chufe'), 'chufebu': opcion('--chufebu')}   # .glb de KiCad, en vez de las fotos
    paneles_extra = opcion('--panel', varias=True)  # paneles sin placa, junto a los módulos (solo en final)
    perillas = '--perillas' in sys.argv
    if perillas: sys.argv.remove('--perillas')
    hardware, carpeta_stl, salida = sys.argv[1:4]
    final = sys.argv[4:5] == ['final']
    sin_paneles = sys.argv[4:5] == ['sin-paneles']
    if final:
        REVISIONES = REVISIONES[-1:]
        if modulos:
            REVISIONES = [(r, paneles_extra) for r, _ in REVISIONES]
    if sin_paneles:
        REVISIONES = [(r, []) for r, _ in REVISIONES]
        TRAMO, CRECE_DESDE = TRAMO_SIN_PANELES, CRECE_SIN_PANELES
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
        n_caja = g.nodo('bote-rev-' + r, g.malla_id('bote-rev-' + r, caja, CELESTE_CLARO, (cx, cy, 0), impresa=True))
        # paneles: una malla por tipo, reutilizada en cada revisión
        hijos, x = [], HOLGURA_BOTE
        for nombre in paneles:
            if nombre not in mallas_panel:
                panel = leer_stl(f'{carpeta_stl}/{nombre}_panel.stl')
                mallas_panel[nombre] = g.malla_id(nombre, panel, CELESTE)
                anchos[nombre] = max(p[0] for t in panel for p in t)
            hijos.append(g.nodo(nombre, mallas_panel[nombre], traslacion=list(base.a_gltf((0, 0, 0), (cx + x, cy + HOLGURA_BOTE, alto - 2.4)))))
            x += anchos[nombre]
        g.g['scenes'][0]['nodes'].append(n_caja)
        # módulos con placa (panel, placa de KiCad, tapas y tuercas, en reposo = montados): de pie con el panel al
        # frente en su .glb; aquí van acostados sobre los rieles, con la placa colgando hacia el piso de la caja
        if final:
            for k, ruta in enumerate(modulos):
                modulo = base.unir_glb(g, ruta, f'modulo-{k + 1}')
                ancho_mod = max(base.ancho_malla(g, n) for n in range(len(g.g['nodes'])) if g.g['nodes'][n].get('name') == 'panel') * 1000
                centro = (cx + x + ancho_mod / 2, cy + HOLGURA_BOTE + base.ALTO_3U / 2, alto - 2.4)
                g.g['nodes'][modulo].update(rotation=[-0.7071068, 0, 0, 0.7071068], translation=list(base.a_gltf(centro)))
                g.g['scenes'][0]['nodes'].append(modulo)
                for n in g.g['nodes']:            # el próximo módulo busca su propio panel
                    if n.get('name') == 'panel': n['name'] = 'panel-puesto'
                x += ancho_mod
        if hijos:
            g.g['scenes'][0]['nodes'].append(g.nodo('paneles-rev-' + r, hijos=hijos))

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
    # chufe, su convertidor y chufebu: visibles solo en las revisiones con postes. Con --chufe y --chufebu van las placas
    # exportadas desde KiCad (centradas con --user-origin, componentes hacia arriba) en vez de las fotos
    kicad = {}
    for nombre, ruta in placas_kicad.items():
        if ruta:
            kicad[nombre] = base.unir_glb(g, ruta, nombre)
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
    usadas = set()
    def copiar_o_usar(nombre):                    # la primera revisión usa la placa unida; las demás, una copia
        if nombre in usadas:
            return base.copiar_nodos(g, kicad[nombre])
        usadas.add(nombre)
        return kicad[nombre]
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
            if nombre in kicad or (nombre == 'convertidor' and 'chufe' in kicad):
                if nombre == 'convertidor':
                    continue                      # la placa de KiCad ya trae el convertidor
                centro = (centro[0], centro[1], centro[2] - 0.8)  # la placa de KiCad parte en su cara de abajo
                n = copiar_o_usar(nombre)
                g.g['nodes'][n].update(name=f'{nombre}-rev-{r}', translation=list(base.a_gltf(centro, (cx, cy, 0))))
            else:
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
        if perillas:              # salvo las perillas: cada tapa (y su línea) gira un poco de un lado a otro, desfasadas
            import math
            grupos = {}
            for n, nodo in enumerate(g.g['nodes']):
                if nodo.get('name') in ('tapa', 'tapa-linea') and 'translation' in nodo:
                    grupos.setdefault(tuple(round(c, 6) for c in nodo['translation']), []).append(n)
            for k, nodos in enumerate(grupos.values()):
                desfase = k * 0.37
                amplitud = math.radians(28 + 12 * ((k * 7) % 3))
                tiempos = [GIRO_PERILLAS * j / 48 for j in range(49)]
                rot = []
                for t in tiempos:
                    a = amplitud * math.sin(2 * math.pi * (t / GIRO_PERILLAS + desfase))
                    rot.append((0, 0, math.sin(a / 2), math.cos(a / 2)))   # eje de la perilla: z del módulo
                for nodo in nodos:
                    at = g.accesor(g.vista(struct.pack('<%df' % len(tiempos), *tiempos)), 5126, len(tiempos), 'SCALAR', [0.0], [GIRO_PERILLAS])
                    planos = [c for q in rot for c in q]
                    av = g.accesor(g.vista(struct.pack('<%df' % len(planos), *planos)), 5126, len(rot), 'VEC4')
                    an = g.g.setdefault('animations', [dict(name='perillas', samplers=[], channels=[])])[0]
                    an['samplers'].append(dict(input=at, output=av, interpolation='LINEAR'))
                    an['channels'].append(dict(sampler=len(an['samplers']) - 1, target=dict(node=nodo, path='rotation')))
    g.guardar(salida)
