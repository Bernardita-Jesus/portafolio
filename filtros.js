// Filtros del inicio: muestran solo las tarjetas de la categoría elegida (cada tarjeta lista las suyas en
// data-categorias). La categoría queda en la dirección (#ceramica, #sonido…) para poder compartirla o volver a ella.
// Dentro de una categoría las tarjetas van por fecha, de la más nueva a la más antigua (el año del final de su
// etiqueta; las del mismo año quedan en el orden del inicio). En «Todos» vuelve el orden del inicio.
(function () {
  const botones = [...document.querySelectorAll('.filtro')];
  const tarjetas = [...document.querySelectorAll('.proyecto-card')];
  if (!botones.length) return;
  const anio = (t) => Number(((t.querySelector('.tag') || {}).textContent || '').match(/(\d{4})\s*$/)?.[1] || 0);
  // posición de cada tarjeta ordenada por año (sort es estable: a igual año, el orden del inicio)
  const porFecha = tarjetas.map((t, i) => ({ t, i, a: anio(t) })).sort((x, y) => y.a - x.a);
  function filtrar(categoria) {
    if (!botones.some((b) => b.dataset.categoria === categoria)) categoria = 'todos';
    botones.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.categoria === categoria)));
    tarjetas.forEach((t) => {
      const suyas = (t.dataset.categorias || '').split(/\s+/);
      t.hidden = categoria !== 'todos' && !suyas.includes(categoria);
    });
    porFecha.forEach(({ t }, k) => { t.style.order = categoria === 'todos' ? '' : k; });
  }
  botones.forEach((b) => b.addEventListener('click', () => {
    const categoria = b.dataset.categoria;
    history.replaceState(null, '', categoria === 'todos' ? location.pathname : '#' + categoria);
    filtrar(categoria);
  }));
  filtrar(location.hash.slice(1) || 'todos');
})();
