(() => {
  const root = document.getElementById('hf-fight-atlas');
  if (!root) return;
  const svgNS = 'http://www.w3.org/2000/svg';
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
  const strokes = root.querySelector('.atlas-fx');
  const shapes = new Map(Array.from(root.querySelectorAll('.atlas-hit'), link => [link.dataset.pick, link]));
  const panels = root.querySelectorAll('[data-panel]');
  const picker = root.querySelector('.atlas-mobile-picker select');
  let active;
  function svg(tag, attrs) {
    const element = document.createElementNS(svgNS, tag);
    for (const [key, value] of Object.entries(attrs)) element.setAttribute(key, String(value));
    return element;
  }
  function animate(node, settings) {
    if (!reduced.matches && window.anime?.animate) window.anime.animate(node, settings);
  }
  function label({code, x, y}, dark) {
    const text = svg('text', {x, y, class:'atlas-label-text', 'text-anchor':'middle', 'dominant-baseline':'central',
      fill: dark ? '#132d46' : '#fff9ea', 'font-family':'Courier New,monospace', 'font-weight':700, 'font-size':17});
    text.textContent = code.toUpperCase();
    return text;
  }
  function highlight(state, motion) {
    for (const node of strokes.querySelectorAll('*')) window.anime?.utils?.remove(node);
    strokes.replaceChildren();
    const lifted = svg('g', {transform:'translate(0 -4)'});
    lifted.append(svg('path', {d:state.d, class:'atlas-hover-face'}));
    lifted.append(svg('path', {d:state.d, fill:'url(#hf-atlas-dots)'}));
    lifted.append(label(state, true));
    strokes.append(lifted);
    if (!motion || reduced.matches || !window.anime) return;
    animate(lifted, {translateY:[1,-4], duration:310, ease:'outBack(1.4)'});
    const ring = svg('circle',{cx:state.x, cy:state.y-4, r:12, fill:'none', stroke:'#fff7d8', 'stroke-width':3});
    ring.style.transformOrigin = state.x + 'px ' + (state.y - 4) + 'px';
    strokes.append(ring);
    animate(ring, {scale:[.7,2.7], opacity:[.95,0], duration:460, ease:'outCubic',
      onComplete:() => ring.remove()});
    for (const angle of [-145,-112,-54,-20,50,135]) {
      const rad = angle * Math.PI / 180;
      const dx = Math.cos(rad), dy = Math.sin(rad);
      const start = 18, end = 24;
      const ray = svg('line', {x1:state.x+dx*start, y1:state.y-4+dy*start,
        x2:state.x+dx*end, y2:state.y-4+dy*end, stroke:'#ffd66a', 'stroke-width':2.4, 'stroke-linecap':'round'});
      strokes.append(ray);
      animate(ray,{translateX:[0,dx*16],translateY:[0,dy*16],opacity:[1,0],duration:370,ease:'outQuad',
        onComplete:() => ray.remove()});
    }
  }

  function selectState(code, motion = true) {
    if (active === code) return;
    active = code;
    picker.value = code;
    const link = shapes.get(code);
    for (const panel of panels) panel.inert = panel.dataset.panel !== code;
    const d = document.getElementById('shape-' + code).getAttribute('d');
    highlight({code, d, x: Number(link.dataset.x), y: Number(link.dataset.y)}, motion);
  }

  picker.parentElement.hidden = false;
  picker.addEventListener('change', () => selectState(picker.value));
  for (const link of root.querySelectorAll('[data-pick]')) {
    link.addEventListener('pointerenter', event => {
      if (event.pointerType !== 'touch') selectState(link.dataset.pick);
    });
    link.addEventListener('focus', () => selectState(link.dataset.pick));
  }
  selectState(root.querySelector('[data-panel]:not([inert])').dataset.panel, false);
})();
