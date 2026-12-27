"""Deterministic, structural checks of the built-in procedural avatar GLB."""
import importlib.util
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]/"INTERFACE"/"avatar_studio"


def decode(b):
    magic, version, total = struct.unpack_from("<4sII", b)
    assert (magic, version, total) == (b"glTF", 2, len(b))
    size, tag = struct.unpack_from("<I4s", b, 12)
    assert tag == b"JSON"
    document = json.loads(b[20:20+size])
    offset = 20+size
    n, tag = struct.unpack_from("<I4s", b, offset)
    assert tag == b"BIN\x00"
    binary = b[offset+8:offset+8+n]
    assert len(binary) == n and offset+8+n == len(b)
    return document, binary


class LivingAsset(unittest.TestCase):
    def setUp(self):
        self.blob = (STUDIO/"models"/"living_avatar.glb").read_bytes()
        self.g, self.data = decode(self.blob)

    def test_reproducible_and_embedded_portrait(self):
        with tempfile.TemporaryDirectory() as tmp:
            result=Path(tmp)/"rebuild.glb"
            subprocess.run([sys.executable,str(STUDIO/"build_living_avatar.py"),"--output",str(result)],
                           check=True, capture_output=True)
            self.assertEqual(result.read_bytes(),self.blob)
        view=self.g["bufferViews"][self.g["images"][0]["bufferView"]]
        raw=self.data[view["byteOffset"]:view["byteOffset"]+view["byteLength"]]
        self.assertEqual(raw,(STUDIO/"models"/"living_face.jpg").read_bytes())

    def test_accessors_and_index_bounds(self):
        views=self.g["bufferViews"]
        for view in views:
            self.assertGreaterEqual(view["byteOffset"],0)
            self.assertLessEqual(view["byteOffset"]+view["byteLength"],len(self.data))
        for accessor in self.g["accessors"]:
            width={"SCALAR":1,"VEC2":2,"VEC3":3}[accessor["type"]]
            byte_size={5123:2,5126:4}[accessor["componentType"]]
            view=views[accessor["bufferView"]]
            self.assertLessEqual(accessor["count"]*width*byte_size,view["byteLength"])
        for mesh in self.g["meshes"]:
            for primitive in mesh["primitives"]:
                positions=self.g["accessors"][primitive["attributes"]["POSITION"]]
                indices=self.g["accessors"][primitive["indices"]]
                view=views[indices["bufferView"]]
                vals=struct.unpack_from("<"+"H"*indices["count"],self.data,view["byteOffset"])
                self.assertLess(max(vals),positions["count"])

    def test_morphs_contain_real_displacements(self):
        mesh=next(m for m in self.g["meshes"] if m["name"]=="Face")
        self.assertEqual(mesh["extras"]["targetNames"],["blinkLeft","blinkRight","jawOpen","smile"])
        primitive=mesh["primitives"][0]
        count=self.g["accessors"][primitive["attributes"]["POSITION"]]["count"]
        for target in primitive["targets"]:
            accessor=self.g["accessors"][target["POSITION"]]
            self.assertEqual(accessor["count"],count)
            view=self.g["bufferViews"][accessor["bufferView"]]
            values=struct.unpack_from("<"+"f"*count*3,self.data,view["byteOffset"])
            self.assertGreater(max(map(abs,values)),0.0001)

    def test_articulated_nodes(self):
        nodes=self.g["nodes"]
        by_name={n["name"]:n for n in nodes}
        def child(parent,name):
            return any(nodes[i]["name"]==name for i in by_name[parent]["children"])
        self.assertTrue(child("DOTS_Living_Rig","HeadPivot"))
        self.assertTrue(child("DOTS_Living_Rig","ChestPivot"))
        self.assertTrue(child("ChestPivot","Shoulder_R"))
        self.assertTrue(child("Shoulder_R","Elbow_R"))
        self.assertTrue(child("Elbow_R","Wrist_R"))
        for name in ("Face","HairDrape","MouthInnerPivot","HatPivot"):
            self.assertTrue(child("HeadPivot",name))


if __name__=="__main__":
    unittest.main()
