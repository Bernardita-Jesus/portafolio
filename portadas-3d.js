// Portadas 3D del inicio: todos los modelos giran sincronizados, con un mismo reloj y la misma velocidad
// (20° por segundo). Cada uno conserva su ángulo de partida (el de su camera-orbit), así que siempre mantienen la
// misma diferencia entre sí, aunque carguen en distinto momento. Reemplaza al auto-rotate de cada visor, que parte
// cuando termina de cargar su modelo y por eso los desfasaba.
(function () {
  const GRADOS_POR_SEGUNDO = 20;
  const visores = [...document.querySelectorAll('model-viewer.portada-3d')].map((visor) => {
    const [theta, phi, radio] = visor.getAttribute('camera-orbit').trim().split(/\s+/);
    visor.removeAttribute('auto-rotate');
    return { visor, theta: parseFloat(theta), phi, radio, listo: false };
  });
  visores.forEach((v) => v.visor.addEventListener('load', () => { v.listo = true; }, { once: true }));
  const inicio = performance.now();
  function girar(ahora) {
    const giro = ((ahora - inicio) / 1000) * GRADOS_POR_SEGUNDO;
    for (const v of visores) {
      if (!v.listo) continue;
      // auto-rotate gira el modelo, no la cámara: para que giren hacia el mismo lado que antes, la cámara va al revés
      v.visor.cameraOrbit = `${v.theta - giro}deg ${v.phi} ${v.radio}`;
      v.visor.jumpCameraToGoal();
    }
    requestAnimationFrame(girar);
  }
  requestAnimationFrame(girar);
})();
