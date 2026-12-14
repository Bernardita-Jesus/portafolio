// Bitácora: páginas escaneadas apiladas que se dan vuelta como en un cuaderno.
// Cada cierto tiempo la página de arriba gira desde su borde izquierdo y deja ver
// la siguiente; al terminar pasa al fondo de la pila. Un clic pasa de página.
(function () {
  const ESPERA = 3500;   // ms que se queda cada página antes de darse vuelta
  const GIRO = 1100;     // ms que dura el giro (igual que la animación en style.css)
  const quieto = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  document.querySelectorAll('.bitacora').forEach((libro) => {
    const paginas = Array.from(libro.querySelectorAll('.pagina'));
    if (paginas.length === 0) { libro.hidden = true; return; }

    // el cuaderno toma la proporción del primer escaneo
    // y, junto a la foto principal, ocupa solo el espacio que queda bajo el texto
    // (así termina a la misma altura que la foto)
    const primera = paginas[0];
    const ajustar = () => {
      if (!primera.naturalWidth) return;
      const prop = primera.naturalWidth / primera.naturalHeight;
      libro.style.aspectRatio = `${primera.naturalWidth} / ${primera.naturalHeight}`;
      const lado = libro.closest('.foto-lado');
      const foto = lado && lado.querySelector(':scope > img');
      libro.style.width = '';
      if (!foto || window.matchMedia('(max-width: 640px)').matches) return;
      const alto = foto.getBoundingClientRect().bottom - libro.getBoundingClientRect().top;
      const ancho = Math.min(libro.parentElement.clientWidth, alto * prop);
      if (ancho > 120) libro.style.width = `${ancho}px`;
    };
    primera.complete ? ajustar() : primera.addEventListener('load', ajustar);
    const foto = libro.closest('.foto-lado')?.querySelector(':scope > img');
    if (foto && !foto.complete) foto.addEventListener('load', ajustar);
    window.addEventListener('resize', ajustar);

    let orden = paginas.slice(); // orden[0] es la página de arriba
    let girando = false;
    const apilar = () => orden.forEach((p, i) => { p.style.zIndex = orden.length - i; });
    apilar();
    if (paginas.length < 2) return;

    const pasar = () => {
      if (girando) return;
      girando = true;
      const arriba = orden[0];
      arriba.classList.add(quieto ? 'se-desvanece' : 'se-da-vuelta');
      setTimeout(() => {
        arriba.classList.remove('se-da-vuelta', 'se-desvanece');
        orden = orden.slice(1).concat(arriba); // la que se dio vuelta queda al fondo
        apilar();
        girando = false;
      }, GIRO);
    };

    let reloj = setInterval(pasar, ESPERA + GIRO);
    libro.addEventListener('click', () => {
      clearInterval(reloj);
      pasar();
      reloj = setInterval(pasar, ESPERA + GIRO);
    });
  });
})();
