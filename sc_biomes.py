"""The biome of every place, made by tools/build_biomes.py from the game's planet files.

NAMES: a letter each. AT: {body: (check, letters)}, one letter per row of sc_poi_data.PLACES[body]: "." unknown,
a capital when another biome is close."""
import zlib

NAMES = {"a": "Acidic", "b": "City", "c": "Crystal Field", "d": "Desert", "e": "Dry Grassland", "f": "Forest", "g": "Grassland", "h": "Ice", "i": "Mining Area", "j": "Mossland", "k": "Rocky Desert", "l": "Salt Flat", "m": "Savannah", "n": "Scrapyard", "o": "Snow", "p": "Snowy Forest", "q": "Tar Field", "r": "Tropical Forest", "s": "Tundra", "t": "Volcanic"}
AT = {
    "microTech": (4103837821,
        "p.fpgpgpGGspsOSSstpsspSTpfpfsopPtpTgpPpsOOOptppPPpppppsSofttttttttTttsSGTOpppssggSGssOpOOppSOgfSsgFg"
        "sgfpt"),
    "Euterpe": (2653957566,
        "o..ooO...o.ooo............o.Ooo.oooO.oo.Ooo............"),
    "Calliope": (3783050258,
        "hooho...hH.oh.h...ho.h.........h.....h.o..................."),
    "Clio": (1252968011,
        ".....O..o.o.............o...o.............."),
    "ArcCorp": (2890087467,
        "bbbbbb.b............."),
    "Wala": (2749452826,
        "CsttTTttstTtTctTtSSttSCtsSctDSCSDtdTTSttstttttttttttTTtSStCstttsSCCCCsTDStTTTtTtSSCSCCsCTtTsT......."
        "....."),
    "Lyria": (693976436,
        "HHH....o..OhH.h.HHh.o.........H.hh.hoo.H.HoH.o...h.....ho.h............"),
    "Daymar": (1464589620,
        "dld.ddd.ddddddddlddddddLddddddldddddddddddddddldddddddddDDLddLdddddlddddddddddddddddddddddddddddddLd"
        "ddLddldlddddddddddddd..............."),
    "Yela": (3679102186,
        "................h....h.hh.........h.hH.h...h...h...h."),
    "Hurston": (2183810159,
        ".ddmmdamidMammDadamndaDNaDddAdanMmmmmmMMmaaaaaaaaaaaaadddDddaadmdmadddaaadaaaaaaaadDddddDMDmamaaamdm"
        "MmdmdmDdDmDDdmadamMmmaammdMaDmmMmmMmmmmmmmamaaaaaaMmaaaaadAddiidddddadaAAaaiNNanmMmiDnnaimddDadAiiAd"
        "dnnDdiindnddDaadD"),
    "Arial": (1340949379,
        "aaaaaaaaaaaaa.aaaaaaaaaaaaaaaaaaaaaaaaaaa.aaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.aaaaaaaaaaa..............."),
    "Vatra": (275673360,
        "dddddddDdddddddddDdddD"),
    "Vuur": (2247608580,
        "AATttTkAAKkkAAtkAtkAttAkKTTAAAAt"),
    "Fairo": (3311463848,
        "ddddTddDdddddTddd"),
    "Fuego": (4089399448,
        "DaDAAdaaDaaDaaDD"),
    "Adir": (2695377564,
        "TdddddddTDddDDDDdddddddddddddddD"),
    "Ignis": (3543496918,
        "DkkDDkKKDdDDDDDkKKkkDDKkdKkdDDdKDDK"),
    "Pyro IV": (2472782969,
        "kkkgGkkgGgqdKqkKdGkGGgggKkDtgKQKtkGKtGgQKddDdkGGGGdDKgK"),
    "Terminus": (3072296327,
        ".ddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd"),
    "Pyro I": (3779516258,
        "tkkTkktkktKdkkkkkkkKKKTKdkkDDdkKkddkdddtKDKTtKDttKtkKkktTkkTTkkkkdDD"),
    "Monox": (3513418816,
        "iAEiMEeMeeEEIiiiiEeMAEMEeEAaeeEAEAEAAAaAEAeeeeeeeeeeeeEAEeMEEiiiiiiiiiiiaaEAEEEAAAaAAAAeeeeeeeeiiiii"
        "AEEEEAAAAAAeeee"),
    "Bloom": (2230126513,
        ".DJDodD.dgjDdgddddddddddddDdddDKgDKDKdDDjddd.dDD..DdDddDDDdjJJggDdgDdDjgjJJJJJDDDd..dd...jJJJDD.d.."),
    "Nyx I": (177042710,
        "smddmfffmmrsmfgGffrgffrrdfmffFdfrrfrfrrmdsMsFdmdmrGfrrmddfGmdffffffffffffFfsfffffffsmmmrfgfmMgddmrmM"
        "fgfrrmGfmmgmrdmmmdfdrfmmfmMFmfrffrMffrmfGmMmddmdmMfmrmdgdmmfFrFMgMddrfmmmfdrdmMmfrrmMddfmrmmMMmdfdmd"
        "MrddrfmrfdddmfMfrmMmddmMGmrrddfffrffmffmmfrffrffmmffrffdmmdfmmfrffdffmrmddMrrmdfmfdfMddmrdgfmmGrddmr"
        "dddmrdfdrfmmgmddmggmfrffdMdfdMmmrmdfMmfmgfrmffFSfmddfrmfmddffmmMddrrMFdmdGmfdfFmfmfffmfmffdmfmfffmmm"
        "GffdmfdfdfmdMmddmdrfrmrmMFmmmmmmmmmmFmmfmmmmMfMMmMmfmfmmmffmMmmmMMmmmmmmmmfmmmmmMgdmfgMfdmmmmfmdrMdF"
        "drGmddrFFmmdfffdrmdrdmdmdrrrrdffFffGfmfffffffffmmMdmdmrmmmdfrFfmfdMmmffrrmfrgdgmmrrfmdffmmgmFrdmrmmm"
        "mrmmmmmmmrmmmddmrmmggmmggfggMgmGmmmmmmmmmddddgMMrmmgmmGFFmmmr......................................."
        ".......................fmmmmmmmmfffmmmmmmmmmggggmmGmmdMDfffddddffffGddmfdddmddffffddfffddffGffgfMMmM"
        "mrrfrrmmGgmmMrmrrrrfmgMmmmmmmMMMMggggmgGgmmgfMfffmmmmmmmmmrrrmmmmmmmmmmmmmmmGFmffGfffffffmmmmmmmmmmm"
        "mmmmggggggggggggffffffdfdffdfddddddfdffdfffffffdddddddddddddddffffffffddddddddddddddffffffffffffffff"
        "fffffffffffffffffffFMmmfffrmrrmmrmrrrmmmmmrmrmrrrmmmmmmmmmmFmFmssssFsmsssssssssmmGgggmmmmmmmmmmmmmmm"
        "mmmmmmmmmGfmmgfddfdfdfffffrmmmmmssGmmm.................."),
}


def check(rows):
    """Changes with every place added, moved or renamed."""
    return zlib.crc32("|".join(f"{r[0]},{r[3]},{r[4]},{r[5]}" for r in rows).encode("utf-8"))


def biomes(body, rows):
    """[(name, another one close by) or None] for the rows of a body. All None when the list is for other rows."""
    crc, letters = AT.get(body, (0, ""))
    if len(letters) != len(rows) or crc != check(rows):
        return [None] * len(rows)
    return [None if c == "." else (NAMES[c.lower()], c.isupper()) for c in letters]
