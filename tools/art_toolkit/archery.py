"""Bake the archery rig into independent pixel-art clothing and body layers.

Run python -m tools.art_toolkit archery from the project with Pillow and NumPy.
Uses the neutral skin and guard atlases as texture and planted-foot references.
Axes follow tools/rig/rig.py. Frame 6 anchors at the cheek, frame 7 releases.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from tools.rig import rig as K

# Torso yaw, lean, left shoulder lift, right shoulder lift, left and right hand,
# string tension. Keys are authored in body heights, not screen coordinates.
KEYS = [
    (14, 6, 0, 0, (-.12,.56,.24), (.085,.55,.18), 0),
    (21, 5, .005, 0, (-.12,.61,.31), (.065,.60,.23), .08),
    (29, 4, .012, .002, (-.115,.66,.36), (.05,.65,.23), .21),
    (40, 3, .018, .008, (-.135,.70,.405), (.035,.695,.19), .42),
    (51, 2, .02, .018, (-.146,.725,.43), (.022,.73,.145), .64),
    (59, 1, .016, .023, (-.151,.745,.446), (.035,.75,.088), .84),
    (65, 0, .012, .028, (-.155,.75,.46), (.047,.762,.026), 1),
    (67, -1, .014, .035, (-.156,.755,.46), (.085,.762,-.04), -1),
    (63, -2, .006, .027, (-.154,.735,.44), (.14,.74,-.075), -1),
    (49, 0, 0, .014, (-.12,.675,.39), (.155,.67,-.015), -1),
    (30, 3, 0, .008, (-.115,.61,.31), (.115,.61,.09), -1),
    (16, 6, 0, 0, (-.12,.565,.245), (.09,.55,.175), -1),
]
SIZE = 80
INK = (24, 16, 30, 255)


def skeleton(key):
    twist, lean, left, right, hl, hr, _ = key
    b = K.HUMAN
    joints, _ = K.solve(K.P(twist=twist, lean=lean, hl=hl, hr=hr), b)
    for side, hand, lift, pole in [
        ("LEFT", hl, left, (-.8, -.64, -.1)),
        ("RIGHT", hr, right, (1, -.58 + .55 * right / .035, -1)),
    ]:
        shoulder = joints[side + " SHOULDER"] / b["H"] + K.v(0, lift, 0)
        goal = K.v(hand[0], hand[1] * b["shoulder"] / .735, hand[2])
        elbow, wrist = K.ik(shoulder, goal, b["uarm"], b["farm"], K.v(*pole))
        for part, xyz in [("SHOULDER", shoulder), ("ELBOW", elbow), ("ARM", wrist)]:
            joints[side + " " + part] = xyz * b["H"]
    return joints


def pose(key, d):
    joints = skeleton(key)
    xyz = {n: np.array(K.project(v, d)) for n, v in joints.items()}
    sockets = {}
    for side, name in (("l","LEFT ARM"), ("r","RIGHT ARM")):
        x, y, z = xyz[name]
        sockets[side] = [round(x, 1), round(y, 1), *np.round(K.ground(joints[name], d), 1),
                         int(z > xyz["CHEST"][2] - 1.5)]
    f = K.ground(K.v(0, 0, 1), d)
    axis = [round(f[0],3), round(f[1]*.72,3), *np.round(f,3), sockets["l"][4]]
    sockets.update(a=axis, b=axis, c=axis, h=np.round(xyz["HEAD"][:2],1).tolist(),
                   pull=key[-1], **{"2": 1})
    return xyz, sockets


def maps(key, d, skull=None):
    """Inverse skinning on an integer grid. Resolve overlap by projected depth.

    skull is the idle head silhouette of one species: ears and snouts are wider than a human
    head, and an arm raised behind it stays visible above the crown.
    """
    j, sockets = pose(key, d)
    y, x = np.mgrid[:SIZE, :SIZE]
    u = x.copy()
    v = y + d*SIZE
    depth = np.full(x.shape, -1000.)
    # 0 clear, 1 guard legs, 2 idle samples, 3 arm perimeter, 4 arm interior
    layer = np.where(y >= 42, 1, 0)
    chest = j["CHEST"]
    sh = (j["LEFT SHOULDER"] + j["RIGHT SHOULDER"]) * .5
    facing = K.project(K.sph(key[0], 0), d)[2]
    back = 4 if facing < -.01 else 0
    width = np.clip(abs(j["LEFT SHOULDER"][0]-j["RIGHT SHOULDER"][0]) / 2, 4.2, 6.0)
    t = np.clip((42-y)/14., 0., 1.)
    cx = 40 + chest[0]*t
    half = (1-t)*4.7 + t*width
    top = int(round(64+sh[1]))-2
    mask = (abs(x-cx) <= half) & (y >= top) & (y < 43)
    u[mask] = np.rint(40+(x-cx)*4.6/half)[mask]
    v[mask] = (np.rint(26+(y-top)*16/(42-top))+back*SIZE)[mask]
    layer[mask] = 2
    depth[mask] = chest[2]+2.4
    # Each limb is two rigid segments, joined by a round elbow and a hand.
    for side in ("LEFT", "RIGHT"):
        anchors = [j[side+" "+name]+[40,64,0] for name in ("SHOULDER","ELBOW","ARM")]
        for i, (a,b) in enumerate(zip(anchors,anchors[1:])):
            dx,dy,dz = b-a
            length = max(.01,np.hypot(dx,dy))
            t = np.clip(((x-a[0])*dx+(y-a[1])*dy)/length**2,0,1)
            r = np.hypot(x-a[0]-t*dx, y-a[1]-t*dy)
            radius = 2.85-t*.7 if i==0 else 2.15-.35*t+.55*(t>.92)
            z = a[2]+t*dz + 1.4 - .7*r
            mask = (r<=radius) & (z>=depth)
            row = np.rint((27 if i==0 else 36)+t*8).astype(int)
            center = np.interp(row,[27,30,32,35,38,41,44],[33,33,32,31,30,30,30])
            cross = ((x-a[0])*dy-(y-a[1])*dx)/length
            col = np.rint(center+np.clip(cross,-1.2,1.2))
            u[mask],v[mask] = col[mask],row[mask]
            depth[mask] = z[mask]
            layer[mask] = np.where(r>radius-.77,3,4)[mask]
    # The head faces the target independently of the rotating ribcage.
    dx,dy = np.rint(j["HEAD"][:2]-K.project(K.solve(K.P(),K.HUMAN)[0]["HEAD"],d)[:2]).astype(int)
    if skull is None:
        head = (abs(x-40-dx)<=5) & (y-dy<=25) & (y-dy>=6)
    else:
        head = np.roll(skull, (dy,dx), (0,1))
    head &= (depth < j["HEAD"][2]+2) | (layer < 3)
    # Leave the lifted bow arm visible beside the face, including rear diagonals.
    head &= ~((layer >= 3) & (abs(x-40-dx)>(3 if skull is None else 4)))
    neck = (y>=25) & (y<=top) & (abs(x-40-dx)<=2) & (layer==0)
    layer[neck]=2
    v[neck]=26+back*SIZE
    u[neck]=x[neck]-dx
    layer[head] = 2
    u[head],v[head] = x[head]-dx,y[head]-dy+d*SIZE
    sockets["offset"] = [int(dx),int(dy)]
    return layer,u,v,sockets


def _atlas(skin: Path, keys):
    """Sampling maps for one species. Clothes use the head of the body they were cut for."""
    with Image.open(skin) as f:
        idle = np.array(f.crop((0,0,SIZE,8*SIZE)).convert("RGBA"))[:,:,3] > 0
    skulls = idle.reshape(8,SIZE,SIZE).copy()
    skulls[:,26:] = False
    grid = [[maps(k,d,skulls[d]) for k in keys] for d in range(8)]
    parts, u, v = (np.block([[entry[i] for entry in row] for row in grid]) for i in range(3))
    legs = parts==1
    y,x = np.mgrid[:parts.shape[0],:parts.shape[1]]
    # Trim stray old hand pixels at the seam between waist and planted legs.
    seam = legs & (y%SIZE<46) & (abs(x%SIZE-40)>6)
    return parts, u, v, legs, seam, y, x


def bake(root: Path, keys=KEYS, name="archery", extra=None, out=None):
    """Bake one rig animation for every body and clothing layer. The sockets go to data/<name>.json."""
    chars = root/"assets/characters"
    out = out or root/"assets"/name
    data = {"sockets":[[pose(k,d)[1] for k in keys] for d in range(8)]}
    for d in range(8):
        for i,k in enumerate(keys):
            data["sockets"][d][i]["offset"] = maps(k,d)[3]["offset"]
    data |= extra or {}
    (root/f"data/{name}.json").write_text(json.dumps(data,separators=(",",":"))+"\n",encoding="utf8",newline="\n")
    atlas = {}
    count = 0
    for file in sorted(chars.glob("*/*_2m.png")):
        base = file.with_name(file.name.replace("_2m.png",".png"))
        folder = file.parent.name
        if folder not in atlas:
            atlas[folder] = _atlas(file.parent/"skin1.png", keys)
        parts, u, v, legs, seam, y, x = atlas[folder]
        target = out/base.relative_to(chars)
        target.parent.mkdir(exist_ok=True,parents=True)
        with Image.open(file) as f:
            guard = np.array(f.crop((0,0,80,640)).convert("RGBA"))
        with Image.open(base) as f:
            idle = np.array(f.crop((0,0,80,640)).convert("RGBA"))
        tex = idle[v,u].copy()
        tex[legs] = guard[y[legs],x[legs]%80]
        tex[(parts==0) | seam]=0
        if base.stem.startswith("tail"):
            tex = guard[y,x%80]
        elif base.stem.startswith("skin") or base.stem.endswith("_full"):
            tex[parts==3] = INK
            # Thin perimeter in the same ink as the existing equipment.
            border = (parts==2) & (tex[:,:,3]>0) & (y%80>=26)
            opaque = (parts>0) & ~seam
            tex[border & ~(np.roll(opaque,1,1)&np.roll(opaque,-1,1))] = INK
            holes = (parts==4) & (tex[:,:,3]==0)
            tex[holes] = idle[v[holes],u[holes]+1]
            tex[(parts==4) & (tex[:,:,3]==0)] = INK
        else:
            tex[parts==3]=0
        Image.fromarray(tex).save(target)
        count += 1
    return count



def joint_guide(path: Path):
    """Keep the projected skeleton in the editor, outside the game package."""
    names = ["PELVIS", "CHEST", "LEFT SHOULDER", "LEFT ELBOW", "LEFT ARM",
             "RIGHT SHOULDER", "RIGHT ELBOW", "RIGHT ARM", "HEAD"]
    points = []
    for d in range(8):
        for key in KEYS:
            j, _ = pose(key,d)
            points.append([np.rint(j[n][:2]+K.FEET).astype(int).tolist() for n in names])
    path.write_text(json.dumps(points), encoding="utf8")


def aseprite_preview(root: Path, dest: Path):
    import subprocess
    import tempfile
    from .aseprite_cli import find_aseprite

    exe = find_aseprite()
    if not exe:
        raise FileNotFoundError("Aseprite")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)/"joints.json"
        joint_guide(path)
        script = Path(__file__).with_name("archery_preview.lua")
        subprocess.run([exe, "-b", "--script-param", f"root={root.as_posix()}",
                        "--script-param", f"joints={path.as_posix()}",
                        "--script-param", f"dest={dest.resolve().as_posix()}",
                        "--script", str(script)], check=True, cwd=root)
    if not dest.is_file():
        raise RuntimeError("No Aseprite document produced")
