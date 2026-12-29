"""Run with python -m unittest tools.art_toolkit.test_archery."""
import json
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from .archery import KEYS, K, pose, skeleton

ROOT = Path(__file__).resolve().parents[2]


class TestArchery(unittest.TestCase):
    def test_kinematics(self):
        joints = [skeleton(key) for key in KEYS]
        for name in ("CHEST", "LEFT SHOULDER", "RIGHT SHOULDER", "LEFT ELBOW", "RIGHT ELBOW"):
            self.assertGreater(len({tuple(j[name].round(1)) for j in joints}), 6)
        for j in joints:
            for side in ("LEFT ", "RIGHT "):
                for a,b,k in [("SHOULDER","ELBOW","uarm"), ("ELBOW","ARM","farm")]:
                    self.assertAlmostEqual(np.linalg.norm(j[side+a]-j[side+b]), K.HUMAN[k]*K.HUMAN["H"])
        self.assertGreater(joints[6]["LEFT ARM"][2] - joints[6]["RIGHT ARM"][2], 18)
        self.assertLess(joints[8]["RIGHT ARM"][2], joints[6]["RIGHT ARM"][2])

    @unittest.skipUnless((ROOT / "project.godot").is_file(), "Requires Alikhann project and art")
    def test_sockets(self):
        rows=json.loads((ROOT/"data/archery.json").read_text())["sockets"]
        self.assertEqual(len(rows), 8)
        for d,row in enumerate(rows):
            self.assertEqual(len(row),12)
            for i,key in enumerate(KEYS):
                _, expected = pose(key,d)
                for field in ("l","r","pull"):
                    self.assertEqual(row[i][field],expected[field])

    @unittest.skipUnless((ROOT / "project.godot").is_file(), "Requires Alikhann project and art")
    def test_every_layer(self):
        for src in (ROOT/"assets/characters").glob("*/*_2m.png"):
            path=ROOT/"assets/archery"/src.parent.name/src.name.replace("_2m.png",".png")
            with Image.open(path) as im:
                self.assertEqual(im.size,(960,640),path)
                if not path.stem.startswith("skin"):
                    continue
                cells=np.array(im)[:,:,3].reshape(8,80,12,80)
                self.assertTrue(np.all(cells.sum(axis=(1,3))>0),path)
                self.assertTrue(np.all(cells[:,49:,:,:]==cells[:,49:,:1,:]),path)
