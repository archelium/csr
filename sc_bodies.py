"""The surface pictures of planets and moons on the globes of CSR and Kestrel.

The pictures come through the store of sc_assets.py: body-1024 and, where the game has that much detail, body-4096. Made by
tools/build_planet_maps.py: equirectangular, longitude 0 at the left edge, east to the right, north up. In our coordinates
(sc_poi_data.py) that is the x axis at the left edge, y a quarter to the right of it, z up.

BODY_JS is the part both pages share: where a direction is in the picture, which size to use, loading, letting go. A body
without a picture, or one that can't be loaded now, is null: the page draws its plain globe."""
import sc_assets

SIZES = (1024, 4096)


def sizes(body, store=None):
    """The sizes a body has, small first. Empty: the page doesn't ask for any."""
    s = store or sc_assets.store()
    return [n for n in SIZES if s and s.find(f"body-{n}", body) is not None]


BODY_JS = r"""
/* ---- surface pictures ---- */
/* a direction in the body's own frame -> where it is in the picture, 0..1 from the left and from the top */
const bodyUV = u => { const r = Math.hypot(u[0], u[1], u[2]) || 1, a = Math.atan2(u[1], u[0]) / (2 * Math.PI);
  return [a - Math.floor(a), .5 - Math.asin(Math.max(-1, Math.min(1, u[2] / r))) / Math.PI]; };
/* the size for a globe of px pixels radius. The large one once you are closer than the small one can show, until you are clearly out again */
const bodySize = (have, px, now) => have.includes(4096) && px > (now === 4096 ? 700 : 900) ? 4096 : have.includes(1024) ? 1024 : 0;
/* the same in a shader. The step from the right edge to the left one is no detail: without that a line would run down the back */
const BODY_GLSL = `
vec3 bodyAt(sampler2D t,vec3 p){vec2 q=vec2(atan(p.y,p.x)/6.2831853,.5-asin(clamp(p.z,-1.,1.))/3.1415927),a=dFdx(q),b=dFdy(q);a.x-=floor(a.x+.5);b.x-=floor(b.x+.5);return textureGrad(t,q,a,b).rgb;}
/* calmer than the picture: less color, and snow well below the white of the marks */
vec3 bodyCalm(vec3 c){float l=dot(c,vec3(.3,.59,.11));c=pow(mix(vec3(l),c,.72),vec3(.88));return c/(1.+.4*l);}`;
/* src(name, size): the address. wake(): something arrived, draw again */
class BodyPics {
  constructor(gl, src, wake) { this.gl = gl; this.src = src; this.wake = wake; this.m = new Map(); this.t = 0; }
  /* the best picture that is here, or null. Asks for what is missing, the large one never before the small one */
  get(name, have, px) {
    if (!name || !have || !have.length) return null;
    const cur = this.m.get(name + 4096), big = cur && cur.tex, n = bodySize(have, px, big ? 4096 : 0);
    if (big && n === 4096) { cur.at = performance.now(); return cur; }
    const s = this.ask(name, have[0]); if (n === 4096 && s.tex) this.ask(name, 4096);
    return s.tex ? s : big ? cur : null;
  }
  ask(name, size) {
    const k = name + size, now = performance.now(); let e = this.m.get(k);
    if (!e || e.no && now - e.no > 60000) { e = {tex: null, size, no: 0}; this.m.set(k, e); this.load(name, size, e); }
    e.at = now; if (!this.t) this.t = setInterval(() => this.tidy(), 5000);
    return e;
  }
  async load(name, size, e) {
    try {
      const r = await fetch(this.src(name, size), {credentials: 'same-origin'}); if (!r.ok) throw 0;
      const im = await createImageBitmap(await r.blob(), {premultiplyAlpha: 'none', colorSpaceConversion: 'none'});
      if (e.off) { im.close(); return; }
      const gl = this.gl, x = gl.getExtension('EXT_texture_filter_anisotropic'), t = gl.createTexture(), w = im.width, h = im.height, step = 256;
      const on = f => { const was = gl.getParameter(gl.TEXTURE_BINDING_2D); gl.bindTexture(gl.TEXTURE_2D, t); f(); gl.bindTexture(gl.TEXTURE_2D, was); };
      on(() => gl.texStorage2D(gl.TEXTURE_2D, Math.floor(Math.log2(Math.max(w, h))) + 1, gl.RGBA8, w, h));
      /* a strip at a time, the large one would hold up a tablet's picture */
      for (let y = 0; y < h; y += step) {
        const s = h > 512 ? await createImageBitmap(im, 0, y, w, Math.min(step, h - y)) : im;
        if (e.off) { gl.deleteTexture(t); im.close(); return; }
        on(() => gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, y, gl.RGBA, gl.UNSIGNED_BYTE, s)); if (s === im) break;
        s.close(); await new Promise(f => setTimeout(f, 16));
      }
      on(() => { gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      if (x) gl.texParameterf(gl.TEXTURE_2D, x.TEXTURE_MAX_ANISOTROPY_EXT, 4); });
      im.close(); e.tex = t; this.wake();
    } catch (_) { e.no = performance.now(); }
  }
  /* not drawn for 20 seconds, the large one for two: gone. Coming back takes it from the browser's own copy. still(e): it is
     on a picture that stands still, set by the page */
  tidy() {
    const now = performance.now();
    for (const [k, e] of this.m) if ((e.tex || !e.no) && now - e.at > (e.size > 1024 ? 2000 : 20000) && !(this.still && this.still(e))) this.drop(k, e);
    if (![...this.m.values()].some(e => !e.no)) { clearInterval(this.t); this.t = 0; }
  }
  drop(k, e) { e.off = true; if (e.tex) this.gl.deleteTexture(e.tex); this.m.delete(k); }
  end() { clearInterval(this.t); this.t = 0; for (const [k, e] of [...this.m]) this.drop(k, e); }
}
"""
