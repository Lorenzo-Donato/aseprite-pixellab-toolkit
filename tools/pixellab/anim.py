"""Gera as animacoes do corpo no PixelLab a partir das poses do rig. Retomavel: pula o que ja existe em art_src."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../rig"))
from pl import *
from rig import *
from concurrent.futures import ThreadPoolExecutor
# clipes de ate 15 frames (custam quase o mesmo que os curtos)
CLIPS = {"loco": ["idle", "walk"], "run_block": ["run", "block", "parry"], "roll_back": ["roll", "backstep"],
         "light": ["light1", "light2", "light3"], "heavy": ["heavy", "greathv"], "great": ["great1", "great2", "cast"],
         "thrust": ["thrust1", "thrust2", "drink"], "misc": ["hurt", "death", "kneel"]}
LABEL = {"loco": "idle then walk", "run_block": "run then guard", "roll_back": "forward roll dodge", "light": "sword slash combo, empty fists", "heavy": "overhead strike, empty fists",
         "great": "two-handed swing, empty fists", "thrust": "two-handed spear thrust, empty fists", "misc": "stagger, collapse, kneel"}
def frames(clip): return [(a, i) for a in CLIPS[clip] for i in range(len(ANIMS[a]))]

SPECIAL = {"boss": (160, (80, 132), (28, 31)), "caster52": (80, (40, 64), (14, 14))}
def fit(info, off, feet):
    """proporcoes do rig a partir do esqueleto estimado (vista sul)."""
    S = info["size"]["width"]; k = info["skeletons"]["2d_reference"]["keypoints"]; c = math.cos(PITCH)
    U = lambda *n: sum((feet[1] - (k[x]["y"] * S + off[1])) / c for x in n) / len(n)
    X = lambda a, b: abs(k[a]["x"] - k[b]["x"]) * S
    L = lambda a, b: math.hypot(X(a, b), (k[a]["y"] - k[b]["y"]) * S / c)
    H = HUMAN["H"] * (S / 52.0)
    r = dict(HUMAN, H=H, hip=U("LEFT HIP", "RIGHT HIP") / H, shoulder=U("LEFT SHOULDER", "RIGHT SHOULDER") / H, neck=U("NECK") / H, head=U("NOSE", "LEFT EYE") / H,
             shw=X("LEFT SHOULDER", "RIGHT SHOULDER") / 2 / H, hipw=X("LEFT HIP", "RIGHT HIP") / 2 / H)
    r["uarm"] = max((L("LEFT SHOULDER", "LEFT ELBOW") + L("RIGHT SHOULDER", "RIGHT ELBOW")) / 2 / H, .14); r["farm"] = max((L("LEFT ELBOW", "LEFT ARM") + L("RIGHT ELBOW", "RIGHT ARM")) / 2 / H, .14)
    kn = U("LEFT KNEE", "RIGHT KNEE") / H; r["thigh"] = (r["hip"] - kn) * 1.06; r["shin"] = (kn - .035) * 1.06
    return {a: round(b, 4) for a, b in r.items()}

def place(cid, size, d, cell=CELL):
    im = Image.open(f"{RAW}/{cid}/rot_{DIRS[d]}.png"); o = Image.new("RGBA", (cell, cell)); off = off_for(size, cell); o.alpha_composite(im, off); return o, off
def off_for(size, cell=CELL): return ((cell - size) // 2, FEET[1] - 50 - (size - 52) // 2) if cell == CELL else ((cell - size) // 2, (cell - size) // 2)

def run(cid, info, clip, d, desc, body=HUMAN, seed=7):
    out = f"{RAW}/{cid}/{clip}_{d}.png"
    if os.path.exists(out): return
    S = info["size"]["width"]; cell, feet = CELL, FEET
    if cid in SPECIAL:
        cell, feet, off = SPECIAL[cid]; body = fit(info, off, feet)
        im = Image.new("RGBA", (cell, cell)); im.alpha_composite(Image.open(f"{RAW}/{cid}/rot_{DIRS[d]}.png"), off)
    else: im, off = place(cid, S, d)
    sk = info["skeletons"]; ref = sk["2d_reference"] if d == 0 and sk["2d_reference"]["direction"] == "south" else sk["2d_references"][DIRS[d]]
    first = [dict(label=l, x=(ref["keypoints"][l]["x"] * S + off[0]) / cell, y=(ref["keypoints"][l]["y"] * S + off[1]) / cell, z_index=0) for l in LABELS]
    kps = [keypoints(ANIMS[a][i], body, d, cell, feet) for a, i in frames(clip)]
    body_ = dict(description=desc, action=LABEL[clip], direction=DIRS[d], view="low top-down", first_frame=b64(im), first_frame_keypoints=first, keypoints=kps, seed=seed)
    for t in range(3):
        try:
            r = call("POST", "/animate-with-skeleton-v3", body_); j = r["background_job_id"]; res = wait(j)["last_response"]; break
        except Exception as e:
            if t == 2: print("FALHOU", cid, clip, d, str(e)[:300], flush=True); return
            time.sleep(15); body_["seed"] = seed + t + 1
    ims = [unb64(x) for x in res["images"]]; sh = Image.new("RGBA", (cell * len(ims), cell))
    for i, x in enumerate(ims): sh.paste(x, (i * cell, 0))
    sh.save(out); log(id=f"{cid}/{clip}/{DIRS[d]}", kind="skeleton-v3", prompt=desc + " | " + LABEL[clip], job=j, frames=len(ims)); print("ok", cid, clip, d, flush=True)
