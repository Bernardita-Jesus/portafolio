// panel_ciego.scad
// silueta de un panel ciego (solo los tornillos de montaje), para los módulos que tienen placa pero todavía no tienen
// panel diseñado, en la fila de paneles en colores (herramientas/paneles_colores.py). Usa la biblioteca común de
// popusintes-cajas-paneles, clonada al lado del portafolio. Uso, desde la raíz del portafolio:
//   openscad -D HP=5 -o <carpeta>/<modulo>.svg herramientas/panel_ciego.scad

include <../../popusintes-cajas-paneles/comun/comun.scad>

HP = 5;

projection()
  difference() {
    panel_base(MODULO_ANCHO * HP, MODULO_ALTURA_3U);
    agujeros_tornillos(MODULO_ANCHO * HP, MODULO_ALTURA_3U);
  }
