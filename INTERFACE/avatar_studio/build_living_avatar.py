"""Build the fictional DOTS living rig (glTF 2.0, standard library only).

A procedural, photo-textured 3D prototype, not a photogrammetry scan.
Rigid articulated pivots + facial morph targets, no external model services.
"""
from __future__ import annotations

import argparse
import json
import math
import struct
from pathlib import Path

from build_avatar_glb import _make_sphere_patch, _make_cylinder, _make_cone, _pack_floats, _pack_u16, _pad4


def build(texture: Path, output: Path) -> None:
    binary = bytearray()
    views = []
    accessors = []
    meshes = []
    nodes = []
    materials = []

    def view(raw, target=None):
        start = len(binary)
        binary.extend(_pad4(raw))
        entry = {"buffer": 0, "byteOffset": start, "byteLength": len(raw)}
        if target is not None:
            entry["target"] = target
        views.append(entry)
        return len(views) - 1

    def vec(values, width):
        entry = {"bufferView": view(_pack_floats(values), 34962), "componentType": 5126,
                 "count": len(values) // width, "type": f"VEC{width}"}
        if width == 3:
            entry["min"] = [min(values[i::3]) for i in range(3)]
            entry["max"] = [max(values[i::3]) for i in range(3)]
        accessors.append(entry)
        return len(accessors) - 1

    def idx(values):
        accessors.append({"bufferView": view(_pack_u16(values), 34963), "componentType": 5123,
                          "count": len(values), "type": "SCALAR"})
        return len(accessors) - 1

    def material(name, rgba, roughness=.85, textured=False):
        pbr = {"metallicFactor": 0, "roughnessFactor": roughness, "baseColorFactor": rgba}
        if textured:
            pbr["baseColorTexture"] = {"index": 0}
        materials.append({"name": name, "pbrMetallicRoughness": pbr, "doubleSided": True})
        return len(materials) - 1

    face = material("PortraitFace", [1, 1, 1, 1], .92, True)
    skin = material("Skin", [.64, .39, .27, 1], .93)
    cloth = material("AoBaBa", [.43, .24, .45, 1], .74)
    hair = material("Hair", [.028, .016, .013, 1], .81)
    trousers = material("BlackSilk", [.023, .024, .032, 1], .91)
    shoe = material("Shoes", [.018, .013, .02, 1], .64)
    gold = material("Button", [.67, .42, .29, 1], .55)
    lip = material("LipShadow", [.14, .036, .039, 1], .95)
    straw = material("Straw", [.78, .56, .26, 1], .88)
    ribbon = material("Sash", [.22, .1, .29, 1], .8)
    flower = material("LotusPink", [.88, .46, .5, 1], .8)
    leaf = material("LotusLeaf", [.17, .35, .22, 1], .9)

    def pivot(name, xyz=(0, 0, 0), parent=None):
        node = {"name": name, "translation": list(xyz), "children": []}
        nodes.append(node)
        n = len(nodes) - 1
        if parent is not None:
            nodes[parent]["children"].append(n)
        return n

    def shape(name, geom, mat, parent, targets=None, translation=(0, 0, 0)):
        p, n, uv, inds = geom
        primitive = {"attributes": {"POSITION": vec(p, 3), "NORMAL": vec(n, 3),
                                     "TEXCOORD_0": vec(uv, 2)},
                     "indices": idx(inds), "material": mat}
        mesh = {"name": name, "primitives": [primitive]}
        if targets:
            primitive["targets"] = [{"POSITION": vec(v, 3)} for v in targets.values()]
            mesh["extras"] = {"targetNames": list(targets)}
            mesh["weights"] = [0] * len(targets)
        meshes.append(mesh)
        nd = pivot(name, translation, parent)
        nodes[nd]["mesh"] = len(meshes) - 1
        return nd

    def ellipsoid(name, center, radii, mat, parent, segs=(20, 15), translation=(0, 0, 0)):
        x,y,z = center
        rx,ry,rz = radii
        return shape(name, _make_sphere_patch(cx=x, cy=y, cz=z, rx=rx, ry=ry, rz=rz,
                     theta_min=-math.pi, theta_max=math.pi, phi_min=.001, phi_max=math.pi-.001,
                     u_min=0, u_max=1, v_min=0, v_max=1, segs_u=segs[0], segs_v=segs[1]),
                     mat, parent, translation=translation)

    def cylinder(name, p0, p1, r0, r1, mat, parent):
        return shape(name, _make_cylinder(p0=p0, p1=p1, r0=r0, r1=r1, segs=20), mat, parent)

    def garment(name, rings, mat, parent, count=32):
        # Elliptic sections with smooth taper. Each ring has (y,rx,rz).
        p,n,uv,inds = [],[],[],[]
        for j,(y,rx,rz) in enumerate(rings):
            for i in range(count+1):
                a=i/count*2*math.pi
                x,z=math.sin(a),math.cos(a)
                p.extend((x*rx,y,z*rz))
                nx,nz=x/rx,z/rz
                length=math.hypot(nx,nz)
                n.extend((nx/length,0,nz/length))
                uv.extend((i/count,j/(len(rings)-1)))
        for j in range(len(rings)-1):
            for i in range(count):
                a=j*(count+1)+i;b=a+1;c=a+count+1;d=c+1
                inds.extend((a,b,c,b,d,c))
        return shape(name,(p,n,uv,inds),mat,parent)

    root = pivot("DOTS_Living_Rig")
    chest = pivot("ChestPivot", (0, .93, 0), root)
    garment("Tunic", [(-.225,.178,.116),(-.17,.175,.113),(.01,.137,.093),
                      (.16,.146,.108),(.26,.164,.108),(.33,.191,.088),(.37,.14,.072),
                      (.39,.067,.064)], cloth, chest)
    ellipsoid("Collar", (0,.371,0), (.067,.033,.059), ribbon,chest)
    for j in range(6):
        ellipsoid("Button"+str(j), (0,.31-j*.073,.112),(.008,.008,.004),gold,chest,segs=(10,8))
    # A small raised lotus motif on the right side of purple áo bà ba.
    for j in range(5):
        a=(j-2)*.52
        ellipsoid("LotusPetal"+str(j),(.088+math.sin(a)*.019,.19+math.cos(a)*.012,.103),
                  (.012,.02,.004),flower,chest,segs=(12,10))
    cylinder("LotusStem",(.088,.19,.106),(.09,.10,.107),.0025,.0025,leaf,chest)
    ellipsoid("LotusLeaf",(.109,.14,.105),(.021,.008,.004),leaf,chest,segs=(12,8))

    # Joint-local anatomy: shoulder -> forearm -> hand, each a real pivot.
    for side, sign in (("L", -1), ("R", 1)):
        shoulder=pivot("Shoulder_"+side,(sign*.177,.32,0),chest)
        ellipsoid("ShoulderCap_"+side,(sign*0.003,-.026,0),(.055,.071,.058),cloth,shoulder)
        cylinder("UpperSleeve_"+side,(0,-.018,0),(sign*.05,-.257,.004),.055,.044,cloth,shoulder)
        elbow=pivot("Elbow_"+side,(sign*.05,-.257,.004),shoulder)
        ellipsoid("ElbowCap_"+side,(0,0,0),(.044,.046,.044),cloth,elbow)
        cylinder("LowerSleeve_"+side,(0,0,0),(sign*.026,-.232,.018),.044,.034,cloth,elbow)
        wrist=pivot("Wrist_"+side,(sign*.026,-.232,.018),elbow)
        ellipsoid("Hand_"+side,(0,-.044,.004),(.029,.052,.022),skin,wrist)
        for f in range(4):
            x=sign*(.018-f*.012)
            ellipsoid("Finger_"+side+str(f),(x,-.089+abs(f-1.5)*.005,.011),
                      (.007,.025,.008),skin,wrist,segs=(10,8))
        ellipsoid("Thumb_"+side,(-sign*.034,-.036,.012),(.011,.025,.013),skin,wrist,segs=(10,8))

    hip = pivot("Hip",(0,.76,0),root)
    ellipsoid("Hips",(0,.012,0),(.163,.13,.104),trousers,hip)
    for side,sign in (("L",-1),("R",1)):
        leg = pivot("Leg_"+side,(sign*.084,-.025,0),hip)
        garment("Trouser_"+side,[(-.68,.073,.074),(-.51,.077,.077),(-.35,.071,.075),
                                (-.16,.077,.08),(0,.088,.091)],trousers,leg)
        ellipsoid("Shoe_"+side,(0,-.707,.037),(.077,.028,.125),shoe,leg)

    cylinder("Neck",(0,1.27,0),(0,1.39,0),.055,.046,skin,root)
    head=pivot("HeadPivot",(0,1.35,0),root)
    # Real front face surface, photograph used as an embedded texture not a billboard.
    # Reference coordinate landmarks from the fictional portrait: eyes v=.32, lips=.48.
    p,n,uv,tri = _make_sphere_patch(cx=0,cy=.15,cz=0,rx=.108,ry=.155,rz=.108,
        theta_min=-math.pi*.50,theta_max=math.pi*.50,phi_min=0.05,phi_max=math.pi-.05,
        u_min=0,u_max=1,v_min=0,v_max=1,segs_u=52,segs_v=42)
    # Front projection instead of a cylindrical UV that distorts the eyes.
    uv = []
    for i in range(0,len(p),3):
        x,y,z=p[i:i+3]
        # Slight cheek and nose relief; the image remains recognisable front-on.
        z += .019*math.exp(-(x/.021)**2-((y-.139)/.036)**2)
        p[i+2]=z
        uv.extend((.516+x/.108*.161,.362-(y-.15)/.155*.236))

    targets={"blinkLeft": [], "blinkRight": [], "jawOpen": [], "smile": []}
    for i in range(0,len(p),3):
        x,y,z=p[i:i+3]
        # Continuous local deformations in actual mesh vertices; all unaffected
        # vertices get zero delta. Photo will stretch: not a scan-based eyelid.
        for key, ex in (("blinkLeft",.049),("blinkRight",-.049)):
            w=math.exp(-((x-ex)/.029)**2-((y-.177)/.018)**2)
            targets[key].extend((0,-(y-.177)*.94*w, .001*w))
        lower=math.exp(-(x/.052)**2-((y-.067)/.054)**2)
        targets["jawOpen"].extend((0,-.029*lower,.004*lower))
        w=math.exp(-((abs(x)-.038)/.017)**2-((y-.071)/.025)**2)
        targets["smile"].extend((math.copysign(.004,x)*w,.009*w,.002*w))
    shape("Face", (p,n,uv,tri),face,head,targets)
    # Eyelid patches conceal the textured iris during blink. Each is a small
    # curved mesh with skin-colour photo UVs sampled from the cheek, not an eye decal.
    for side, sign in (("L",-1),("R",1)):
        ex, ey = sign*.049, .177
        lid = pivot("LidPivot_"+side, (ex,ey,0),head)
        lp,ln,lu,li=[],[],[],[]
        segments=30
        for row in range(3):
            for k in range(segments+1):
                a=2*math.pi*k/segments; r=row/2
                dx,dy=.035*r*math.cos(a),.012*r*math.sin(a)
                x,y=ex+dx,ey+dy
                z=.108*math.sqrt(max(.01,1-(x/.108)**2-((y-.15)/.155)**2))
                z+=.019*math.exp(-(x/.021)**2-((y-.139)/.036)**2)
                lp.extend((dx,dy,z+.0045)); ln.extend((0,0,1))
                lu.extend((.516+sign*.094+dx*.14,.385+dy*.3))
        for row in range(2):
            for k in range(segments):
                a=row*(segments+1)+k;b=a+1;c=a+segments+1;d=c+1
                li.extend((a,b,c,b,d,c))
        shape("ClosedLid_"+side,(lp,ln,lu,li),face,lid)
        # Narrow matching curved lash line at the eyelid seam.
        for k in range(6):
            x= -.027 + k*.01; y= -.003 + .002*(1-abs(x)/.03)
            z=.108*math.sqrt(max(.01,1-((ex+x)/.108)**2-((ey+y-.15)/.155)**2))+.0063
            ellipsoid("Lash_"+side+str(k),(x,y,z),(.006,.0014,.0013),hair,lid,segs=(8,6))
    ellipsoid("HeadBack",(0,.15,-.014),(.106,.156,.105),skin,head)
    for side,sign in (("L",-1),("R",1)):
        ellipsoid("Ear_"+side,(sign*.107,.142,-.006),(.016,.035,.019),skin,head)
    # Back and side hair with a swept long drape. Side locks curve down to shoulders.
    hair_cap = _make_sphere_patch(cx=0,cy=.16,cz=-.014,rx=.119,ry=.168,rz=.123,
        theta_min=math.pi*.46,theta_max=math.pi*1.54,phi_min=.02,phi_max=math.pi*.93,
        u_min=0,u_max=1,v_min=0,v_max=1,segs_u=40,segs_v=28)
    shape("HairBackCap",hair_cap,hair,head)
    crown = _make_sphere_patch(cx=0,cy=.159,cz=-.012,rx=.119,ry=.169,rz=.122,
        theta_min=-math.pi,theta_max=math.pi,phi_min=.006,phi_max=math.pi*.35,
        u_min=0,u_max=1,v_min=0,v_max=1,segs_u=42,segs_v=23)
    shape("HairCrown",crown,hair,head)
    ellipsoid("HairDrape",(0,-.012,-.105),(.107,.23,.059),hair,head)
    ellipsoid("HairDrapeLeft",(-.053,-.021,-.114),(.053,.213,.054),hair,head)
    ellipsoid("HairDrapeRight",(.054,-.004,-.117),(.052,.202,.054),hair,head)
    ellipsoid("HairLockL",(-.100,.043,.009),(.025,.154,.041),hair,head)
    ellipsoid("HairLockR",(.104,.071,.001),(.020,.138,.037),hair,head)
    # Thin elliptical oral opening, controlled only while jaw morph is active.
    mouth=pivot("MouthInnerPivot",(0,.069,.104),head)
    ellipsoid("MouthInner",(0,0,0),(.028,.011,.002),lip,mouth,segs=(20,12))
    hat=pivot("HatPivot",(0,.32,-.005),head)
    shape("NonLa",_make_cone(cx=0,cy_base=0,cz=0,radius=.24,height=.14,tilt_x=.05,segs=48),straw,hat)

    image_view=view(texture.read_bytes())
    for node in nodes:
        if not node["children"]:
            del node["children"]
    gltf={"asset":{"version":"2.0","generator":"HAI DAT DOTS procedural living-avatar prototype",
                    "extras":{"identity":"Fictional AI-generated portrait, not a real person scan"}},
          "scene":0,"scenes":[{"nodes":[root]}],"nodes":nodes,"meshes":meshes,
          "materials":materials,"textures":[{"source":0}],"images":[{"bufferView":image_view,"mimeType":"image/jpeg"}],
          "accessors":accessors,"bufferViews":views,"buffers":[{"byteLength":len(binary)}]}
    j=_pad4(json.dumps(gltf,ensure_ascii=False,separators=(",",":")).encode(),b" ")
    blob=struct.pack("<4sII",b"glTF",2,12+8+len(j)+8+len(binary))+struct.pack("<I4s",len(j),b"JSON")+j
    blob+=struct.pack("<I4s",len(binary),b"BIN\x00")+binary
    output.write_bytes(blob)
    print(f"Built {output}: {len(nodes)} nodes, {len(meshes)} meshes, 4 facial targets, {len(blob)} bytes")


if __name__ == "__main__":
    base=Path(__file__).resolve().parent/"models"
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--texture",type=Path,default=base/"living_face.jpg")
    parser.add_argument("--output",type=Path,default=base/"living_avatar.glb")
    args=parser.parse_args()
    build(args.texture,args.output)
