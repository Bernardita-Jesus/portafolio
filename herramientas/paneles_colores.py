"""Dibuja los paneles Popusíntesis uno al lado del otro, cada uno de un color, con su nombre abajo (como la figura
paneles-nombres de 2026-practica-bernardita-jesus/informe-practica/latex/paneles-portada.py, pero para la web).

Lee la silueta de cada panel exportada desde OpenSCAD como SVG (una proyección del .stl, con las perforaciones
caladas) y escribe un SVG por panel dentro de proyectos/cajas-y-paneles-popusintesis.html, entre los comentarios
<!-- paneles-colores --> y <!-- /paneles-colores -->.

Para exportar las siluetas (una por panel), con OpenSCAD:
    echo 'projection() import("<panel>.stl");' > <modulo>.scad && openscad -o <carpeta>/<modulo>.svg <modulo>.scad

Los módulos sin panel diseñado (parla) van como panel ciego, solo con los tornillos:
    openscad -D HP=<hp> -o <carpeta>/<modulo>.svg herramientas/panel_ciego.scad

Uso (desde la raíz del portafolio):
    python3 herramientas/paneles_colores.py <carpeta con los .svg de las siluetas>
"""
import re
import sys
from pathlib import Path

# mismos colores por módulo que en el informe de la práctica; atenu y parla (que no estaban) con uno nuevo.
# parla tiene placa pero todavía no panel: va como panel ciego (herramientas/panel_ciego.scad), con el ancho de su
# placa (5 hp)
COLORES = {
    "ataconso": "F27BAA", "atenu": "8C9EFF", "compa": "FFA96B", "envo": "F5CC3D", "noti": "6FD3A0",
    "pane": "6BB8EE", "parla": "C8A27C", "recta": "A98BE8", "relo": "D68BDA", "rerelo": "4FC6BD", "secu": "F58E7A", "suma": "A9CC6B",
}
PAGINA = Path(__file__).resolve().parent.parent / "proyectos" / "cajas-y-paneles-popusintesis.html"
INICIO, FIN = "<!-- paneles-colores -->", "<!-- /paneles-colores -->"
ALTO = 128.4  # alto de un panel 3U (mm)


def silueta(ruta):
    """El contorno del panel y sus perforaciones como un solo camino SVG, con y hacia abajo desde el borde de arriba."""
    texto = ruta.read_text()
    d = re.search(r'd="([^"]+)"', texto).group(1)
    trazos, ancho = [], 0.0
    for parte in re.split(r"M", d)[1:]:
        puntos = [(float(x), float(y) + ALTO) for x, y in re.findall(r"(-?[\d.e-]+),(-?[\d.e-]+)", parte)]
        ancho = max([ancho] + [x for x, _ in puntos])
        trazos.append("M" + "L".join(f"{x:.2f},{y:.2f}" for x, y in puntos) + "Z")
    return "".join(trazos), ancho


def main(carpeta):
    carpeta = Path(carpeta)
    bloque = [INICIO, '      <div class="paneles-colores">']
    for modulo, color in COLORES.items():
        camino, ancho = silueta(carpeta / f"{modulo}.svg")
        bloque.append(
            f'        <figure>\n'
            f'          <svg viewBox="0 0 {ancho:.2f} {ALTO}" style="--ancho: {ancho:.2f}" role="img" aria-label="Panel de {modulo}">'
            f'<path fill="#{color}" fill-rule="evenodd" d="{camino}"/></svg>\n'
            f'          <figcaption>{modulo}</figcaption>\n'
            f'        </figure>')
    bloque.append("      </div>")
    bloque.append("      " + FIN)
    pagina = PAGINA.read_text()
    i, j = pagina.index(INICIO), pagina.index(FIN) + len(FIN)
    PAGINA.write_text(pagina[:i] + "\n".join(bloque) + pagina[j:])


if __name__ == "__main__":
    main(sys.argv[1])
