"""Vidéo OpenFirm Monde v2 (20.12.2026) : scènes. Temps vidéo = temps de la voix + DECAL.
Un fichier encodé par scène (scenes/<nom>.mp4), assemblage par concat sans réencodage."""
import json, math, os, subprocess, sys
import numpy as np, cv2
import cairocffi as cairo
import globe2 as G
from globe2 import Camera, rendre, W, H

FPS = 30
DECAL = 0.8
ICI = os.path.dirname(os.path.abspath(__file__))
V = H > W
OUT = os.path.join(ICI, "scenes_v" if V else "scenes"); os.makedirs(OUT, exist_ok=True)
NUIT = (0x03, 0x13, 0x1C); MARINE = (0x08, 0x2E, 0x43); ACIER = (0x5F, 0x7E, 0x91)
GLACE = (0xC9, 0xDF, 0xEA); BLANC = (0xF3, 0xF7, 0xFA); VERMILLON = (0xFF, 0x4F, 0x31)
FIN = "AlbertOF300"; MOY = "AlbertOF500"; GRAS = "AlbertOF700"; MONO = "FragmentOF"
rng = np.random.default_rng(5)


def rgb(c, a=1.0):
    return (c[0] / 255, c[1] / 255, c[2] / 255, a)


def lisse(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)


def sortie(t):
    t = max(0.0, min(1.0, t)); return 1 - (1 - t) ** 3


def entre(a, b, u):
    return a + (b - a) * u


class Encodeur:
    def __init__(self, nom):
        self.tmp = os.path.join(OUT, nom + ".part.mp4"); self.fin = os.path.join(OUT, nom + ".mp4")
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS),
                                   "-i", "-", "-c:v", "libx264", "-crf", "17", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                                   "-movflags", "+faststart", self.tmp], stdin=subprocess.PIPE)
        self.n = 0

    def ecrire(self, bgra):
        bgra = post(bgra, self.n)
        self.p.stdin.write(np.ascontiguousarray(bgra).tobytes()); self.n += 1

    def _ancien(self, bgra):
        if MODE.get("rouge"):
            bgra = bgra.copy(); bgra[..., :3] = _grad(bgra[..., :3])
        t = self.n / FPS
        g = MODE.get("glitch", [])
        if any(0 <= t - tg < 0.12 for tg in g) or (MODE.get("rouge") and self.n < 3):
            bgra = glitcher(bgra)
        self.p.stdin.write(np.ascontiguousarray(bgra).tobytes()); self.n += 1

    def fermer(self):
        self.p.stdin.close()
        if self.p.wait() != 0:
            raise RuntimeError("ffmpeg")
        os.replace(self.tmp, self.fin)


MODE = {}
# étalonnage « mal » : noirs profonds, tons moyens vermillon, hautes lumières blanches
LUT_ROUGE = np.zeros((256, 1, 3), np.uint8)
for i in range(256):
    v = i / 255.0
    l = (0.299 * 1 + 0) * v
    for k in range(3):
        pass
def _lut():
    L = np.zeros((256, 1, 3), np.uint8)
    noir = np.array([6, 4, 10.0]); verm = np.array([0x31, 0x4F, 0xFF]) * 1.0; blanc = np.array([0xF0, 0xF4, 0xFF]) * 1.0
    for i in range(256):
        v = i / 255.0
        if v < 0.55:
            u = (v / 0.55) ** 1.4; c = noir + (verm * 0.85 - noir) * u
        else:
            u = (v - 0.55) / 0.45; c = verm * 0.85 + (blanc - verm * 0.85) * u
        L[i, 0] = np.clip(c, 0, 255)
    return L
_L = _lut()
def _grad(bgr):
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    return cv2.LUT(cv2.merge([g, g, g]), _L)
LUT_ROUGE = None


def glitcher(bgra):
    out = bgra.copy()
    dx = int(rng.integers(8, 28))
    out[..., 2] = np.roll(bgra[..., 2], dx, axis=1); out[..., 0] = np.roll(bgra[..., 0], -dx, axis=1)
    for _ in range(int(rng.integers(3, 7))):
        y0 = int(rng.integers(0, H - 60)); h = int(rng.integers(8, 60)); sh = int(rng.integers(-90, 90))
        out[y0:y0 + h] = np.roll(out[y0:y0 + h], sh, axis=1)
    return out


def post(bgra, n):
    if MODE.get("rouge"):
        bgra = bgra.copy(); bgra[..., :3] = _grad(bgra[..., :3])
    t = n / FPS
    if any(0 <= t - tg < 0.12 for tg in MODE.get("glitch", [])):
        bgra = glitcher(bgra)
    return bgra


def toile(img_bgr):
    bgra = np.ascontiguousarray(cv2.cvtColor(img_bgr, cv2.COLOR_BGR2BGRA))
    s = cairo.ImageSurface.create_for_data(memoryview(bgra.reshape(-1)), cairo.FORMAT_ARGB32, W, H)
    return bgra, s, cairo.Context(s)


def texte(c, txt, x, y, taille, police=FIN, couleur=BLANC, alpha=1.0, centre=False, droite=False):
    if alpha <= 0.002:
        return 0
    c.select_font_face(police); c.set_font_size(taille)
    adv = c.text_extents(txt)[4]
    if centre: x -= adv / 2
    if droite: x -= adv
    c.set_source_rgba(*rgb(couleur, alpha)); c.move_to(x, y); c.show_text(txt)
    return adv


def largeur(c, txt, taille, police=FIN):
    c.select_font_face(police); c.set_font_size(taille); return c.text_extents(txt)[4]


def phrase(c, t, txt, t0, t1, x=None, y=None, taille=None, police=FIN, couleur=BLANC, fin=None):
    if x is None: x = 70 if V else 120
    if y is None: y = H - 260 if V else H - 150
    if taille is None: taille = 80 if V else 84
    if V:
        maxw = W - 2 * min(x, 70); mots = txt.split(" "); lignes = [[]]
        for m in mots:
            if lignes[-1] and largeur(c, " ".join(lignes[-1] + [m]), taille, police) > maxw:
                lignes.append([])
            lignes[-1].append(m)
        if len(lignes) > 1:
            n = len(mots); i0 = 0
            for k, l in enumerate(lignes):
                yk = y - (len(lignes) - 1 - k) * taille * 1.12
                a0 = t0 + (t1 - t0) * i0 / n; a1 = t0 + (t1 - t0) * (i0 + len(l)) / n
                _phrase1(c, t, " ".join(l), a0, a1, min(x, 70), yk, taille, police, couleur, fin)
                i0 += len(l)
            return
    _phrase1(c, t, txt, t0, t1, x, y, taille, police, couleur, fin)


def _phrase1(c, t, txt, t0, t1, x, y, taille, police, couleur, fin):
    """Phrase dite par la voix : les mots montent un à un entre t0 et t1, puis la phrase s'efface à « fin »."""
    mots = txt.split(" "); n = len(mots)
    fin = fin if fin is not None else 1e9
    sortie_a = 1 - lisse((t - fin) / 0.35)
    xx = x
    for i, m in enumerate(mots):
        ti = t0 + (t1 - t0) * i / max(1, n)
        a = lisse((t - ti) / 0.28) * sortie_a
        dy = (1 - sortie((t - ti) / 0.45)) * 22
        texte(c, m, xx, y + dy, taille, police, couleur, a)
        xx += largeur(c, m + " ", taille, police)


def coins(c, a=0.6, m=56, l=46):
    c.set_source_rgba(*rgb(GLACE, a)); c.set_line_width(2)
    for (x, y, sx, sy) in ((m, m, 1, 1), (W - m, m, -1, 1), (m, H - m, 1, -1), (W - m, H - m, -1, -1)):
        c.move_to(x, y + sy * l); c.line_to(x, y); c.line_to(x + sx * l, y); c.stroke()


def hud_globe(c, t, cam, titre="OPENFIRM  //  WORLD", a=1.0):
    coins(c, 0.55 * a)
    texte(c, titre, 86, 104, 22, MONO, GLACE, 0.75 * a)
    texte(c, f"LON {cam.lon:+07.2f}   LAT {cam.lat:+06.2f}   ALT {(cam.dist - 1) * 6371:,.0f} KM".replace(",", " "), W - 86, 104, 20, MONO, GLACE, 0.6 * a, droite=True)


def voile_bas(c, a=0.75):
    g = cairo.LinearGradient(0, H * 0.6, 0, H)
    g.add_color_stop_rgba(0, *rgb(NUIT, 0)); g.add_color_stop_rgba(1, *rgb(NUIT, a))
    c.set_source(g); c.rectangle(0, 0, W, H); c.fill()


def flash(c, t, d=0.12, a=0.45):
    if t < d:
        c.set_source_rgba(*rgb(GLACE, a * (1 - t / d))); c.paint()


def noir(c, t, d, entree=0.0, sortie_=0.0):
    a = 0.0
    if entree and t < entree: a = 1 - t / entree
    if sortie_ and t > d - sortie_: a = max(a, (t - (d - sortie_)) / sortie_)
    if a > 0:
        c.set_source_rgba(*rgb(NUIT, min(1, a))); c.paint()


# ---------- données pour les effets ----------
N = len(G.LUM)
PHASE = rng.random(N).astype(np.float32)
CH = G.xyz(np.array([8.23]), np.array([46.8]))[0]            # Suisse : point de départ du balayage
ANG_CH = np.degrees(np.arccos(np.clip(G.LUM @ CH, -1, 1))).astype(np.float32)
ECART = rng.standard_normal((N, 3)).astype(np.float32); ECART *= (0.25 + rng.random((N, 1)) * 0.9).astype(np.float32) / np.linalg.norm(ECART, axis=1, keepdims=True)
LIENS = json.load(open("/home/claude/openfirm-data/europe/video_liens.json"))
CORR = {(-77.95, 34.24): (-75.55, 39.74)}   # « Wilmington » relié à la Caroline du Nord au lieu du Delaware (siège juridique de nombreuses sociétés)
PAIRES = []
for lo1, la1, lo2, la2, n in LIENS["paires"]:
    a = CORR.get((lo1, la1), (lo1, la1)); b = CORR.get((lo2, la2), (lo2, la2))
    PAIRES.append((a, b, n))
VILLES = json.load(open(os.path.join(ICI, "points.json")))
GROSSES = sorted([v for v in VILLES if v[2] > 3000], key=lambda v: -v[2])


def proj1(cam, P):
    u, v, pc, vis = cam.proj(P[None])
    return float(u[0]), float(v[0]), float(pc[0]), bool(vis[0])


def dessine_arcs(c, cam, t, paires, debut=0.0, duree=3.0, rythme=0.0, alpha=1.0, n_max=260):
    """Arcs mère -> filiale : chaque paire pousse en 0,7 s, tête vermillon, puis reste en fin trait."""
    for k, (a, b, n) in enumerate(paires[:n_max]):
        t0 = debut + (k / n_max) * duree
        u = sortie((t - t0) / 0.7)
        if u <= 0:
            continue
        P, s = G.arc_points(a, b, 70, 0.16)
        uu, vv, pc, vis = cam.proj(P, rayon=np.linalg.norm(P, axis=1))
        m = int(70 * u)
        if m < 2:
            continue
        # caché derrière le globe : profondeur du point normalisé
        dirn = P / np.linalg.norm(P, axis=1, keepdims=True)
        cvec = cam.base()[0]
        cache = (dirn @ cvec) < (1.0 / cam.dist) - 0.06
        larg = 0.8 + 1.4 * min(1.0, math.log10(n + 1) / 2.5)
        c.set_line_width(larg)
        c.set_source_rgba(*rgb(GLACE, (0.22 + 0.25 * min(1, n / 60)) * alpha))
        on = False
        for i in range(m):
            if cache[i]:
                on = False; continue
            (c.line_to if on else c.move_to)(uu[i], vv[i]); on = True
        c.stroke()
        if u < 1 and not cache[m - 1]:
            c.set_source_rgba(*rgb(VERMILLON, alpha)); c.arc(uu[m - 1], vv[m - 1], 2.6 + larg, 0, 2 * math.pi); c.fill()
        elif rythme and not cache[int((t * rythme + k * 0.37) % 1 * 69)]:
            j = int((t * rythme + k * 0.37) % 1 * 69)
            c.set_source_rgba(*rgb(VERMILLON, 0.8 * alpha)); c.arc(uu[j], vv[j], 1.8, 0, 2 * math.pi); c.fill()


def image_globe(cam, **kw):
    return G.vers_uint8(rendre(cam, **kw))


# ---------- scènes globe ----------
def s_intro(nom, d, txt="Every company on Earth leaves a trace.", t0=0.8, t1=2.9):
    enc = Encodeur(nom)
    for i in range(int(d * FPS)):
        t = i / FPS; u = sortie(t / d)
        cam = Camera(entre(70, 22, u), entre(34, 30, u), entre(7.5, 3.25, u), oy=-50)
        prog = lisse((t - 0.35) / 2.4)
        ecl = np.clip((prog * 1.15 - PHASE) * 6, 0, 1)
        img = image_globe(cam, eclat=ecl, terre=lisse(t / 1.2), grat=0.35 * lisse(t / 1.2), atmos=lisse(t / 0.8))
        bgra, s, c = toile(img)
        voile_bas(c)
        hud_globe(c, t, cam, a=lisse((t - 0.4) / 0.6))
        phrase(c, t, txt, t0, t1)
        noir(c, t, d, entree=0.5)
        s.flush(); enc.ecrire(bgra)
    enc.fermer()


REGISTRES = [("GB", "Companies House", "5 580 181"), ("FR", "INSEE Sirene", "16 898 312"), ("BR", "Receita Federal", "27 608 124"),
             ("JP", "National Tax Agency", "5 064 777"), ("AU", "ABR", "8 977 180"), ("US", "State registries", "7 759 905"),
             ("MX", "INEGI DENUE", "6 148 247"), ("PE", "SUNAT", "13 510 869"), ("CZ", "RES", "2 962 608"), ("NO", "Brønnøysund", "1 171 725"),
             ("SE", "Bolagsverket", "1 146 795"), ("CO", "RUES", "3 955 707"), ("TW", "Tax registry", "1 717 222"), ("AR", "RNS", "3 094 406"),
             ("CA", "Corporations Canada", "698 058"), ("SG", "ACRA", "643 094"), ("IL", "Registrar", "399 931"), ("CH", "Zefix", "798 979"),
             ("FI", "PRH", "465 205"), ("EE", "RIK", "373 238"), ("IE", "CRO", "320 931"), ("SK", "RPO", "1 040 366"), ("EC", "SRI", "3 483 907"),
             ("CL", "Registro de Empresas", "1 682 849"), ("SI", "AJPES", "295 472"), ("LV", "UR", "222 714"), ("CY", "Registrar", "201 537"),
             ("MD", "ASP", "170 082"), ("PY", "DNIT", "907 679"), ("MT", "MBR", "52 510"), ("LEI", "GLEIF · 234 countries", "3 534 363")]


def s_terminal(nom, d, t_mot):
    """OpenFirm lit les registres : lignes réelles (registre, entrées), « Automatically. » en grand."""
    enc = Encodeur(nom)
    for i in range(int(d * FPS)):
        t = i / FPS
        img = np.zeros((H, W, 3), np.uint8); img[:] = NUIT[::-1]
        bgra, s, c = toile(img)
        n = int(t * 26) + 1
        y0 = 150 - max(0, n - 17) * 44
        for k in range(min(n, len(REGISTRES))):
            cc, reg, nb = REGISTRES[k]; y = y0 + k * 44
            if y < 120: continue
            x0 = 60 if V else 120
            texte(c, f"[{cc:>3}]", x0, y, 26, MONO, ACIER, 0.9)
            texte(c, reg, x0 + 120, y, 26, MONO, GLACE, 0.9)
            texte(c, nb, x0 + 780, y, 26, MONO, BLANC, 0.95, droite=True)
            texte(c, "OK" if k < n - 1 else "··", x0 + 840, y, 26, MONO, VERMILLON if k < n - 1 else GLACE, 1)
        # grand mot à droite
        a = lisse((t - t_mot) / 0.25)
        if V:
            texte(c, "Automatically.", W - 60, H - 330, 120, FIN, BLANC, a, droite=True)
            texte(c, "AUTOMATIC UPDATES  ·  NEW  ·  STRUCK OFF  ·  RENAMED", W - 60, H - 270, 18, MONO, GLACE, 0.8 * a, droite=True)
        else:
            texte(c, "Automatically.", W - 120, H / 2 + 40, 120, FIN, BLANC, a, droite=True)
            texte(c, "AUTOMATIC UPDATES  ·  NEW  ·  STRUCK OFF  ·  RENAMED", W - 120, H / 2 + 110, 22, MONO, GLACE, 0.8 * a, droite=True)
        coins(c, 0.5)
        flash(c, t)
        s.flush(); enc.ecrire(bgra)
    enc.fermer()


def compteur(c, t, x, y, valeur, t0, t1, suffixe, label, alpha=1.0, taille=150):
    u = sortie((t - t0) / (t1 - t0))
    v = int(valeur * u)
    txt = f"{v:,}".replace(",", " ") + (suffixe if u >= 1 else "")
    a = lisse((t - t0) / 0.2) * alpha
    texte(c, txt, x, y, taille, FIN, BLANC, a)
    texte(c, label, x + 6, y + 56, 30, MOY, GLACE, a * lisse((t - t0 - 0.2) / 0.3))


def s_monde(nom, d, t_234, t_100=0.05, label="companies"):
    """Balayage parti de Suisse qui allume le monde ; compteurs 100 000 000+ et 234."""
    enc = Encodeur(nom)
    for i in range(int(d * FPS)):
        t = i / FPS; u = lisse(t / d)
        cam = Camera(entre(8, -28, u), entre(46, 22, u), entre(1.75, 3.45, sortie(t / (d * 0.9))), ox=entre(0, 260, lisse((t - 0.3) / 1.8)))
        rayon = 185 * sortie((t + 0.1) / 3.6)
        front = np.exp(-((ANG_CH - rayon) / 4.0) ** 2)
        ecl = np.where(ANG_CH < rayon, 1.0, 0.12).astype(np.float32) + 2.2 * front.astype(np.float32)
        img = image_globe(cam, eclat=ecl)
        bgra, s, c = toile(img)
        # anneau du balayage, dessiné sur le globe
        cvec, e, nvec = cam.base()
        if rayon < 179:
            r = math.radians(rayon)
            ax = np.cross(CH, [0, 0, 1.0]); ax /= np.linalg.norm(ax); bx = np.cross(CH, ax)
            th = np.linspace(0, 2 * math.pi, 240)
            P = CH[None] * math.cos(r) + (np.cos(th)[:, None] * ax[None] + np.sin(th)[:, None] * bx[None]) * math.sin(r)
            uu, vv, pc, vis = cam.proj(P)
            c.set_source_rgba(*rgb(GLACE, 0.75 * (1 - lisse((rayon - 150) / 30)))); c.set_line_width(2)
            on = False
            for k in range(len(P)):
                if not vis[k]: on = False; continue
                (c.line_to if on else c.move_to)(uu[k], vv[k]); on = True
            c.stroke()
        hud_globe(c, t, cam)
        sortie1 = 1 - lisse((t - (t_234 - 0.35)) / 0.3)
        cx_, cy_, tz = (70, int(H * 0.74), 124) if V else (120, H / 2 + 20, 150)
        compteur(c, t, cx_, cy_, 100_000_000, t_100, t_100 + 1.6, "+", label, sortie1, taille=tz)
        compteur(c, t, cx_, cy_, 234, t_234, t_234 + 0.9, "", "countries and territories", taille=tz)
        texte(c, "33 NATIONAL REGISTRIES  +  GLEIF (234 COUNTRIES)", 86, H - 84, 22, MONO, GLACE, 0.75 * lisse((t_234 - 0.2 - 0) / 1) * lisse((t - t_234) / 0.4))
        flash(c, t)
        s.flush(); enc.ecrire(bgra)
    enc.fermer()


def evenements():
    eu = [v for v in GROSSES if -10 < v[0] < 30 and 36 < v[1] < 62]
    idx = rng.permutation(len(eu))
    return [eu[j] for j in idx[:14]], [eu[j] for j in idx[14:26]], [eu[j] for j in idx[26:36]]
EV = evenements()


def s_changements(nom, d, t_ev, phrases=("Who arrives.", "Who leaves.", "Who changes its name."), labels=("+ NEW COMPANY", "− STRUCK OFF", "~ RENAMED")):
    """Nouvelles sociétés, radiations, changements de nom (illustration des trois types du journal)."""
    enc = Encodeur(nom)
    types = [(labels[0], BLANC, EV[0]), (labels[1], VERMILLON, EV[1]), (labels[2], GLACE, EV[2])]
    for i in range(int(d * FPS)):
        t = i / FPS; u = lisse(t / d)
        cam = Camera(entre(6, 12, u), entre(49, 47, u), entre(2.05, 1.85, u), ox=-180, roll=entre(-4, 2, u))
        img = image_globe(cam, gain=0.9)
        bgra, s, c = toile(img)
        log = []
        for k, (lab, col, lst) in enumerate(types):
            t0 = t_ev[k]
            for j, (lon, lat, n, cc) in enumerate(lst):
                tj = t0 + j * 0.05
                age = t - tj
                if age < 0: continue
                x, y, pc, vis = proj1(cam, G.xyz(np.array([lon]), np.array([lat]))[0])
                if vis:
                    r = 4 + 46 * sortie(age / 0.9); a = 1 - lisse(age / 1.0)
                    c.set_source_rgba(*rgb(col, 0.9 * a)); c.set_line_width(2); c.arc(x, y, r, 0, 2 * math.pi); c.stroke()
                    c.set_source_rgba(*rgb(col, 0.95 if k != 1 else 0.95 * (1 - lisse(age / 1.2)))); c.arc(x, y, 3.2, 0, 2 * math.pi); c.fill()
                log.append((tj, lab, col, cc.upper()))
        voile_bas(c)
        # journal à droite
        log = sorted(log)[-12:]
        jx, jy, nmax = (70, int(H * 0.6), 8) if V else (W - 560, 250, 13)
        log = log[-(nmax - 1):]
        texte(c, "UPDATE JOURNAL", jx, jy, 22, MONO, ACIER, 0.9 * lisse((t - t_ev[0] + 0.2) / 0.3))
        for k, (tj, lab, col, cc) in enumerate(reversed(log)):
            a = lisse((t - tj) / 0.15) * (1 - k / 13)
            texte(c, f"{lab:<16} {cc}", jx, jy + 50 + k * 40, 26, MONO, col, a)
        for k, (lab, col, _) in enumerate(types):
            a = lisse((t - t_ev[k]) / 0.2) * (1 - lisse((t - (t_ev[k + 1] if k < 2 else d + 9)) / 0.2))
            texte(c, phrases[k], 70 if V else 120, H - 170 if V else H - 150, 76 if V else 84, FIN, BLANC, a)
        hud_globe(c, t, cam)
        flash(c, t)
        s.flush(); enc.ecrire(bgra)
    enc.fermer()


def s_liens(nom, d, t_mots, mots=("Companies", "Directors", "Parent companies", "Subsidiaries"), titre="And it connects them.", t_titre=0.05):
    enc = Encodeur(nom)
    for i in range(int(d * FPS)):
        t = i / FPS; u = lisse(t / d)
        cam = Camera(entre(-48, 22, u), entre(30, 34, u), entre(3.3, 3.0, u), ox=330)
        img = image_globe(cam, gain=0.75)
        bgra, s, c = toile(img)
        dessine_arcs(c, cam, t, PAIRES, debut=0.2, duree=4.2, rythme=0.35, n_max=320)
        if titre: phrase(c, t, titre, t_titre, t_titre + 0.75, x=120, y=(int(H * 0.6) if V else 330), taille=84, fin=t_mots[0] - 0.25)
        for k, m in enumerate(mots):
            a = lisse((t - t_mots[k]) / 0.2)
            y = (int(H * 0.66) if V else 420) + k * 92
            c.set_source_rgba(*rgb(VERMILLON if k == len(mots) - 1 else GLACE, a)); c.rectangle(122, y - 30, 14, 14); c.fill()
            texte(c, m, 160, y - 10, 60, FIN, BLANC, a)
            if k > 0:
                c.set_source_rgba(*rgb(ACIER, 0.8 * a)); c.set_line_width(1.5); c.move_to(129, y - 30 - 78 + 14); c.line_to(129, y - 30); c.stroke()
        texte(c, f"{LIENS['liens_directs']:,} PARENT-SUBSIDIARY LINKS  ·  GLEIF LEVEL 2".replace(",", " "), 86, H - 84, 22, MONO, GLACE, 0.75 * lisse((t - 0.6) / 0.5))
        hud_globe(c, t, cam)
        flash(c, t)
        s.flush(); enc.ecrire(bgra)
    enc.fermer()


def s_carte(nom, d, t2, txt1="What was scattered", txt2="becomes a single map.", t1=0.14, converge=True):
    """Ce qui était dispersé devient une seule carte : les lumières convergent."""
    enc = Encodeur(nom)
    base = G.LUM.copy()
    for i in range(int(d * FPS)):
        t = i / FPS; u = lisse(t / d)
        k = 1 - sortie((t - 0.15) / 1.9) if converge else 1.0 - 0.15 * t / d
        G.LUM = (base + ECART * k).astype(np.float32)
        cam = Camera(entre(30, 40, u), entre(20, 24, u), entre(3.6, 3.25, u))
        img = image_globe(cam, gain=0.4 + 0.6 * (1 - k) ** 2, terre=1 - 0.6 * k, grat=0.35 * (1 - k))
        G.LUM = base
        bgra, s, c = toile(img)
        if converge: dessine_arcs(c, cam, t + 10, PAIRES, debut=0, duree=0.1, alpha=0.35 * lisse((t - 1.3) / 0.8), n_max=200, rythme=0.35)
        voile_bas(c)
        if txt1: phrase(c, t, txt1, t1, t1 + 0.6, fin=(t2 - 0.3) if txt2 else None)
        if txt2: phrase(c, t, txt2, t2, t2 + 0.9)
        hud_globe(c, t, cam)
        flash(c, t)
        s.flush(); enc.ecrire(bgra)
    enc.fermer()


LOGO = cairo.ImageSurface.create_from_png("/home/claude/video-of/logo.png")


def s_fin(nom, d, t_tag, tag="The world's companies, in plain sight.", t_logo=0.1, mention=""):
    enc = Encodeur(nom)
    for i in range(int(d * FPS)):
        t = i / FPS; u = t / d
        cam = Camera(entre(40, 58, u), entre(24, 26, u), entre(3.25, 3.7, sortie(u)))
        img = image_globe(cam, gain=0.7)
        bgra, s, c = toile(img)
        dessine_arcs(c, cam, t + 10, PAIRES, debut=0, duree=0.1, alpha=0.25, n_max=200, rythme=0.3)
        g = cairo.RadialGradient(W / 2, H / 2, 60, W / 2, H / 2, 1000)
        g.add_color_stop_rgba(0, *rgb(NUIT, 0.86)); g.add_color_stop_rgba(1, *rgb(NUIT, 0.3))
        c.set_source(g); c.paint()
        a = sortie((t - t_logo) / 0.8); sc = 0.62 + 0.04 * a
        lw, lh = LOGO.get_width() * sc, LOGO.get_height() * sc
        c.save(); c.translate(W / 2 - lw / 2, H / 2 - lh / 2 - 50 + (1 - a) * 20); c.scale(sc, sc)
        c.set_source_surface(LOGO, 0, 0); c.paint_with_alpha(a); c.restore()
        phrase(c, t, tag, t_tag, t_tag + 1.0, x=W / 2 - largeur(c, tag, 64, MOY) / 2, y=H / 2 + 120, taille=64, police=MOY, couleur=BLANC)
        if mention:
            texte(c, mention, W / 2, H / 2 + 255, 20, MONO, ACIER, 0.9 * lisse((t - t_tag - 2.6) / 0.6), centre=True)
        texte(c, "openfirm.ch", W / 2, H / 2 + 200, 28, MONO, GLACE, 0.85 * lisse((t - t_tag - 2.3) / 0.6), centre=True)
        noir(c, t, d, sortie_=0.9)
        s.flush(); enc.ecrire(bgra)
    enc.fermer()


def s_bascule(nom, d, txt="BUT NOT FOR US.", t0=0.05, t1=1.4):
    """Silence : noir total, mots blancs énormes un à un ; à la fin, flash vermillon (le drop)."""
    enc = Encodeur(nom)
    mots = txt.split(" ")
    for i in range(int(d * FPS)):
        t = i / FPS
        img = np.zeros((H, W, 3), np.uint8)
        bgra, s, c = toile(img)
        if V:
            lignes = [mots[:2], mots[2:]]; tz = 210
        else:
            lignes = [mots]; tz = 190
        k = 0
        for j, l in enumerate(lignes):
            tot = largeur(c, " ".join(l), tz, GRAS); x = W / 2 - tot / 2
            yl = H / 2 + 68 + (j - (len(lignes) - 1) / 2) * tz * 1.05
            for m in l:
                tk = t0 + (t1 - t0) * k / len(mots); k += 1
                if t >= tk:
                    texte(c, m, x, yl, tz, GRAS, BLANC, 1.0)
                x += largeur(c, m + " ", tz, GRAS)
        s.flush(); enc.ecrire(bgra)
    enc.fermer()


# ---------- archives : image entière (4:3), bandes latérales avec le HUD ----------
LUT = np.zeros((256, 1, 3), np.uint8)
for i in range(256):
    v = min(1, max(0, ((i / 255) ** 1.1 - 0.04) * 1.15))
    for k, (a, b) in enumerate(zip(NUIT[::-1], GLACE[::-1])):
        LUT[i, 0, k] = int(a + (b - a) * v)


def lire(chemin, w, h):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", chemin, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    while True:
        b = p.stdout.read(w * h * 3)
        if len(b) < w * h * 3: break
        yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
    p.wait()


def dims(chemin):
    o = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", chemin]).decode().strip()
    w, h = o.split(","); return int(w), int(h)


def s_archive(nom, d, extrait, meta, textes, saut=0.0, vitesse=1.0, mots=None):
    """textes : [(texte, t0, t1, fin)] phrases ; mots : [(mot, t)] gros mots tapés au centre."""
    enc = Encodeur(nom); n = int(d * FPS)
    w, h = dims(extrait)
    frames = []
    for k, img in enumerate(lire(extrait, w, h)):
        if k < int(saut * FPS): continue
        frames.append(img)
        if len(frames) >= int(n * vitesse) + 2: break
    AW, AH = (1080, 810) if V else (1440, 1080)
    AX, AY = (0, 420) if V else (240, 0)
    yy, xx = np.mgrid[0:AH, 0:AW]
    vign = (1 - 0.5 * (((xx - AW / 2) / (AW * 0.7)) ** 2 + ((yy - AH / 2) / (AH * 0.7)) ** 2)).clip(0.3, 1).astype(np.float32)
    lignes = np.where(yy % 4 < 2, 1.0, 0.88).astype(np.float32)
    masque = (vign * lignes)[..., None]
    for i in range(n):
        t = i / FPS
        src = frames[min(len(frames) - 1, int(i * vitesse))]
        src = cv2.resize(src, (AW, AH), interpolation=cv2.INTER_AREA) if (w, h) != (AW, AH) else src
        g = cv2.cvtColor(src, cv2.COLOR_BGR2GRAY); g = cv2.createCLAHE(1.8, (8, 8)).apply(g)
        te = cv2.LUT(cv2.merge([g, g, g]), LUT)
        bruit = cv2.resize(np.random.normal(0, 7, (AH // 2, AW // 2)).astype(np.float32), (AW, AH), interpolation=cv2.INTER_NEAREST)[..., None]
        arch = (te.astype(np.float32) * masque + bruit).clip(0, 255).astype(np.uint8)
        img = np.zeros((H, W, 3), np.uint8); img[:] = NUIT[::-1]; img[AY:AY + AH, AX:AX + AW] = arch
        bgra, s, c = toile(img)
        # cadre fin autour de l'image
        c.set_source_rgba(*rgb(ACIER, 0.6)); c.set_line_width(1); c.rectangle(AX + 0.5, AY + 0.5, AW - 1, AH - 1); c.stroke()
        # informations d'archive (bandes latérales ; au-dessus de l'image en vertical)
        ix, iy = (60, AY - 150) if V else (40, 120)
        texte(c, "ARCHIVE", ix, iy, 18, MONO, ACIER, 0.9)
        texte(c, meta["titre"].upper(), ix, iy + 30, 18, MONO, GLACE, 0.9)
        texte(c, str(meta["annee"]), ix, iy + 58, 18, MONO, GLACE, 0.9)
        texte(c, "PUBLIC DOMAIN", ix, iy + 86, 18, MONO, ACIER, 0.8)
        rx = W - 150 if V else 1722
        if int(t * 2) % 2 == 0:
            c.set_source_rgba(*rgb(VERMILLON, 1)); c.arc(rx, iy - 7, 6, 0, 2 * math.pi); c.fill()
        texte(c, "REC", rx + 16, iy, 18, MONO, GLACE, 0.9)
        f = meta.get("debut_global", 0) + i
        texte(c, f"{f // FPS // 60:02d}:{f // FPS % 60:02d}:{f % FPS:02d}", rx, (AY + AH + 60) if V else H - 100, 18, MONO, GLACE, 0.8)
        if not V:
            gr = cairo.LinearGradient(0, H * 0.55, 0, H)
            gr.add_color_stop_rgba(0, *rgb(NUIT, 0)); gr.add_color_stop_rgba(1, *rgb(NUIT, 0.8))
            c.set_source(gr); c.rectangle(240, 0, 1440, H); c.fill()
        for (tx, t0, t1, fin) in textes:
            if V:
                phrase(c, t, tx, t0, t1, x=60, y=H - 330, taille=84, fin=fin)
            else:
                phrase(c, t, tx, t0, t1, x=300, y=H - 120, taille=80, fin=fin)
        if mots:
            act = [(m, tm) for m, tm in mots if t >= tm]
            if act:
                m, tm = act[-1]; nn = int(min(len(m), (t - tm) * 40 + 1))
                txt = m[:nn]
                wtx = largeur(c, m, 150, MONO)
                x0 = W / 2 - wtx / 2; ym = (AY + AH / 2 + 55) if V else H / 2
                c.set_source_rgba(*rgb(NUIT, 0.55)); c.rectangle(x0 - 30, ym - 130, wtx + 60, 170); c.fill()
                texte(c, txt, x0, ym, 150, MONO, BLANC, 1)
                if int(t * 4) % 2 == 0 or nn < len(m):
                    c.set_source_rgba(*rgb(VERMILLON, 1)); c.rectangle(x0 + largeur(c, txt, 150, MONO) + 8, ym - 110, 16, 120); c.fill()
        flash(c, t)
        s.flush(); enc.ecrire(bgra)
    enc.fermer()


if __name__ == "__main__":
    plan = json.load(open(os.path.join(ICI, "plan3.json")))
    seul = set(sys.argv[1:]); debut = 0
    for sc in plan:
        if not seul or sc["nom"] in seul:
            print("scène", sc["nom"], flush=True)
            kw = {k: v for k, v in sc.items() if k not in ("nom", "type", "d", "rouge", "glitch")}
            MODE.clear(); MODE.update({"rouge": sc.get("rouge", False), "glitch": sc.get("glitch", [])})
            if sc["type"] == "s_archive":
                kw["meta"] = dict(kw["meta"], debut_global=debut)
            globals()[sc["type"]](sc["nom"], sc["d"], **kw)
        debut += int(sc["d"] * FPS)
