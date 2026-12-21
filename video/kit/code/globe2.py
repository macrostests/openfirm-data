"""Globe 3D de la vidéo v2 : rendu maison (numpy + OpenCV + cairo), perspective, lumières d'entreprises réalistes.
Données : points.json (villes récoltées, registres nationaux + socle LEI), terres de pays.json (Natural Earth via topojson)."""
import json, math, os, sys
import numpy as np, cv2
import cairocffi as cairo

VERT = bool(os.environ.get('OF_VERTICAL'))
W, H = (1080, 1920) if VERT else (1920, 1080)
ICI = os.path.dirname(os.path.abspath(__file__))
NUIT = np.array([0x1C, 0x13, 0x03], np.float32)      # BGR
MARINE = np.array([0x43, 0x2E, 0x08], np.float32)
ACIER = np.array([0x91, 0x7E, 0x5F], np.float32)
GLACE = np.array([0xEA, 0xDF, 0xC9], np.float32)
BLANC = np.array([0xFA, 0xF7, 0xF3], np.float32)
VERM = np.array([0x31, 0x4F, 0xFF], np.float32)
rng = np.random.default_rng(11)


def xyz(lon, lat):
    lo, la = np.radians(lon), np.radians(lat)
    return np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], -1)


# ---------- terres : masque équirectangulaire ----------
sys.path.insert(0, "/home/claude/video-of")
from monde import anneaux, TOPO   # noqa: E402

def masque_equi(w=4096, h=2048):
    s = cairo.ImageSurface(cairo.FORMAT_A8, w, h); c = cairo.Context(s)
    for r in anneaux(TOPO, "land"):
        u = [r[0][0]]
        for (l0, _), (l1, _) in zip(r, r[1:]):
            d = l1 - l0; d -= 360 if d > 180 else (-360 if d < -180 else 0); u.append(u[-1] + d)
        for dec in (-360, 0, 360):
            for i, (lon, (_, lat)) in enumerate(zip(u, r)):
                x = (lon + dec + 180) / 360 * w; y = (90 - lat) / 180 * h
                (c.move_to if i == 0 else c.line_to)(x, y)
            c.close_path()
    c.set_fill_rule(cairo.FILL_RULE_WINDING); c.fill(); s.flush()
    return np.frombuffer(s.get_data(), np.uint8).reshape(h, s.get_stride())[:, :w] > 0

CACHE = os.path.join(ICI, "cache_globe.npz")
if os.path.exists(CACHE):
    z = np.load(CACHE); TERRE = z["terre"]; LUM = z["lum"]; LW = z["lw"]; LCC = z["lcc"]; LLL = z["lll"]
else:
    m = masque_equi()
    n = 900_000; i = np.arange(n) + 0.5
    la = np.degrees(np.arcsin(1 - 2 * i / n)); lo = (np.degrees(i * math.pi * (3 - math.sqrt(5))) % 360) - 180
    garde = m[np.clip(((90 - la) / 180 * 2048).astype(int), 0, 2047), np.clip(((lo + 180) / 360 * 4096).astype(int), 0, 4095)]
    TERRE = xyz(lo[garde], la[garde]).astype(np.float32)
    # lumières : chaque ville devient une tache de particules, plus large et plus dense quand elle compte plus d'entreprises
    pts = json.load(open(os.path.join(ICI, "points.json")))
    L, Wt, C, LL = [], [], [], []
    for lon, lat, k, cc in pts:
        mpart = int(min(1800, max(3, round(k ** 0.42 * 1.4))))
        sig = (1.0 + 0.9 * k ** 0.22) / 6371.0            # radians (km / rayon terrestre)
        d = rng.standard_normal((mpart, 2)) * sig
        r = np.abs(rng.standard_normal(mpart)) ** 1.6 * 0.6 + 0.4   # cœur plus dense
        d *= r[:, None]
        la2 = lat + np.degrees(d[:, 1]); lo2 = lon + np.degrees(d[:, 0]) / max(0.2, math.cos(math.radians(lat)))
        L.append(np.stack([lo2, la2], 1)); Wt.append(np.full(mpart, (math.log10(k + 1) ** 2.2) / mpart, np.float32)); C.append(np.full(mpart, hash(cc) % 997))
        LL.append(np.stack([lo2, la2], 1))
    LLL = np.concatenate(LL).astype(np.float32)
    LUM = xyz(LLL[:, 0], LLL[:, 1]).astype(np.float32)
    LW = np.concatenate(Wt); LW = (LW / np.median(LW)).astype(np.float32)
    LCC = np.concatenate(C).astype(np.int32)
    np.savez(CACHE, terre=TERRE, lum=LUM, lw=LW, lcc=LCC, lll=LLL)

# graticule
_g = []
for la in range(-75, 90, 15):
    lo = np.linspace(-180, 180, 1400); _g.append(xyz(lo, np.full_like(lo, la)))
for lo in range(-180, 180, 15):
    la = np.linspace(-85, 85, 700); _g.append(xyz(np.full_like(la, lo), la))
GRAT = np.concatenate(_g).astype(np.float32)


class Camera:
    def __init__(self, lon, lat, dist, ox=0.0, oy=0.0, roll=0.0, f=1500.0):
        if VERT:   # format vertical : globe centré, un peu au-dessus du milieu, focale réduite
            ox, oy, f = 0.0, oy - 230.0, f * 0.72
        self.lon, self.lat, self.dist, self.ox, self.oy, self.roll, self.f = lon, lat, dist, ox, oy, roll, f

    def base(self):
        c = xyz(self.lon, self.lat)
        e = np.array([-math.sin(math.radians(self.lon)), math.cos(math.radians(self.lon)), 0.0])
        n = np.cross(c, e)
        r = math.radians(self.roll); e, n = e * math.cos(r) + n * math.sin(r), -e * math.sin(r) + n * math.cos(r)
        return c, e, n

    def proj(self, P, rayon=None):
        """P (N,3) -> u, v, profondeur, visible."""
        c, e, n = self.base()
        pc = P @ c; z = self.dist - pc
        x = P @ e; y = P @ n
        u = W / 2 + self.ox + self.f * x / z; v = H / 2 + self.oy - self.f * y / z
        if rayon is None:
            vis = pc > 1.0 / self.dist
        else:   # point en hauteur : caché seulement s'il est derrière le globe
            vis = (pc > 1.0 / self.dist) | (rayon * rayon - 1 > (rayon * rayon) * (1 - (pc / rayon) ** 2) * 0 + 0) & (pc > -0.2)
        return u, v, pc, vis

    def rayon_ecran(self):
        return self.f / math.sqrt(self.dist ** 2 - 1)


def splat(buf, u, v, w):
    """Dépôt bilinéaire de poids w aux positions (u, v) dans buf (H, W) float32."""
    k = (u >= 0) & (u < W - 1) & (v >= 0) & (v < H - 1)
    u, v, w = u[k], v[k], w[k]
    x0 = u.astype(np.int32); y0 = v.astype(np.int32); fx = u - x0; fy = v - y0
    i = y0 * W + x0; tot = H * W
    b = buf.reshape(-1)
    b += np.bincount(i, w * (1 - fx) * (1 - fy), tot)
    b += np.bincount(i + 1, w * fx * (1 - fy), tot)
    b += np.bincount(i + W, w * (1 - fx) * fy, tot)
    b += np.bincount(i + W + 1, w * fx * fy, tot)


def flou(img, s, facteur=4):
    """Flou large fait au quart de la taille."""
    p = cv2.resize(img, (W // facteur, H // facteur), interpolation=cv2.INTER_AREA)
    p = cv2.GaussianBlur(p, (0, 0), s / facteur)
    return cv2.resize(p, (W, H), interpolation=cv2.INTER_LINEAR)


# fond : nuit, léger dégradé, vignette (fait une fois)
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
_r = np.hypot((_xx - W / 2) / (W / 2), (_yy - H / 2) / (H / 2))
FOND = (NUIT[None, None, :] * (1.15 - 0.45 * np.clip(_r, 0, 1.4)[..., None])).astype(np.float32)
_et = rng.random((900, 3)); ETOILES = (_et[:, 0] * W, _et[:, 1] * H, _et[:, 2] ** 3)


def rendre(cam, lum=1.0, terre=1.0, grat=0.35, eclat=None, gain=1.0, etoiles=1.0, atmos=1.0):
    """Image BGR float32 (0..255). eclat : multiplicateur par particule (balayage, apparition)."""
    img = FOND.copy()
    # étoiles très discrètes
    if etoiles > 0:
        st = np.zeros((H, W), np.float32); splat(st, ETOILES[0].copy(), ETOILES[1].copy(), ETOILES[2] * 60 * etoiles)
        img += st[..., None] * (ACIER / 255.0)[None, None, :]
    # disque du globe + atmosphère
    R = cam.rayon_ecran(); cx, cy = W / 2 + cam.ox, H / 2 + cam.oy
    d = np.hypot(_xx - cx, _yy - cy) / R
    disque = np.clip((1.0 - d) * R / 1.5, 0, 1)
    corps = (MARINE * 0.55)[None, None, :] * (0.55 + 0.45 * np.clip(1 - d, 0, 1) ** 0.5)[..., None]
    img = img * (1 - disque[..., None]) + corps * disque[..., None]
    if atmos > 0:
        bord = np.exp(-((d - 1.0) / 0.018) ** 2) * (d > 0.9) + np.exp(-np.clip(d - 1, 0, None) / 0.06) * (d >= 1) * 0.35
        img += (bord * atmos)[..., None] * (ACIER * 0.55)[None, None, :]
    # graticule et terres (trame de points)
    dots = np.zeros((H, W), np.float32)
    if grat > 0:
        u, v, pc, vis = cam.proj(GRAT); splat(dots, u[vis], v[vis], np.full(vis.sum(), 0.22 * grat, np.float32) * np.clip(pc[vis] * 3, 0, 1))
    if terre > 0:
        u, v, pc, vis = cam.proj(TERRE)
        taille = max(1.0, min(3.0, R / 600))
        splat(dots, u[vis], v[vis], (0.55 * terre * np.clip(pc[vis] * 2.2, 0.15, 1)).astype(np.float32) * taille)
    img += dots[..., None] * (ACIER * 0.9)[None, None, :]
    # lumières des entreprises
    acc = np.zeros((H, W), np.float32)
    u, v, pc, vis = cam.proj(LUM)
    w = LW * lum
    if eclat is not None:
        w = w * eclat
    w = w[vis] * np.clip(pc[vis], 0.05, 1) ** 0.8
    zoomf = (R / 900.0) ** 0.85
    splat(acc, u[vis], v[vis], (w * 0.55 * gain * zoomf).astype(np.float32))
    coeur = 1 - np.exp(-acc * 1.1)
    halo = flou(acc, 5.0, 2); halo2 = flou(acc, 26.0, 4)
    img += coeur[..., None] * BLANC[None, None, :]
    img += np.clip(halo * 1.3, 0, 1.0)[..., None] * (GLACE * 0.75)[None, None, :]
    img += np.clip(halo2 * 2.6, 0, 0.8)[..., None] * (ACIER * 0.55)[None, None, :]
    return img


def ville_xyz(lon, lat, alt=0.0):
    return xyz(np.array([lon]), np.array([lat]))[0] * (1 + alt)


def arc_points(a, b, n=90, haut=0.18):
    """Grand cercle entre a et b (lon, lat), surélevé."""
    A = xyz(np.array([a[0]]), np.array([a[1]]))[0]; B = xyz(np.array([b[0]]), np.array([b[1]]))[0]
    om = math.acos(max(-1, min(1, float(A @ B))))
    t = np.linspace(0, 1, n)
    if om < 1e-6:
        return np.repeat(A[None], n, 0), t
    P = (np.sin((1 - t) * om)[:, None] * A + np.sin(t * om)[:, None] * B) / math.sin(om)
    h = 1 + haut * om / math.pi * 2.2 * np.sin(math.pi * t)
    return P * h[:, None], t


def vers_uint8(img):
    return np.clip(img, 0, 255).astype(np.uint8)


if __name__ == "__main__":
    import time
    print("terre", TERRE.shape, "lumières", LUM.shape)
    for nom, cam in [("t_monde", Camera(10, 25, 3.2)), ("t_europe", Camera(8, 47, 1.55, f=1500)), ("t_ameriques", Camera(-80, 15, 2.6))]:
        t0 = time.time(); im = rendre(cam); print(nom, round(time.time() - t0, 2), "s")
        cv2.imwrite(f"/tmp/{nom}.jpg", vers_uint8(im), [cv2.IMWRITE_JPEG_QUALITY, 90])
