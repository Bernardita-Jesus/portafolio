// Visor 3D de los proyectos (maceta, caja MIDI): arrastrar el modelo lo gira
// sin detener la animación. Un clic (o toque) sin arrastrar lo pausa: se
// detienen la animación y el giro automático. Otro clic lo vuelve a mover;
// si no, tras 4 segundos sin interacción vuelve a animarse solo.
(function () {
  const ESPERA = 4000;      // ms sin interacción antes de reanudar
  const MOVIMIENTO = 6;     // px: más que esto ya es arrastrar, no clic
  const CERCA_TELEFONO = 0.78; // en el teléfono, la cámara al 78 % de la distancia
  document.querySelectorAll('.modelos-3d model-viewer:not([data-fijo])').forEach((visor) => {
    visor.addEventListener('load', () => {
      const o = visor.getCameraOrbit();
      let radio = o.radius;
      // En el teléfono la cámara se acerca (el visor es angosto y el modelo se veía lejos)
      if (window.matchMedia('(max-width: 640px)').matches) {
        // los instrumentos de grabaciones-de-sonido van en recuadros chicos de a dos: ahí la cámara se aleja un poco
        // (más pequeños y sin cortarse); en el resto de los proyectos se acerca
        const porDefecto = visor.closest('.instrumentos-3d') ? 1.05 : CERCA_TELEFONO;
        const cerca = parseFloat(visor.dataset.cercaTelefono) || porDefecto; // se puede ajustar por modelo
        radio = o.radius * cerca;
        visor.cameraOrbit = `${o.theta}rad ${o.phi}rad ${radio}m`;
        visor.jumpCameraToGoal();
      }
      // Solo se puede acercar: la vista inicial es la más lejana permitida
      visor.maxCameraOrbit = `auto auto ${radio}m`;
    }, { once: true });
    let temporizador = null;
    let inicio = null;
    const reanudar = () => {
      temporizador = null;
      visor.play();          // si el modelo no tiene animación, no hace nada
      visor.autoRotate = true;
    };
    const esperarYReanudar = () => {
      clearTimeout(temporizador);
      temporizador = setTimeout(reanudar, ESPERA);
    };
    visor.addEventListener('pointerdown', (e) => {
      inicio = { x: e.clientX, y: e.clientY };
    });
    visor.addEventListener('pointerup', (e) => {
      if (!inicio) return;
      const movio = Math.hypot(e.clientX - inicio.x, e.clientY - inicio.y) > MOVIMIENTO;
      inicio = null;
      if (movio) return;            // fue un arrastre: solo se giró
      if (temporizador) {           // clic estando en pausa: vuelve a moverse al tiro
        clearTimeout(temporizador);
        reanudar();
        return;
      }
      visor.pause();                // clic estando en movimiento: pausa
      visor.autoRotate = false;
      esperarYReanudar();
    });
    // Si está en pausa y la persona sigue girando o acercando, se reinicia la espera
    visor.addEventListener('camera-change', (e) => {
      if (e.detail.source === 'user-interaction' && temporizador) esperarYReanudar();
    });
  });
})();
