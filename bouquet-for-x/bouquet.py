import math
import random
import shutil
import sys
import time

FPS = 30
TILT = -0.58
CAM = 4.6
YMID = 0.15
RAMP = ".,:;=+*#%@"
SOFT = ".:-=+*"
PETAL = "@@@%%%##**"
DAISY = "%##**++"
LEAFC = "%%##==--"
GREEN = (22, 28, 34, 70)
FACES = [":3", ":D", ":]", ":>"]
DENS = 1.0
MESSAGE = "for xueyin ♡"

random.seed(520)


def norm(x, y, z):
    l = math.sqrt(x * x + y * y + z * z) or 1.0
    return (x / l, y / l, z / l)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def clamp01(t):
    return 0.0 if t < 0 else 1.0 if t > 1 else t


def smooth(t):
    t = clamp01(t)
    return t * t * (3 - 2 * t)


def pop(t):
    t = clamp01(t)
    c = 1.6
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def bez(a, c, b, s):
    u = 1 - s
    return (u * u * a[0] + 2 * u * s * c[0] + s * s * b[0],
            u * u * a[1] + 2 * u * s * c[1] + s * s * b[1],
            u * u * a[2] + 2 * u * s * c[2] + s * s * b[2])


LX, LY, LZ = norm(-0.45, 0.75, -0.70)


class Canvas:
    def setup(self, W, H, ang):
        self.W = W
        self.rows = H - 1
        self.art = self.rows - 2
        self.scale = min(self.art / 2.55, (W - 2) / 5.2)
        self.cx = W / 2.0
        self.cy = self.art / 2.0
        n = W * self.rows
        self.z = [1e9] * n
        self.ch = [" "] * n
        self.col = [0] * n
        self.ca, self.sa = math.cos(ang), math.sin(ang)
        self.ct, self.st = math.cos(TILT), math.sin(TILT)

    def rot(self, x, y, z):
        x1 = x * self.ca + z * self.sa
        z1 = -x * self.sa + z * self.ca
        return x1, y * self.ct - z1 * self.st, y * self.st + z1 * self.ct

    def project(self, x, y, z):
        x, y, z = self.rot(x, y, z)
        f = CAM / (CAM + z)
        return self.cx + x * f * self.scale * 2.0, self.cy - (y - YMID) * f * self.scale, z

    def plot(self, fx, fy, z, ch, col):
        sx, sy = int(fx), int(fy)
        if 0 <= sx < self.W and 0 <= sy < self.art and fx >= 0 and fy >= 0:
            i = sy * self.W + sx
            if z < self.z[i]:
                self.z[i] = z
                self.ch[i] = ch
                self.col[i] = col

    def point(self, x, y, z, p):
        fx, fy, zz = self.project(x, y, z)
        sx, sy = int(fx), int(fy)
        if not (0 <= sx < self.W and 0 <= sy < self.art and fx >= 0 and fy >= 0):
            return
        i = sy * self.W + sx
        if zz >= self.z[i]:
            return
        ramp = p[6]
        if len(ramp) == 1:
            ch, col = ramp, p[7]
        elif ramp[0] == "P":
            nx, ny, nz = self.rot(p[3], p[4], p[5])
            b = abs(nx * LX + ny * LY + nz * LZ)
            f = p[8]
            lv = 0 if f < 0.38 else 1 if f < 0.72 else 2
            if b < 0.3:
                lv -= 1
            elif b > 0.75:
                lv += 1
            pal = p[7]
            col = pal[max(0, min(len(pal) - 1, lv))]
            ch = ramp[1 + min(len(ramp) - 2, int(f * (len(ramp) - 1)))]
        else:
            nx, ny, nz = self.rot(p[3], p[4], p[5])
            b = 0.12 + 0.88 * abs(nx * LX + ny * LY + nz * LZ)
            ch = ramp[min(len(ramp) - 1, int(b * len(ramp)))]
            col = p[7] if b > 0.5 else p[8]
        self.z[i] = zz
        self.ch[i] = ch
        self.col[i] = col

    def text(self, row, x0, s, col):
        for k, c in enumerate(s):
            x = x0 + k
            if 0 <= x < self.W and 0 <= row < self.rows:
                i = row * self.W + x
                self.ch[i] = c
                self.col[i] = col
                self.z[i] = -1e9

    def render(self):
        out = []
        W = self.W
        last = -1
        for r in range(self.rows):
            out.append("\x1b[%d;1H" % (r + 1))
            base = r * W
            for i in range(base, base + W):
                c = self.col[i]
                if c != last:
                    out.append("\x1b[38;5;%dm" % c if c else "\x1b[0m")
                    last = c
                out.append(self.ch[i])
        out.append("\x1b[0m")
        return "".join(out)

    def plain(self):
        W = self.W
        return "\n".join("".join(self.ch[r * W:(r + 1) * W]).rstrip() for r in range(self.rows))


class Flower:
    def __init__(self, head, kind, pal, start, R, grow=1.4, bloom=1.3):
        self.head, self.kind = head, kind
        self.pal = pal
        self.face = random.choice(FACES)
        self.start, self.grow, self.bloom, self.R = start, grow, bloom, R
        hx, hy, hz = head
        outward = bool(hx or hz)
        self.n = norm(hx * 1.9, 1.0, hz * 1.9) if outward else (0.0, 1.0, 0.0)
        self.base = (hx * 0.10, -1.55, hz * 0.10)
        self.ctrl = (hx * 0.14, -0.55, hz * 0.14)
        self.phase = random.uniform(0, 6.28)
        self.burst = [norm(random.gauss(0, 1), random.gauss(0, 1), random.gauss(0, 1)) for _ in range(14)]
        self.pts = []
        getattr(self, "build_" + kind)()
        self.leaf = self.build_leaf(norm(hx, 0, hz)) if outward else self.build_leaf((1.0, 0.0, 0.0))

    def basis(self):
        n = self.n
        a = (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 0.0, 1.0)
        u = norm(*cross(n, a))
        v = cross(n, u)
        return n, u, v

    def petal_layer(self, Rl, count, cup, twist, width, f0, f1, chars=PETAL):
        n, u, v = self.basis()
        rsteps = max(4, int(7 * DENS))
        for k in range(count):
            a0 = twist + 2 * math.pi * k / count
            for ri in range(1, rsteps + 1):
                f = ri / rsteps
                r = Rl * f
                w = (math.pi / count) * width * math.sin(math.pi * (0.12 + 0.88 * f))
                steps = 1 + int(ri * 1.3 * DENS)
                for j in range(steps + 1):
                    a = a0 + w * (2.0 * j / steps - 1)
                    ca, sa = math.cos(a), math.sin(a)
                    d = (u[0] * ca + v[0] * sa, u[1] * ca + v[1] * sa, u[2] * ca + v[2] * sa)
                    h = cup * Rl * f * f
                    sl = 2 * cup * f
                    nn = norm(n[0] - sl * d[0], n[1] - sl * d[1], n[2] - sl * d[2])
                    self.pts.append((r * d[0] + h * n[0], r * d[1] + h * n[1], r * d[2] + h * n[2],
                                     nn[0], nn[1], nn[2], "P" + chars, self.pal, f0 + (f1 - f0) * f))

    def build_rose(self):
        R, d = self.R, self.pal[0]
        self.petal_layer(R * 1.00, 6, 0.45, 0.20, 1.15, 0.40, 1.00)
        self.petal_layer(R * 0.72, 5, 0.85, 0.55, 1.15, 0.22, 0.72)
        self.petal_layer(R * 0.45, 4, 1.40, 0.00, 1.20, 0.00, 0.40)
        n, u, v = self.basis()
        for i in range(18):
            a = i * 0.95
            r = R * (0.02 + 0.17 * i / 18)
            ca, sa = math.cos(a), math.sin(a)
            h = R * 0.32
            self.pts.append((r * (u[0] * ca + v[0] * sa) + h * n[0],
                             r * (u[1] * ca + v[1] * sa) + h * n[1],
                             r * (u[2] * ca + v[2] * sa) + h * n[2], 0, 0, 0, "@", d, d))

    def build_daisy(self):
        R = self.R
        self.petal_layer(R, 12, 0.18, 0.0, 0.80, 0.35, 1.00, DAISY)
        self.petal_layer(R * 0.8, 12, 0.30, 0.26, 0.65, 0.30, 0.80, DAISY)
        n, u, v = self.basis()
        for rr in range(4):
            r = R * 0.24 * rr / 3
            m = max(1, int(rr * 6 * DENS))
            for j in range(m):
                a = 2 * math.pi * j / m
                ca, sa = math.cos(a), math.sin(a)
                h = R * 0.10
                self.pts.append((r * (u[0] * ca + v[0] * sa) + h * n[0],
                                 r * (u[1] * ca + v[1] * sa) + h * n[1],
                                 r * (u[2] * ca + v[2] * sa) + h * n[2],
                                 0, 0, 0, "@" if rr < 2 else "#", 220 if rr < 2 else 214, 0))

    def build_breath(self):
        R = self.R
        n, u, v = self.basis()
        for c in range(5):
            a = 2 * math.pi * c / 5 + random.uniform(-0.3, 0.3)
            cc = (R * 0.6 * (u[0] * math.cos(a) + v[0] * math.sin(a)) + n[0] * R * 0.3,
                  R * 0.6 * (u[1] * math.cos(a) + v[1] * math.sin(a)) + n[1] * R * 0.3,
                  R * 0.6 * (u[2] * math.cos(a) + v[2] * math.sin(a)) + n[2] * R * 0.3)
            for _ in range(int(10 * DENS)):
                ch = random.choice("oo*°.")
                self.pts.append((cc[0] + random.gauss(0, R * 0.22), cc[1] + random.gauss(0, R * 0.22),
                                 cc[2] + random.gauss(0, R * 0.22), 0, 0, 0, ch,
                                 random.choice((255, 255, 254, 225)), 0))

    def build_leaf(self, out):
        side = norm(*cross(out, (0.0, 1.0, 0.0)))
        pts = []
        L = 0.34
        k = max(6, int(10 * DENS))
        for i in range(1, k + 1):
            s = i / k
            w = 0.07 * math.sin(math.pi * s)
            c = (out[0] * L * s, 0.14 * s - 0.12 * s * s, out[2] * L * s)
            nn = norm(-out[0] * 0.4, 1.0, -out[2] * 0.4)
            for j in (-1.0, -0.5, 0.0, 0.5, 1.0):
                pts.append((c[0] + side[0] * w * j, c[1] + side[1] * w * j, c[2] + side[2] * w * j,
                            nn[0], nn[1], nn[2], "P" + LEAFC, GREEN, 0.2 + 0.6 * s))
        return pts

    def draw(self, cv, t):
        lt = t - self.start
        if lt <= 0:
            return
        g = smooth(lt / self.grow)
        bl = clamp01((lt - self.grow) / self.bloom)
        sw = 0.025 * math.sin(t * 1.3 + self.phase)
        hx, hy, hz = self.head
        H = (hx + sw, hy, hz + sw * 0.5)


        steps = int(60 * DENS)
        prev = None
        for i in range(steps + 1):
            s = i / steps
            if s > g:
                break
            fx, fy, z = cv.project(*bez(self.base, self.ctrl, H, s))
            if prev:
                dx, dy = fx - prev[0], fy - prev[1]
                if abs(dy) < abs(dx) * 0.35:
                    ch = "-"
                elif abs(dx) < abs(dy) * 0.45:
                    ch = "|"
                else:
                    ch = "/" if dx * dy < 0 else "\\"
                cv.plot(fx, fy, z, ch, 34)
            prev = (fx, fy)


        if g > 0.72:
            P = bez(self.base, self.ctrl, H, 0.72)
            ls = smooth((g - 0.72) / 0.28)
            for p in self.leaf:
                cv.point(P[0] + p[0] * ls, P[1] + p[1] * ls, P[2] + p[2] * ls, p)


        if bl <= 0:
            tip = bez(self.base, self.ctrl, H, g)
            fx, fy, z = cv.project(*tip)
            cv.plot(fx, fy, z - 0.01, "o", 71)
            return
        sc = pop(bl)
        for p in self.pts:
            cv.point(H[0] + p[0] * sc, H[1] + p[1] * sc, H[2] + p[2] * sc, p)


        a = (t - (self.start + self.grow + self.bloom * 0.45)) / 0.9
        if 0 < a < 1:
            ch = "*" if a < 0.35 else "+" if a < 0.7 else "."
            for d in self.burst:
                r = self.R * 0.7 + 0.55 * a
                fx, fy, z = cv.project(H[0] + d[0] * r, H[1] + d[1] * r, H[2] + d[2] * r)
                cv.plot(fx, fy, z, ch, 230)
            fx, fy, z = cv.project(H[0], H[1] + self.R + 0.15 + 0.35 * a, H[2])
            for k, c in enumerate(self.face):
                cv.plot(fx + k, fy, -9, c, 218)


def cone_r(y):
    return 0.14 + (y + 1.55) / 1.2 * 0.62


class Scene:
    def __init__(self):
        F = []

        F.append(Flower((0.0, 1.00, 0.0), "rose", (88, 124, 160, 203), 0.3, 0.36, grow=2.0, bloom=1.6))

        PINK = (125, 168, 205, 218)
        BLUSH = (132, 175, 218, 225)
        WHITE = (246, 251, 255, 231)
        LILAC = (96, 140, 183, 189)
        PEACH = (131, 174, 216, 223)
        kinds = [("rose", PINK), ("daisy", WHITE), ("rose", BLUSH),
                 ("daisy", BLUSH), ("rose", PEACH), ("daisy", WHITE)]
        for i, (k, pal) in enumerate(kinds):
            a = 2 * math.pi * i / 6 + 0.3
            F.append(Flower((0.46 * math.cos(a), 0.72, 0.46 * math.sin(a)), k, pal,
                            4.2 + i * 0.35, 0.30 if k == "rose" else 0.28))

        kinds = [("rose", LILAC), ("breath", WHITE), ("daisy", PINK), ("rose", PEACH),
                 ("breath", WHITE), ("rose", PINK), ("daisy", LILAC), ("breath", WHITE)]
        for i, (k, pal) in enumerate(kinds):
            a = 2 * math.pi * i / 8 + 0.3 + math.pi / 8
            F.append(Flower((0.86 * math.cos(a), 0.38, 0.86 * math.sin(a)), k, pal,
                            6.4 + i * 0.28, 0.27))
        self.flowers = F


        self.wrap = []
        nt, ny = int(150 * DENS), int(24 * DENS)
        for i in range(nt):
            th = 2 * math.pi * i / nt
            top = -0.36 + 0.07 * abs(math.sin(4 * th))
            for j in range(ny + 1):
                y = -1.55 + (top + 1.55) * j / ny
                r = cone_r(y)
                tn = th + 0.45 * math.sin(10 * th)
                nn = norm(math.cos(tn), 0.15, math.sin(tn))
                cb, cd = (231, 225) if math.sin(8 * th) > 0 else (225, 218)
                self.wrap.append((r * math.cos(th), y, r * math.sin(th), nn[0], nn[1], nn[2],
                                  SOFT, cb, cd, random.random()))
        self.greens = []
        for k in range(10):
            th = 2 * math.pi * k / 10 + 0.1
            rr = cone_r(-0.40)
            base = (rr * math.cos(th), -0.40, rr * math.sin(th))
            out = norm(math.cos(th), 1.1, math.sin(th))
            side = norm(-math.sin(th), 0.0, math.cos(th))
            pts = []
            m = max(6, int(11 * DENS))
            for i in range(1, m + 1):
                q = i / m
                w = 0.08 * math.sin(math.pi * q)
                c = (out[0] * 0.40 * q, out[1] * 0.40 * q - 0.12 * q * q, out[2] * 0.40 * q)
                for j in (-1.0, -0.5, 0.0, 0.5, 1.0):
                    pts.append((c[0] + side[0] * w * j, c[1], c[2] + side[2] * w * j,
                                -out[0] * 0.5, 1.0, -out[2] * 0.5, "P" + LEAFC, GREEN, 0.2 + 0.6 * q))
            self.greens.append((base, 8.2 + k * 0.08, pts))


        self.band = []
        nb = int(130 * DENS)
        for i in range(nb):
            th = 2 * math.pi * i / nb
            for y in (-0.86, -0.82, -0.78, -0.74):
                r = cone_r(y) + 0.02
                self.band.append((r * math.cos(th), y, r * math.sin(th),
                                  math.cos(th), 0, math.sin(th), RAMP, 197, 161, i / nb))
        self.bow = []
        zf = -(cone_r(-0.80) + 0.05)
        nbw = int(70 * DENS)
        for i in range(nbw):
            s = 2 * math.pi * i / nbw
            q = 1 + math.sin(s) ** 2
            x = 0.24 * math.cos(s) / q
            y = 0.30 * math.sin(s) * math.cos(s) / q
            for w in (-0.012, 0.012):
                self.bow.append((x, y + w, -0.03 * abs(math.cos(s)), 0, 0.2 * math.sin(s), -1,
                                 RAMP, 197, 161))
        for side in (-1, 1):
            for i in range(int(14 * DENS)):
                s = i / (14 * DENS)
                self.bow.append((side * 0.10 * s, -0.30 * s, -0.01, side * 0.3, 0, -1, RAMP, 197, 161))
        self.bow.append((0, 0, -0.05, 0, 0, -1, "@", 197, 0))
        self.bow_at = (0.0, -0.80, zf)


        self.sparks = [(random.uniform(0, 6.28), random.uniform(0.95, 1.55), random.uniform(0, 3),
                        random.uniform(0.12, 0.3), random.uniform(0.25, 0.7) * random.choice((-1, 1)),
                        random.uniform(0, 6.28), random.choice((229, 219, 213, 159, 225, 230)))
                       for _ in range(46)]
        self.cats = [(random.uniform(0, 6.28), random.uniform(1.0, 1.5), random.uniform(0, 3),
                      random.uniform(0.1, 0.2), random.uniform(0.2, 0.4) * random.choice((-1, 1)),
                      random.choice((218, 225, 213, 219, 159, 229)), FACES[k % len(FACES)]) for k in range(12)]
        self.stars = None
        self.star_size = None

    def make_stars(self, W, rows):
        self.star_size = (W, rows)
        self.stars = [(random.randrange(W), random.randrange(rows), random.uniform(0, 6.28),
                       random.uniform(0.6, 2.2)) for _ in range(W * rows // 32)]

    def draw(self, cv, t):
        for f in self.flowers:
            f.draw(cv, t)

        for base, st, pts in self.greens:
            gs = smooth((t - st) / 0.8)
            if gs > 0:
                for p in pts:
                    cv.point(base[0] + p[0] * gs, base[1] + p[1] * gs, base[2] + p[2] * gs, p)

        ncat = int(len(self.cats) * smooth((t - 5.0) / 6.0))
        for k in range(ncat):
            th0, rr, y0, vy, om, col, face = self.cats[k]
            th = th0 + om * t
            y = -1.3 + ((y0 + vy * t) % 2.7)
            fx, fy, z = cv.project(rr * math.cos(th), y, rr * math.sin(th))
            for j, c in enumerate(face):
                cv.plot(fx + j, fy, z, c, col)

        wp = smooth((t - 9.4) / 2.0)
        if wp > 0:
            for p in self.wrap:
                if p[9] < wp:
                    cv.point(p[0], p[1], p[2], p)

        rp = clamp01((t - 11.0) / 1.0)
        if rp > 0:
            for p in self.band:
                if p[9] <= rp:
                    cv.point(p[0], p[1], p[2], p)
            bs = pop((t - 11.6) / 0.8)
            if bs > 0:
                bx, by, bz = self.bow_at
                for p in self.bow:
                    cv.point(bx + p[0] * bs, by + p[1] * bs, bz + p[2] * bs, p)

        nvis = int(len(self.sparks) * smooth((t - 2.8) / 6.0))
        for k in range(nvis):
            th0, rr, y0, vy, om, ph, col = self.sparks[k]
            th = th0 + om * t
            y = -1.45 + ((y0 + vy * t) % 2.9)
            b = 0.5 + 0.5 * math.sin(t * 3.1 + ph)
            ch = "✦" if b > 0.85 else "*" if b > 0.6 else "+" if b > 0.3 else "."
            fx, fy, z = cv.project(rr * math.cos(th), y, rr * math.sin(th))
            cv.plot(fx, fy, z, ch, col)


        if self.star_size != (cv.W, cv.art):
            self.make_stars(cv.W, cv.art)
        for x, y, ph, sp in self.stars:
            i = y * cv.W + x
            if cv.z[i] < 1e9:
                continue
            b = 0.5 + 0.5 * math.sin(t * sp + ph)
            if b < 0.35:
                continue
            ch = "✧" if b > 0.95 else "*" if b > 0.85 else "+" if b > 0.65 else "."
            cv.ch[i] = ch
            cv.col[i] = 230 if b > 0.85 else 247 if b > 0.6 else 240


        n = int((t - 13.0) / 0.13)
        if n > 0:
            s = MESSAGE[:n]
            x0 = (cv.W - len(MESSAGE)) // 2
            cv.text(cv.rows - 1, x0, s[:-1] if s.endswith("♡") else s, 218)
            if s.endswith("♡"):
                beat = 197 if math.sin(t * 6) > 0 else 211
                cv.text(cv.rows - 1, x0 + len(s) - 1, "♡", beat)
            elif int(t * 3) % 2 == 0:
                cv.text(cv.rows - 1, x0 + len(s), "_", 218)


def spin_speed(t):
    return 0.30 + 0.35 * smooth((t - 10.0) / 4.0)


def setup_density():
    global DENS
    W, H = shutil.get_terminal_size((100, 40))
    scale = min((H - 3) / 2.55, (W - 2) / 5.2)
    DENS = max(0.7, min(2.2, scale / 13.0))


def snapshot(t, W, H):
    global DENS
    scale = min((H - 3) / 2.55, (W - 2) / 5.2)
    DENS = max(0.7, min(2.2, scale / 13.0))
    sc = Scene()
    ang, tt, dt = 0.0, 0.0, 1.0 / FPS
    while tt < t:
        ang += spin_speed(tt) * dt
        tt += dt
    cv = Canvas()
    cv.setup(W, H, ang)
    sc.draw(cv, t)
    print(cv.plain())


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "--snap":
        snapshot(float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]))
        return
    setup_density()
    sc = Scene()
    cv = Canvas()
    out = sys.stdout
    out.write("\x1b[?1049h\x1b[?25l\x1b[2J")
    try:
        t0 = time.time()
        last = t0
        ang = 0.0
        while True:
            now = time.time()
            t = now - t0
            ang += spin_speed(t) * (now - last)
            last = now
            W, H = shutil.get_terminal_size((100, 40))
            if H < 12 or W < 30:
                out.write("\x1b[H\x1b[2Jmake the window bigger pls")
                out.flush()
                time.sleep(0.3)
                continue
            cv.setup(W, H, ang)
            sc.draw(cv, t)
            out.write(cv.render())
            out.flush()
            time.sleep(max(0.0, 1.0 / FPS - (time.time() - now)))
    except KeyboardInterrupt:
        pass
    finally:
        out.write("\x1b[0m\x1b[?25h\x1b[?1049l")
        out.flush()
        print("♡ for xueyin ♡")


if __name__ == "__main__":
    main()
