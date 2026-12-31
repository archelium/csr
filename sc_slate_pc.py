"""Kestrel in a window on a PC. The tablet layout was drawn smaller as a whole when the window was smaller than a tablet, down to 7 px.

Now a window with a mouse shrinks to 86 % at most and scrolls below that. Every font has a lower limit there, 12 px at full size and more
the smaller the page is drawn, on screen it is never under 11. A window under 1015 px gets the upright layout. A tablet, a phone and a bar like the Xeneon Edge are as before: --tf is 0 for them.

readable() rewrites the sizes in the CSS, font-size:9px becomes font-size:max(9px,var(--tf,0px))."""
import re

FLOOR = 12
LIFT = 14                   # sizes under this get the limit: at 86 % it is 13.1 px

PC_CSS = r"""
#app.win{--tf:%dpx}html.pcw{overflow-y:auto;overflow-x:hidden;scrollbar-width:thin;scrollbar-color:#39424b #0b0d10}html.pcw body{position:static;overflow:visible;height:auto}#app.win:not(.phone){position:absolute}#app.win:not(.phone) .osb{letter-spacing:0!important}
""" % FLOOR

PC_MODEL_JS = r"""
/* a window with a mouse, w x h: upright or not, the page's size, how large it is drawn, and the lower limit of its fonts. Down to PC_LOW it
   in width and PC_FLAT in height (a browser on 1366 x 768 leaves 620) it may shrink to fit, its fonts grow by as much. Below that it stays as it is and the window scrolls */
const PC_LOW = .86, PC_FLAT = .83, PC_READ = 11.2;
function pcWindow(w, h, land, tall) {
  const port = w < land[0] * PC_LOW, min = port ? tall : land, wide = Math.min(1, w / min[0]), ds = Math.min(wide, Math.max(PC_FLAT, Math.min(1, h / min[1])));
  return {port, w: Math.round(w / ds), h: Math.max(Math.round(h / ds), min[1]), ds, tf: Math.max(__FLOOR__, Math.ceil(PC_READ / ds * 10) / 10)};
}
if (typeof module !== 'undefined') Object.assign(module.exports, {pcWindow});
""".replace("__FLOOR__", str(FLOOR))


def readable(css):
    """Every font size under LIFT gets the lower limit --tf."""
    lift = lambda m: m[0] if float(m[2]) >= LIFT else f"{m[1]}max({m[2]}px,var(--tf,0px))"
    css = re.sub(r"(font-size:\s*)(\d*\.?\d+)px", lift, css)
    return re.sub(r"(font:(?:[\w.]+\s+)*?)(\d*\.?\d+)px(?=[/\s])", lift, css)
