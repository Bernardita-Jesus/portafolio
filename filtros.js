// Filtros del inicio: muestran solo las tarjetas de la categoría elegida (cada tarjeta lista las suyas en
// data-categorias). La categoría queda en la dirección (#ceramica, #sonido…) para poder compartirla o volver a ella.
(function () {
  const botones = [...document.querySelectorAll('.filtro')];
  const tarjetas = [...document.querySelectorAll('.proyecto-card')];
  if (!botones.length) return;
  function filtrar(categoria) {
    if (!botones.some((b) => b.dataset.categoria === categoria)) categoria = 'todos';
    botones.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.categoria === categoria)));
    tarjetas.forEach((t) => {
      const suyas = (t.dataset.categorias || '').split(/\s+/);
      t.hidden = categoria !== 'todos' && !suyas.includes(categoria);
    });
  }
  botones.forEach((b) => b.addEventListener('click', () => {
    const categoria = b.dataset.categoria;
    history.replaceState(null, '', categoria === 'todos' ? location.pathname : '#' + categoria);
    filtrar(categoria);
  }));
  filtrar(location.hash.slice(1) || 'todos');
})();
