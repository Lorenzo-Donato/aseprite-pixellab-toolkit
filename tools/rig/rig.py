"""Rig 3D de Alikhann.

Fonte unica de verdade das poses: daqui saem, para as 8 direcoes,
  * os esqueletos (18 juntas COCO) enviados ao PixelLab (animate-with-skeleton-v3);
  * os sockets das maos/armas por frame, lidos pelo jogo;
  * os sprites PLACEHOLDER usados enquanto a arte final nao existe.

Espaco local do personagem, em fracoes da altura H:  r = direita, u = cima, f = frente.
"""
import math
import numpy as np

DIRS = ["south", "south-east", "east", "north-east", "north", "north-west", "west", "south-west"]
YAW = [90, 45, 0, -45, -90, -135, 180, 135]  # graus, y da tela para baixo
CELL = 80
FEET = (40, 64)
PITCH = math.radians(20)        # camera "low top-down" do PixelLab
W_PITCH = math.radians(42)      # armas em golpe: camera mais alta para o golpe ler no chao
C_PITCH = math.radians(24)      # armas em repouso: quase a camera do corpo, para a lamina pender ao lado da perna
CARRY = {"idle", "walk", "run", "hurt", "block", "parry", "cast", "drink", "kneel"}

# proporcoes calibradas com o esqueleto estimado pelo PixelLab no corpo humano aprovado
HUMAN = dict(H=48.0, hip=.515, shoulder=.805, neck=.82, head=.925, shw=.125, hipw=.065,
             uarm=.18, farm=.175, thigh=.25, shin=.24, headr=.095)
ISOK = dict(HUMAN)   # o Isok foi gerado como estado do mesmo corpo: compartilha o esqueleto
BRUTE = dict(HUMAN, H=78.0, shw=.155, hipw=.08, headr=.075, head=.86, uarm=.19, farm=.18)


def v(*a): return np.array(a, float)
def rad(d): return math.radians(d)
def sph(az, el):
    """az 0 = frente, + = direita; el + = cima."""
    a, e = rad(az), rad(el)
    return v(math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e))
def rot_r(p, ang, piv):
    c, s = math.cos(ang), math.sin(ang); q = p - piv
    return piv + v(q[0], q[1] * c - q[2] * s, q[1] * s + q[2] * c)
def rot_u(p, ang, piv):
    c, s = math.cos(ang), math.sin(ang); q = p - piv
    return piv + v(q[0] * c + q[2] * s, q[1], -q[0] * s + q[2] * c)

def ik(a, b, l1, l2, pole):
    d = b - a; L = max(np.linalg.norm(d), 1e-6); n = d / L
    L2 = min(L, (l1 + l2) * .999)
    b = a + n * L2
    x = (l1 * l1 - l2 * l2 + L2 * L2) / (2 * L2)
    h = math.sqrt(max(l1 * l1 - x * x, 0))
    p = pole - n * np.dot(pole, n); m = np.linalg.norm(p)
    p = p / m if m > 1e-6 else v(0, 0, 1)
    return a + n * x + p * h, b


# ------------------------------------------------------------------ poses
BASE = dict(hipu=0., hipf=0., lean=6., twist=0., side=0., spin=0., spinu=.3, headp=0.,
            fr=(.075, 0., -.05), fl=(-.075, 0., .07),
            hr=(.19, .43, .09), hl=(-.19, .43, .08),
            w=(24., -56.), two=0., gu=.0)

def P(**k): return dict(BASE, **k)

def lerp(a, b, t):
    o = {}
    for k in a:
        if isinstance(a[k], tuple): o[k] = tuple(x + (y - x) * t for x, y in zip(a[k], b[k]))
        else: o[k] = a[k] + (b[k] - a[k]) * t
    return o

def arm(az, el, reach, h=.66):
    """mao direita a partir do centro do peito."""
    d = sph(az, el) * reach
    return (d[0] + .05, h + d[1], d[2])

def gait(n, step, lift, lean, bob, swing, w, elbow=.0):
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n; s, c = math.sin(a), math.cos(a)
        out.append(P(lean=lean, hipu=-abs(s) * bob, twist=c * 7,
                     fr=(.06, max(0, -s) * lift, c * step), fl=(-.06, max(0, s) * lift, -c * step),
                     hr=(.18, .44 + elbow, .05 - c * swing), hl=(-.18, .44 + elbow, .05 + c * swing), w=(w[0], w[1] - c * swing * 110)))
    return out

def keys(n, ks):
    """ks: [(frame, pose)]; interpola linearmente."""
    out = []
    for i in range(n):
        for (f0, p0), (f1, p1) in zip(ks, ks[1:]):
            if f0 <= i <= f1:
                out.append(lerp(p0, p1, (i - f0) / max(f1 - f0, 1))); break
        else: out.append(ks[-1][1])
    return out

STEP_R = dict(fr=(.08, 0, .16), fl=(-.08, 0, -.12))
STEP_L = dict(fr=(.09, 0, -.14), fl=(-.08, 0, .16))

def two(az, el, reach, waz, wel, h=.6, **k):
    d = sph(az, el) * reach; hr = (d[0], h + d[1], d[2])
    wd = sph(waz, wel); hl = (hr[0] - wd[0] * .11, hr[1] - wd[1] * .11, hr[2] - wd[2] * .11)
    return P(hr=hr, hl=hl, w=(waz, wel), two=1., **k)

def build():
    A = {}
    A["idle"] = [P(hipu=-.004), P(hipu=-.012, hr=(.19, .425, .09), hl=(-.19, .425, .08), w=(24., -58.)), P(hipu=-.018, hr=(.19, .42, .09), hl=(-.19, .42, .08), w=(24., -60.)), P(hipu=-.012, hr=(.19, .425, .09), hl=(-.19, .425, .08), w=(24., -58.))]
    A["walk"] = gait(8, .13, .05, 7, .015, .07, (20., -52.))
    A["run"] = gait(8, .22, .12, 20, .03, .14, (150., -28.), .05)
    tuck = dict(hr=(.09, .36, .18), hl=(-.09, .36, .18), fr=(.06, .16, .1), fl=(-.06, .16, .1), lean=55., hipu=-.12, w=(20., 10.), headp=20.)
    A["roll"] = [P(lean=30, hipu=-.12, hr=(.13, .25, .3), hl=(-.13, .25, .3), **STEP_L)] + \
                [P(**tuck, spin=s, spinu=.27, gu=g) for s, g in ((70, -.06), (140, -.12), (210, -.14), (280, -.1), (330, -.05))] + \
                [P(lean=32, hipu=-.14, **STEP_R), P(lean=14, hipu=-.05, **STEP_R)]
    A["backstep"] = [P(lean=-4, hipu=-.08, **STEP_R), P(lean=14, hipu=-.02, fr=(.08, .06, .12), fl=(-.08, .08, .02), gu=.04), P(lean=18, hipu=-.09, **STEP_L), P(lean=8, hipu=-.03, **STEP_L)]
    # --- uma mao
    gL = dict(hl=(-.17, .5, .13))
    A["light1"] = keys(5, [(0, P(twist=38, hr=arm(100, 8, .27), w=(130., 25.), **gL, **STEP_L)),
                           (1, P(twist=20, hr=arm(62, 4, .31), w=(78., 8.), **gL, **STEP_R)),
                           (2, P(twist=-8, lean=12, hr=arm(8, -4, .33), w=(4., -6.), **gL, **STEP_R)),
                           (3, P(twist=-32, lean=12, hr=arm(-42, -14, .28), w=(-72., -12.), **gL, **STEP_R)),
                           (4, P(twist=-26, lean=9, hr=arm(-46, -26, .24), w=(-100., -20.), **gL, **STEP_R))])
    A["light2"] = keys(5, [(0, P(twist=-38, hr=arm(-58, 2, .24), w=(-125., 15.), **gL, **STEP_R)),
                           (1, P(twist=-18, hr=arm(-32, 0, .29), w=(-68., 4.), **gL, **STEP_L)),
                           (2, P(twist=10, lean=12, hr=arm(14, -2, .33), w=(2., 0.), **gL, **STEP_L)),
                           (3, P(twist=32, lean=10, hr=arm(66, 2, .31), w=(76., 6.), **gL, **STEP_L)),
                           (4, P(twist=30, hr=arm(84, -8, .27), w=(108., 4.), **gL, **STEP_L))])
    A["light3"] = keys(5, [(0, P(twist=26, hr=arm(70, 28, .24), w=(60., 100.), **gL, **STEP_L)),
                           (1, P(twist=12, hr=arm(38, 38, .31), w=(10., 66.), **gL, **STEP_R)),
                           (2, P(twist=-6, lean=16, hr=arm(6, 0, .34), w=(0., 0.), **gL, **STEP_R)),
                           (3, P(twist=-14, lean=22, hr=arm(-4, -34, .32), w=(-8., -34.), **gL, **STEP_R)),
                           (4, P(twist=-10, lean=17, hr=arm(0, -42, .3), w=(-10., -38.), **gL, **STEP_R))])
    A["heavy"] = keys(7, [(0, P(twist=20, lean=0, hr=arm(80, 26, .24), w=(120., 60.), **gL, **STEP_L)),
                          (1, P(twist=32, lean=-6, hr=arm(80, 58, .28), w=(170., 40.), **gL, **STEP_L)),
                          (2, P(twist=34, lean=-8, hr=arm(78, 62, .28), w=(176., 30.), **gL, **STEP_L)),
                          (3, P(twist=6, lean=12, hr=arm(16, 30, .34), w=(8., 55.), **gL, **STEP_R)),
                          (4, P(twist=-10, lean=28, hipu=-.06, hr=arm(2, -22, .35), w=(0., -18.), **gL, **STEP_R)),
                          (5, P(twist=-14, lean=33, hipu=-.09, hr=arm(-4, -48, .33), w=(-6., -36.), **gL, **STEP_R)),
                          (6, P(twist=-8, lean=22, hipu=-.05, hr=arm(4, -46, .3), w=(0., -40.), **gL, **STEP_R))])
    # --- duas maos
    A["great1"] = keys(5, [(0, two(75, 6, .24, 135, 22, twist=48, **STEP_L)), (1, two(48, 2, .28, 80, 8, twist=28, **STEP_R)),
                           (2, two(6, -4, .31, 4, -4, twist=-4, lean=15, **STEP_R)), (3, two(-44, -8, .27, -78, -8, twist=-40, lean=14, **STEP_R)),
                           (4, two(-54, -14, .24, -118, -12, twist=-42, lean=10, **STEP_R))])
    A["great2"] = keys(5, [(0, two(-60, 0, .24, -138, 12, twist=-50, **STEP_R)), (1, two(-38, 0, .28, -76, 4, twist=-28, **STEP_L)),
                           (2, two(8, -2, .31, 2, 0, twist=6, lean=15, **STEP_L)), (3, two(56, 0, .28, 78, 4, twist=40, lean=12, **STEP_L)),
                           (4, two(68, -4, .25, 118, 6, twist=44, lean=8, **STEP_L))])
    A["greathv"] = keys(7, [(0, two(30, 25, .22, 60, 70, twist=16, **STEP_L)), (1, two(25, 66, .27, 172, 42, twist=14, lean=-8, **STEP_L)),
                            (2, two(20, 70, .27, 178, 26, twist=14, lean=-11, **STEP_L)), (3, two(8, 40, .32, 4, 58, lean=10, **STEP_R)),
                            (4, two(0, -14, .34, 0, -14, lean=30, hipu=-.08, **STEP_R)), (5, two(0, -44, .33, 0, -34, lean=36, hipu=-.12, **STEP_R)),
                            (6, two(0, -42, .3, 0, -36, lean=24, hipu=-.07, **STEP_R))])
    # --- estocada (lanca)
    A["thrust1"] = keys(5, [(0, two(105, -8, .20, 4, 2, twist=44, lean=2, **STEP_L)), (1, two(100, -8, .23, 2, 2, twist=48, lean=0, **STEP_L)),
                            (2, two(14, -4, .33, 0, -2, twist=-4, lean=16, **STEP_R)), (3, two(8, -4, .35, 0, -3, twist=-12, lean=20, hipu=-.04, **STEP_R)),
                            (4, two(40, -10, .27, 2, -2, twist=14, lean=10, **STEP_R))])
    A["thrust2"] = keys(5, [(0, two(90, 10, .20, 2, -6, twist=36, lean=0, **STEP_R)), (1, two(95, 14, .22, 0, -8, twist=44, lean=-3, **STEP_R)),
                            (2, two(10, 2, .33, 0, -10, twist=-6, lean=14, **STEP_L)), (3, two(4, 0, .35, 0, -12, twist=-14, lean=18, hipu=-.04, **STEP_L)),
                            (4, two(40, -8, .27, 4, -6, twist=12, lean=8, **STEP_L))])
    # --- defesa
    g = dict(hr=(.2, .46, .02), w=(40., 10.), fr=(.09, 0, -.12), fl=(-.08, 0, .1))
    A["block"] = [P(hl=(-.1, .56, .2), lean=8, twist=16, hipu=-.03, **g), P(hl=(-.04, .6, .24), lean=9, twist=20, hipu=-.05, **g),
                  P(hl=(-.05, .56, .17), lean=0, twist=24, hipu=-.08, **g)]
    A["parry"] = keys(4, [(0, P(hl=(-.24, .5, .06), twist=-20, **g)), (1, P(hl=(-.12, .62, .26), twist=14, lean=10, **g)),
                          (2, P(hl=(.08, .7, .27), twist=34, lean=12, **g)), (3, P(hl=(-.06, .58, .2), twist=16, **g))])
    # --- outras
    c = dict(w=(20., -40.), hr=(.2, .42, .02))
    A["cast"] = keys(5, [(0, P(hl=(-.14, .5, .1), **c)), (1, P(hl=(-.18, .78, .04), lean=-5, twist=-22, **c)), (2, P(hl=(-.16, .86, .06), lean=-8, twist=-24, **c)),
                         (3, P(hl=(-.05, .68, .32), lean=16, twist=22, **c, )), (4, P(hl=(-.07, .62, .27), lean=11, twist=14, **c))])
    A["hurt"] = [P(lean=-12, twist=-14, headp=-15, hr=(.24, .5, -.03), hl=(-.22, .52, .1), **STEP_R), P(lean=-18, twist=-18, headp=-22, hipu=-.06, hr=(.26, .5, -.06), hl=(-.24, .55, .08), **STEP_R),
                 P(lean=20, hipu=-.09, hr=(.2, .36, .08), hl=(-.15, .4, .16), **STEP_L)]
    A["death"] = keys(6, [(0, P(lean=-14, headp=-20, hr=(.24, .55, -.04), hl=(-.24, .55, .04))), (1, P(lean=18, hipu=-.16, hr=(.2, .34, .08), hl=(-.18, .34, .08), fl=(-.08, 0, .1), fr=(.08, 0, -.16))),
                          (2, P(lean=30, hipu=-.27, hr=(.2, .18, .14), hl=(-.18, .18, .14), fr=(.09, 0, -.2), fl=(-.09, 0, -.16))),
                          (5, P(lean=0, spin=86, spinu=.0, gu=.06, hr=(.24, .62, .02), hl=(-.26, .5, .02), w=(60., 30.), fr=(.09, 0, 0), fl=(-.05, 0, 0)))])
    A["drink"] = keys(5, [(0, P(hl=(-.2, .42, .1))), (1, P(hl=(-.1, .7, .16), lean=0, headp=-8)), (2, P(hl=(-.03, .83, .13), lean=-7, headp=-24)),
                          (3, P(hl=(-.03, .85, .13), lean=-9, headp=-28)), (4, P(hl=(-.14, .55, .13)))])
    kneel = P(hipu=-.3, lean=16, headp=14, fr=(.08, 0, -.2), fl=(-.08, 0, .12), hr=(.12, .28, .16), hl=(-.1, .3, .2), w=(35., -8.))
    A["kneel"] = [lerp(P(), kneel, .45), lerp(P(), kneel, .85), kneel]
    return A

ANIMS = build()
LOOPS = {"idle", "walk", "run"}
ORDER = list(ANIMS)

LABELS = ["NOSE", "NECK", "RIGHT SHOULDER", "RIGHT ELBOW", "RIGHT ARM", "LEFT SHOULDER", "LEFT ELBOW", "LEFT ARM",
          "RIGHT HIP", "RIGHT KNEE", "RIGHT LEG", "LEFT HIP", "LEFT KNEE", "LEFT LEG", "RIGHT EYE", "LEFT EYE", "RIGHT EAR", "LEFT EAR"]


def solve(p, b):
    """pose -> juntas 3D em pixels (r,u,f), mais direcoes de arma."""
    J = {}
    hip = v(0, b["hip"] + p["hipu"], p["hipf"])
    ln, tw = rad(p["lean"]), rad(p["twist"])
    def torso(q):  # q em coordenadas de torso (altura absoluta em repouso)
        q = rot_u(q + v(0, p["hipu"], p["hipf"]), tw, v(0, 0, p["hipf"]))
        return rot_r(q, ln, hip)
    J["PELVIS"] = hip
    J["CHEST"] = torso(v(0, b["shoulder"] - .05, 0))
    J["NECK"] = torso(v(0, b["neck"], 0))
    hd = J["NECK"] + rot_r(v(0, b["head"] - b["neck"], .015), rad(p["lean"] * .35 + p["headp"]), v(0, 0, 0))
    J["HEAD"] = hd
    ht = rad(p["twist"] * .35)
    for n, o in (("NOSE", (0, .0, .085)), ("RIGHT EYE", (.035, .035, .075)), ("LEFT EYE", (-.035, .035, .075)),
                 ("RIGHT EAR", (.06, .03, 0)), ("LEFT EAR", (-.06, .03, 0))):
        J[n] = hd + rot_u(v(*o), ht, v(0, 0, 0))
    for s, sg in (("RIGHT", 1), ("LEFT", -1)):
        sh = torso(v(sg * b["shw"], b["shoulder"], 0)); J[s + " SHOULDER"] = sh
        h = p["hr"] if sg > 0 else p["hl"]
        hand = v(h[0], h[1] * (b["shoulder"] / .735) + p["hipu"] * .8, h[2] + p["hipf"])
        J[s + " ELBOW"], J[s + " ARM"] = ik(sh, hand, b["uarm"], b["farm"], v(sg * .6, -.7, -.6))
        hp = hip + rot_u(v(sg * b["hipw"], 0, 0), tw * .3, v(0, 0, 0)); J[s + " HIP"] = hp
        ft = p["fr"] if sg > 0 else p["fl"]
        J[s + " KNEE"], J[s + " LEG"] = ik(hp, v(ft[0], ft[1] + .035, ft[2]), b["thigh"], b["shin"], v(sg * .15, 0, 1))
    W = {"a": sph(*p["w"]), "b": sph(-150, 52) if not p["two"] else sph(*p["w"]), "c": sph(20, 80) if not p["two"] else sph(*p["w"])}
    if p["spin"]:
        piv = v(0, p["spinu"], 0); a = rad(p["spin"])
        for k in J: J[k] = rot_r(J[k], a, piv)
        for k in W: W[k] = rot_r(W[k], a, v(0, 0, 0))
    for k in J: J[k] = (J[k] + v(0, p["gu"], 0)) * b["H"]
    return J, W


def ground(q, d):
    a = rad(YAW[d]); F = (math.cos(a), math.sin(a)); R = (-F[1], F[0])
    return q[0] * R[0] + q[2] * F[0], q[0] * R[1] + q[2] * F[1]

def project(q, d, pitch=PITCH):
    gx, gy = ground(q, d)
    return gx, gy * math.sin(pitch) - q[1] * math.cos(pitch), gy * math.cos(pitch) + q[1] * math.sin(pitch)

def keypoints(p, b, d, cell=CELL, feet=FEET):
    J, _ = solve(p, b); o = []
    for l in LABELS:
        x, y, z = project(J[l], d)
        o.append(dict(label=l, x=round(min(max((feet[0] + x) / cell, 0), 1), 4), y=round(min(max((feet[1] + y) / cell, 0), 1), 4), z_index=int(round(z))))
    return o

def sockets(b):
    """[anim][dir][frame] -> dict compacto lido pelo jogo."""
    out = {}
    for name, fr in ANIMS.items():
        out[name] = []
        for d in range(8):
            row = []
            for p in fr:
                J, W = solve(p, b); tz = project(J["CHEST"], d)[2]
                e = {}
                for k, j in (("r", "RIGHT ARM"), ("l", "LEFT ARM")):
                    x, y, z = project(J[j], d); gx, gy = ground(J[j], d)
                    e[k] = [round(x, 1), round(y, 1), round(gx, 1), round(gy, 1), int(z > tz - 1.5)]
                hx, hy, hz = project(J["HEAD"], d); e["h"] = [round(hx, 1), round(hy, 1)]
                hz = project(J["RIGHT ARM"], d)[2]
                for k, w in W.items():
                    x, y, z = project(w, d, C_PITCH if name in CARRY and not p["two"] else W_PITCH); gx, gy = ground(w, d)
                    fr_ = int(hz + z * 9 > tz)
                    if k == "b" and not p["two"] and name in CARRY: fr_ = int(d in (2, 3, 4, 5))   # apoiada no ombro direito, cai pelas costas
                    e[k] = [round(x, 3), round(y, 3), round(gx, 3), round(gy, 3), fr_]
                e["2"] = int(p["two"] > .5)
                row.append(e)
            out[name].append(row)
    return out
