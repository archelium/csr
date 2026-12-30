"""The mark of a test copy: started with --allow-second or with CSR_TEST=1. The installed CSR has neither.
Pages are marked when they are sent, a CSR.html on the disk never is."""
import os
import sys

COLOR = "#d4009a"       # nothing in CSR or Kestrel has it

HEAD = ("<script>window.CSR_TEST=1</script><style>#verLine::after{content:'TEST';flex:none;padding:0 .4rem;border-radius:2px;background:"
        + COLOR + ";color:#fff;font-size:.7rem;font-weight:700;line-height:1.15rem}"
        "@media(max-width:900px){#verLine#verLine{height:2.7rem;flex-direction:column;gap:.1rem}#verLine::after{padding:0 .25rem}}</style>")

# Kestrel's name plate: TEST in the place of K-7. Where the plate has no room for it, the T on the logo's corner.
PLATE = ("<style>#app .brand i.tst{width:max-content;padding:0 .4em 0 .5em;border-radius:2px;background:" + COLOR + ";color:#fff;font-weight:700}"
         "#app:is(.phone,.tall) .brand::after{content:'T';position:absolute;left:23px;bottom:3px;width:13px;height:13px;background:" + COLOR
         + ";color:#fff;font:700 11px/13px sans-serif;text-align:center}</style>")


def on():
    return os.environ.get("CSR_TEST") == "1"


def start():
    """This copy is a test copy, and so is one it starts."""
    os.environ["CSR_TEST"] = "1"


def folder():
    return os.path.basename(os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__)))


def label(port):
    return "CSR TEST, port %s, %s" % (port, folder())


def page(html):
    """The page with TEST in its title, its icon and its menu. Untouched in a normal CSR."""
    if not on():
        return html
    html = html.replace("<title>", "<title>TEST \u00b7 ", 1).replace("</title>", "</title>" + HEAD, 1)
    if "<i>K-7</i>" in html:
        html = html.replace("<i>K-7</i>", '<i class="tst">TEST</i>', 1).replace("</head>", PLATE + "</head>", 1)
    a = html.find('<link rel="icon"')
    b = html.find("</svg>", a)
    if a < 0 or b < 0:
        return html
    return html[:b] + "<rect x='40' y='36' width='48' height='48' fill='%s'/><path d='M48 44h32v9H69v25H59V53H48z' fill='white'/>" % (
        COLOR.replace("#", "%23")) + html[b:]
