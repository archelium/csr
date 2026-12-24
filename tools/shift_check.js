/* Finds anything that jumps on the Kestrel page. Paste into the browser console of /live while a recording plays:
     await shiftCheck(20000)
   Lists every text, card and key that moved or changed height, how often and by how many px. Empty list: steady.
   Rebuilt elements are compared by their place in the tree. Uses a font with uneven digits, like the iPad's. Map, tapes and canvases are left out, they are meant to move. */
window.shiftCheck = (ms, font = 'Candara,Corbel') => new Promise(async done => {
  if (font) { const st = document.createElement('style'); st.textContent = `*{font-family:${font},sans-serif!important}`; document.head.appendChild(st); }
  await new Promise(r => setTimeout(r, 2500));
  const name = e => { const p = []; for (let x = e; x && x !== document.body && p.length < 3; x = x.parentElement) p.unshift((x.id ? '#' + x.id : x.tagName.toLowerCase()) + (typeof x.className === 'string' && x.className ? '.' + x.className.trim().split(/\s+/).slice(0, 2).join('.') : '')); return p.join('>'); };
  const watched = e => !e.closest('svg,canvas,.tk,.k2tape,.tape,#map,.mapsvg,#toasts') && (e.matches('.panel,.k2t,.k2s,.k2row,button,.lb,.u,.unit,.r,.ph') || [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()));
  /* elements thrown away and rebuilt (the phone page) are matched by their place in the tree */
  const path = e => { const p = []; for (let x = e; x && x.id !== 'app'; x = x.parentElement) { const i = x.parentElement ? [...x.parentElement.children].indexOf(x) : 0; p.unshift(x.tagName + (x.id ? '#' + x.id : '') + ':' + i); } return p.join('/'); }, byPath = new Map();
  const out = {}, last = new Map(), t0 = performance.now(), app = document.getElementById('app');
  const iv = setInterval(() => {
    const k = app.getBoundingClientRect().width / app.offsetWidth || 1;
    for (const e of document.querySelectorAll('#app *')) {
      if (!watched(e)) continue; const b = e.getBoundingClientRect(); if (!b.width) continue;
      const n = [b.left / k, b.top / k, b.right / k, b.bottom / k], pk = path(e), o = last.get(e) || (e.id ? last.get('#' + e.id) : null) || byPath.get(pk);
      if (o) { const d = n.map((v, i) => Math.abs(v - o[i]));
        if (d[0] > .4 && d[2] > .4 || d[1] > .4 || d[3] > .4) { const q = name(e), z = out[q] = out[q] || {n: 0, dx: 0, dy: 0, text: ''}; z.n++; z.dx = Math.max(z.dx, d[2]); z.dy = Math.max(z.dy, d[1], d[3]); z.text = e.textContent.trim().slice(0, 24); } }
      last.set(e, n); byPath.set(pk, n);
    }
    if (performance.now() - t0 > ms) { clearInterval(iv); done(Object.entries(out).sort((a, b) => b[1].n - a[1].n).map(([q, z]) => `${z.n}x dx ${z.dx.toFixed(1)} dy ${z.dy.toFixed(1)} ${q} "${z.text}"`)); }
  }, 60);
});
