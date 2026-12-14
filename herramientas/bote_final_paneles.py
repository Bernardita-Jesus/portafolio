# Completa recursos/bote-final.glb (hecho con bote_linea_temporal.py ... final --modulo atenu --modulo suma): reordena
# los rieles según una lista de izquierda a derecha, con módulos con placa (atenu, suma; se repiten copiando sus
# nodos) y paneles sin placa de la carpeta de stl con su color (nombre:color), y hace que las tapas de las perillas de
# los módulos giren un poco de un lado a otro (animación en loop). Trabaja sobre el .glb ya hecho, así no hacen falta
# de nuevo las placas chufe y chufebu exportadas desde KiCad. Los paneles de los módulos quedan de su color, como en
# las fotos: atenu amarillo y suma naranjo (stl_a_glb.py panel-kicad los deja coral).
# Uso (desde la raíz del portafolio):
#   python3 herramientas/bote_final_paneles.py <bote-final.glb> <carpeta stl de popusintes-cajas-paneles> <salida.glb> \
#       atenu suma atenu secu:rosado envo:verde suma relo:morado
# colores: rosado, blanco, verde, morado, celeste
# En los paneles sin placa busca sus perforaciones en el .stl (por su radio, el de comun/constantes.scad de
# popusintes-cajas-paneles) y les pone lo que va ahí, con las mismas piezas que los módulos con placa: en cada jack el
# cuerpo roscado, la golilla y la tuerca, y en cada perilla la tapa Topper Knob Jade (que también gira un poco); además
# LED (también en la perforación de trimpot: todas las chicas llevan LED), perilla en la perforación grande de relo y knurlies (los tornillos de los rieles), para que no quede ninguna perforación vacía. Los módulos con placa también llevan
# sus knurlies.
import json, math, os, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stl_a_glb as base
from stl_a_glb import Glb, leer_stl, HOLGURA_BOTE
from bote_linea_temporal import CELESTE, GIRO_PERILLAS

# un color de PLA por panel (en lineal), para que se distingan de la caja celeste y entre sí; atenu y suma ya traen
# los suyos (amarillo y naranjo)
AMARILLO_ATENU, NARANJO_SUMA = [0.98, 0.86, 0.04, 1.0], [1.0, 0.238, 0.038, 1.0]
COLORES = dict(rosado=base.CORAL, blanco=[0.85, 0.85, 0.82, 1.0], verde=[0.05, 0.45, 0.20, 1.0],
               morado=[0.30, 0.12, 0.55, 1.0], celeste=CELESTE)
# aspereza del PLA impreso (caja y paneles): Glb.pieza(impresa=True) usa 0.38; aquí un poco más brillante
ASPEREZA_PLASTICO = 0.33
# metal de los jacks (golillas, tuercas, cuerpos roscados, bujes): un acero algo más oscuro que base.METAL, metálico
METAL_JACK = dict(baseColorFactor=[0.62, 0.62, 0.6, 1.0], metallicFactor=1.0, roughnessFactor=0.3)
ANCHO_MODULO = 0.0254             # m: atenu y suma miden 5 hp

RADIO_JACK, RADIO_PERILLA = 3.1, 3.3   # mm: RADIO_AGUJERO_JACK y RADIO_AGUJERO_PERILLA
RADIO_LED, RADIO_TRIMPOT, RADIO_BOTON, RADIO_TORNILLO = 2.2, 2.5, 4.4, 1.7
# paneles donde las perforaciones de perilla de cada columna van alternadas, de arriba hacia abajo: perilla, jack,
# perilla, jack (en secu, cada paso lleva su perilla y su jack). Arriba es la y más chica del .stl: el nombre y la
# versión van grabados abajo
ALTERNADOS = {'secu'}

def cilindro(r, alto, lados=32, z0=0.0):
    """Triángulos (mm) de un cilindro cerrado, eje en +z."""
    tris = []
    for i in range(lados):
        a, b = 2 * math.pi * i / lados, 2 * math.pi * (i + 1) / lados
        p0, p1 = (r * math.cos(a), r * math.sin(a)), (r * math.cos(b), r * math.sin(b))
        tris += [[(*p0, z0), (*p1, z0), (*p1, z0 + alto)], [(*p0, z0), (*p1, z0 + alto), (*p0, z0 + alto)],
                 [(0, 0, z0 + alto), (*p0, z0 + alto), (*p1, z0 + alto)], [(0, 0, z0), (*p1, z0), (*p0, z0)]]
    return tris

def agujeros(tris):
    """Perforaciones de un panel .stl: (x, y, radio) en mm, del centro de cada grupo de paredes verticales conectadas."""
    padre = {}
    def raiz(a):
        while padre.setdefault(a, a) != a:
            padre[a] = padre[padre[a]]; a = padre[a]
        return a
    for t in tris:
        u = [t[1][i] - t[0][i] for i in range(3)]; v = [t[2][i] - t[0][i] for i in range(3)]
        n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        if abs(n[2]) > 0.3 * math.sqrt(sum(c * c for c in n)):
            continue                          # solo paredes verticales
        claves = [(round(q[0], 3), round(q[1], 3)) for q in t]
        for c in claves[1:]:
            padre[raiz(c)] = raiz(claves[0])
    grupos = {}
    for c in list(padre):
        grupos.setdefault(raiz(c), []).append(c)
    salida = []
    for puntos in grupos.values():
        cx = sum(q[0] for q in puntos) / len(puntos); cy = sum(q[1] for q in puntos) / len(puntos)
        salida.append((cx, cy, sum(math.hypot(q[0] - cx, q[1] - cy) for q in puntos) / len(puntos)))
    return salida

def plastico(g, n_malla):
    """Le da a una malla ya guardada (en el sistema de los módulos: el panel en xy, su grosor en +z) el plástico
    impreso de Glb.pieza(impresa=True): coordenadas de textura para las capas de 0,2 mm, aspereza 0.38 y el mapa
    normal de herramientas/texturas (reutiliza la textura si el .glb ya la trae, como la caja del bote)."""
    prim = g.g['meshes'][n_malla]['primitives'][0]
    if 'TEXCOORD_0' in prim['attributes']: return
    def leer(n):
        a = g.g['accessors'][n]; v = g.g['bufferViews'][a['bufferView']]
        ini = v['byteOffset'] + a.get('byteOffset', 0)
        return struct.unpack_from('<%df' % (3 * a['count']), g.bin, ini), a['count']
    pos, cuenta = leer(prim['attributes']['POSITION']); nor, _ = leer(prim['attributes']['NORMAL'])
    capa = 12.8 / 1000
    uv = []
    for i in range(cuenta):
        x, y, z = pos[3 * i:3 * i + 3]
        if abs(nor[3 * i + 2]) > 0.7:     # cara del panel (impresa plana): capas en diagonal
            uv += [(x - y) / capa, (x + y) / capa]
        else:                              # cantos: capas a lo largo del grosor
            uv += [(x + y) / capa, z / capa]
    prim['attributes']['TEXCOORD_0'] = g.accesor(g.vista(struct.pack('<%df' % len(uv), *uv), 34962), 5126, cuenta, 'VEC2')
    material = g.g['materials'][prim['material']]
    material['pbrMetallicRoughness']['roughnessFactor'] = 0.38
    material['normalTexture'] = dict(index=textura_capas(g), texCoord=0, scale=0.35)

def tuercas_redondas(g):
    """Cambia la malla de las tuercas de los jacks (hexagonales en los .glb hechos antes) por la redonda moleteada de
    stl_a_glb.tuerca(); deja su material."""
    for malla_vieja in [m for m in g.g['meshes'] if m['name'] == 'tuerca']:
        n = g.pieza('tuerca-nueva', [[(q[0], -q[2], q[1]) for q in t] for t in base.tuerca()], [1, 1, 1, 1])
        g.g['scenes'][0]['nodes'].remove(n); g.g['nodes'].pop(); g.g['materials'].pop()
        nueva = g.g['meshes'].pop()['primitives'][0]
        malla_vieja['primitives'][0].update(attributes=nueva['attributes'], indices=nueva['indices'])

def brillo_plastico(g):
    """Todo lo que tiene la textura de capas (caja y paneles impresos) queda con ASPEREZA_PLASTICO."""
    for m in g.g['materials']:
        if 'normalTexture' in m: m['pbrMetallicRoughness']['roughnessFactor'] = ASPEREZA_PLASTICO

def textura_capas(g):
    """Índice de la textura de capas: la que ya trae el .glb (la de la caja) o una nueva; la deja anotada para que
    Glb.pieza(impresa=True) no la vuelva a agregar."""
    g.texturas = getattr(g, 'texturas', {})
    if base.TEXTURA_CAPAS not in g.texturas:
        hecha = next((m['normalTexture']['index'] for m in g.g['materials'] if 'normalTexture' in m), None)
        g.texturas[base.TEXTURA_CAPAS] = hecha if hecha is not None else g.textura(base.TEXTURA_CAPAS)
    return g.texturas[base.TEXTURA_CAPAS]

def leer_glb(ruta):
    d = open(ruta, 'rb').read()
    largo = struct.unpack('<I', d[12:16])[0]
    g = Glb(); g.g = json.loads(d[20:20 + largo]); g.bin = bytearray(d[20 + largo + 8:])
    return g

if __name__ == '__main__' and sys.argv[1] == '--plastico':
    # solo el plástico impreso (con su brillo) en los paneles y las tuercas redondas en un .glb de módulo (o la caja de
    # bote-linea-temporal.glb) (recursos/popusintes-atenu.glb, -suma.glb):
    #   python3 herramientas/bote_final_paneles.py --plastico <entrada.glb> <salida.glb>
    g = leer_glb(sys.argv[2])
    for nd in g.g['nodes']:
        if nd.get('name') in ('panel', 'panel-puesto') and 'mesh' in nd: plastico(g, nd['mesh'])
    tuercas_redondas(g)
    brillo_plastico(g)
    # el montaje es solo atrás y adelante: sin el giro de las tuercas de los .glb hechos antes
    for an in g.g.get('animations', []):
        an['channels'] = [c for c in an['channels']
                          if not (c['target']['path'] == 'rotation' and g.g['nodes'][c['target']['node']].get('name') == 'tuerca')]
        usados = sorted({c['sampler'] for c in an['channels']})
        nuevo = {v: k for k, v in enumerate(usados)}
        an['samplers'] = [an['samplers'][v] for v in usados]
        for c in an['channels']: c['sampler'] = nuevo[c['sampler']]
    g.guardar(sys.argv[3])
elif __name__ == '__main__':
    entrada, carpeta_stl, salida = sys.argv[1:4]
    orden = sys.argv[4:]
    g = leer_glb(entrada)
    nodos = g.g['nodes']
    def subarbol(i):
        return [i] + [k for c in nodos[i].get('children', []) for k in subarbol(c)]
    # modulo-1 es atenu y modulo-2 suma (el orden de --modulo en bote_linea_temporal.py)
    originales = {}
    for nombre, (mod, color) in (('atenu', ('modulo-1', AMARILLO_ATENU)), ('suma', ('modulo-2', NARANJO_SUMA))):
        n = next(i for i, nd in enumerate(nodos) if nd.get('name') == mod)
        originales[nombre] = n
        for k in subarbol(n):
            if nodos[k].get('name') in ('panel', 'panel-puesto'):
                g.g['materials'][g.g['meshes'][nodos[k]['mesh']]['primitives'][0]['material']]['pbrMetallicRoughness']['baseColorFactor'] = color
                plastico(g, nodos[k]['mesh'])   # PLA impreso, como la caja
    tuercas_redondas(g)   # antes de usar sus mallas en los paneles sin placa
    x0 = min(nodos[n]['translation'][0] for n in originales.values()) - ANCHO_MODULO / 2   # borde izquierdo del riel
    y, z = nodos[originales['atenu']]['translation'][1:]
    usados = set()
    # piezas de los módulos para reutilizar en los paneles sin placa (mallas en el sistema del módulo: eje en +z)
    malla = {nd['name']: nd['mesh'] for nd in nodos if nd.get('name') in ('tapa', 'tapa-linea', 'golilla', 'tuerca')}
    # las piezas nuevas se guardan como las de los módulos, con su eje en el +z de la malla (Glb.pieza pasa z arriba a
    # y arriba, así que antes se les gira (x, y, z) -> (x, -z, y)), para que DE_PIE las deje paradas igual que a las tapas
    al_modulo = lambda tris: [[(q[0], -q[2], q[1]) for q in t] for t in tris]
    cuerpo = g.pieza('cuerpo-jack', al_modulo(base.anillo_prisma(lambda a: 2.9, 1.8, 7.0)), METAL_JACK['baseColorFactor'])
    g.g['scenes'][0]['nodes'].remove(cuerpo); malla['cuerpo-jack'] = nodos[cuerpo]['mesh']
    g.g['materials'][-1]['pbrMetallicRoughness'].update(metallicFactor=1.0, roughnessFactor=0.3)
    # todo el metal de los jacks con el mismo material (METAL_JACK): golillas, tuercas, el cuerpo roscado de arriba y,
    # en los jacks de KiCad de atenu y suma, el buje y los terminales (mallas Hole, S, T y TN)
    for m in g.g['meshes']:
        if m['name'] in ('Hole', 'S', 'T', 'TN', 'golilla', 'tuerca', 'cuerpo-jack'):
            for pr in m['primitives']:
                g.g['materials'][pr['material']]['pbrMetallicRoughness'] = dict(METAL_JACK, baseColorFactor=list(METAL_JACK['baseColorFactor']))
    DE_PIE = [-0.7071068, 0, 0, 0.7071068]   # como los módulos: el +z de las piezas queda hacia arriba
    def pieza_nueva(nombre_malla, tris, color, metal=0.0, aspereza=0.5):
        n = g.pieza(nombre_malla, al_modulo(tris), color)
        g.g['scenes'][0]['nodes'].remove(n); malla[nombre_malla] = nodos[n]['mesh']
        g.g['materials'][-1]['pbrMetallicRoughness'].update(metallicFactor=metal, roughnessFactor=aspereza)
    # LED de 3 mm: cuerpo que llena la perforación y asoma 2,5 mm sobre el panel, con la punta redondeada
    pieza_nueva('led', cilindro(1.9, 3.0) + cilindro(1.5, 0.5, z0=3.0), [0.9, 0.05, 0.04, 1.0], aspereza=0.2)
    g.g['materials'][-1]['emissiveFactor'] = [0.6, 0.02, 0.01]   # que se vea encendido
    # knurlie (Befaco Knurlies M3): el tornillo con que los paneles se atornillan a los rieles del bote. De pie sobre
    # el panel: una golilla negra delgada, un cuerpo alto de metal gris oscuro con moleteado en diamante (para apretarlo
    # a mano) y arriba una cabeza redondeada con ranura en cruz y hexágono al centro. Medido sobre la foto del producto:
    # el cuerpo es más alto que ancho (unos 5,2 mm de diámetro y 4,6 mm de moleteado, 2 mm de cabeza)
    def moleteado(r, alto, hondo=0.18, lados=96, pisos=24, n=14, giro=1.1):
        def punto(i, k):
            a = 2 * math.pi * i / lados; z = alto * k / pisos
            rr = r - hondo * abs(math.sin(n * a + giro * z)) * abs(math.sin(n * a - giro * z))
            return (rr * math.cos(a), rr * math.sin(a), z)
        tris = []
        for i in range(lados):
            for k in range(pisos):
                a, b, c, d = punto(i, k), punto(i + 1, k), punto(i + 1, k + 1), punto(i, k + 1)
                tris += [[a, b, c], [a, c, d]]
        return tris
    def cupula(r, alto, z0, lados=48, pisos=6):
        tris = []
        for k in range(pisos):
            f0, f1 = k / pisos, (k + 1) / pisos
            r0, r1 = r * math.cos(f0 * math.pi / 4), r * math.cos(f1 * math.pi / 4)
            z_0, z_1 = z0 + alto * math.sin(f0 * math.pi / 2), z0 + alto * math.sin(f1 * math.pi / 2)
            for i in range(lados):
                a, b = 2 * math.pi * i / lados, 2 * math.pi * (i + 1) / lados
                p = lambda rr, aa, zz: (rr * math.cos(aa), rr * math.sin(aa), zz)
                tris += [[p(r0, a, z_0), p(r0, b, z_0), p(r1, b, z_1)], [p(r0, a, z_0), p(r1, b, z_1), p(r1, a, z_1)]]
        tope = z0 + alto
        rt = r * math.cos(math.pi / 4)
        tris += [[(0, 0, tope), (rt * math.cos(2 * math.pi * i / lados), rt * math.sin(2 * math.pi * i / lados), tope),
                  (rt * math.cos(2 * math.pi * (i + 1) / lados), rt * math.sin(2 * math.pi * (i + 1) / lados), tope)] for i in range(lados)]
        return tris
    GOLILLA_K, MOLETEADO, CABEZA = 0.45, 4.6, 2.0
    pieza_nueva('knurlie-golilla', cilindro(2.75, GOLILLA_K, 48), [0.012, 0.012, 0.013, 1.0], aspereza=0.7)
    pieza_nueva('knurlie', [[(x, y, z + GOLILLA_K) for x, y, z in t] for t in moleteado(2.6, MOLETEADO)]
                + cupula(2.6, CABEZA, GOLILLA_K + MOLETEADO), [0.32, 0.32, 0.33, 1.0], metal=0.85, aspereza=0.3)
    tope = GOLILLA_K + MOLETEADO + CABEZA + 0.01
    rendija = [t for a in (0, math.pi / 2) for t in
               [[(math.cos(a) * u - math.sin(a) * v, math.sin(a) * u + math.cos(a) * v, tope) for u, v in q]
                for q in (((-1.7, -0.25), (1.7, -0.25), (1.7, 0.25)), ((-1.7, -0.25), (1.7, 0.25), (-1.7, 0.25)))]]
    pieza_nueva('knurlie-hueco', cilindro(0.9, 0.01, 6, tope + 0.005) + rendija, [0.0, 0.0, 0.0, 1.0], aspereza=0.9)
    # knurlies de los módulos con placa: a 7,5 mm del borde izquierdo y 3 mm de arriba y abajo (como en los .stl),
    # en el sistema del módulo (centrado, cara del panel en z = 3 mm)
    for n_mod in originales.values():
        for ty in (-61.2, 61.2):
            for pieza in ('knurlie-golilla', 'knurlie', 'knurlie-hueco'):
                nodos.append(dict(name=pieza, mesh=malla[pieza], translation=[-0.0052, ty / 1000, 0.003]))
                nodos[n_mod].setdefault('children', []).append(len(nodos) - 1)
    for k, item in enumerate(orden):
        if item in originales:    # módulo: el primero usa el nodo original, los demás una copia
            n = originales[item] if item not in usados else base.copiar_nodos(g, originales[item])
            if item in usados:
                g.g['scenes'][0]['nodes'].append(n)
            usados.add(item)
            nodos[n] = dict(nodos[n], name=f'{item}-{k + 1}', translation=[x0 + ANCHO_MODULO / 2, y, z])
            x0 += ANCHO_MODULO
        else:                     # panel sin placa: parte en su esquina (como en bote_linea_temporal.py)
            nombre, color = item.split(':')
            tris = leer_stl(f'{carpeta_stl}/{nombre}_panel.stl')
            ancho = max(p[0] for t in tris for p in t) - min(p[0] for t in tris for p in t)
            nodo = g.pieza(nombre, tris, COLORES[color], impresa=True)   # PLA impreso, como la caja
            origen = [x0, y, z + (base.ALTO_3U / 2) / 1000]
            nodos[nodo]['translation'] = origen
            grosor = max(p[2] for t in tris for p in t)
            def poner(piezas, hx, hy, alto):     # alto: mm sobre la cara del panel
                hijos = []
                for pieza in piezas:
                    nodos.append(dict(name=pieza, mesh=malla[pieza], translation=[0, 0, 0]))
                    hijos.append(len(nodos) - 1)
                nodos.append(dict(name=f'{nombre}-pieza', children=hijos, rotation=DE_PIE,
                                  translation=[origen[0] + hx / 1000, origen[1] + (grosor + alto) / 1000, origen[2] - hy / 1000]))
                g.g['scenes'][0]['nodes'].append(len(nodos) - 1)
            lista = agujeros(tris)
            if nombre in ALTERNADOS:          # en cada columna, de arriba hacia abajo: perilla, jack, perilla, jack
                columnas = {}
                for k, (hx, hy, r) in enumerate(lista):
                    if abs(r - RADIO_PERILLA) < 0.1:
                        columnas.setdefault(round(hx, 1), []).append(k)
                for ks in columnas.values():
                    for j, k in enumerate(sorted(ks, key=lambda k: lista[k][1])):
                        if j % 2:
                            lista[k] = (lista[k][0], lista[k][1], RADIO_JACK)
            for hx, hy, r in lista:
                if abs(r - RADIO_JACK) < 0.1:
                    poner(['cuerpo-jack'], hx, hy, -2.5)
                    poner(['golilla'], hx, hy, 0)
                    poner(['tuerca'], hx, hy, 0.5)
                elif abs(r - RADIO_PERILLA) < 0.1:
                    poner(['tapa', 'tapa-linea'], hx, hy, 0.8)
                elif abs(r - RADIO_LED) < 0.1:
                    poner(['led'], hx, hy, -0.5)
                elif abs(r - RADIO_TRIMPOT) < 0.1:   # las perforaciones chicas llevan LED
                    poner(['led'], hx, hy, -0.5)
                elif abs(r - RADIO_BOTON) < 0.1:     # la perforación grande de relo también lleva perilla
                    poner(['tapa', 'tapa-linea'], hx, hy, 0.8)
                elif abs(r - RADIO_TORNILLO) < 0.1:   # las de los bordes, que van al riel del bote: knurlies
                    poner(['knurlie-golilla', 'knurlie', 'knurlie-hueco'], hx, hy, 0)
            x0 += ancho / 1000
    # perillas: cada tapa (y su línea) gira un poco de un lado a otro, desfasadas entre sí
    padre = {c: i for i, n in enumerate(nodos) for c in n.get('children', [])}
    def raiz(i):
        while i in padre: i = padre[i]
        return i
    grupos = {}
    for n, nodo in enumerate(nodos):
        if nodo.get('name') in ('tapa', 'tapa-linea') and 'translation' in nodo:
            grupos.setdefault((raiz(n),) + tuple(round(c, 6) for c in nodo['translation']), []).append(n)
    anim = dict(name='perillas', samplers=[], channels=[])
    tiempos = [GIRO_PERILLAS * j / 48 for j in range(49)]
    at = g.accesor(g.vista(struct.pack('<%df' % len(tiempos), *tiempos)), 5126, len(tiempos), 'SCALAR', [0.0], [GIRO_PERILLAS])
    for k, ns in enumerate(grupos.values()):
        desfase = (k * 0.37) % 1
        amplitud = math.radians(28 + 12 * ((k * 7) % 3))
        rot = []
        for t in tiempos:
            a = amplitud * math.sin(2 * math.pi * (t / GIRO_PERILLAS + desfase))
            rot += [0, 0, math.sin(a / 2), math.cos(a / 2)]   # eje de la perilla: z del módulo
        av = g.accesor(g.vista(struct.pack('<%df' % len(rot), *rot)), 5126, len(tiempos), 'VEC4')
        anim['samplers'].append(dict(input=at, output=av, interpolation='LINEAR'))
        for n in ns:
            anim['channels'].append(dict(sampler=len(anim['samplers']) - 1, target=dict(node=n, path='rotation')))
    g.g['animations'] = [anim]
    brillo_plastico(g)
    g.guardar(salida)
    print(len(grupos), 'perillas;', 'paneles hasta x =', round(x0, 4))
