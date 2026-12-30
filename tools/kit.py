"""What build_models.py and build_nature.py share: a small modelling kit on top of Blender."""
import bpy, bmesh, json, math, os, random
from mathutils import Matrix, Vector as V, noise

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(os.path.dirname(HERE), "assets", "models"); os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
MATS = {}
for name in ("body", "core"): MATS[name] = bpy.data.materials.new(name)
points, shelf = {}, 0.0
STONE, WOOD, MOSS, SNOW, ROPE = (.40, .37, .39), (.30, .18, .12), (.20, .30, .09), (.88, .92, 1.0), (.62, .48, .28)
rot = lambda ax, deg: Matrix.Rotation(math.radians(deg), 4, ax)
at = lambda x, y, z: Matrix.Translation((x, y, z))


class Model:
    def __init__(self, name, seed=1):
        self.name, self.bm, self.R = name, bmesh.new(), random.Random(seed)
        self.col = self.bm.verts.layers.float_color.new("Col"); self.dist = self.bm.verts.layers.float.new("dist"); self.hold = self.bm.verts.layers.int.new("hold")

    def paint(self, verts, colour, core=False, vary=.10, hold=False, dist=0.0):
        k = 1 + self.R.uniform(-vary, vary)
        for v in verts: v[self.col] = (*[c * k * (1 + self.R.uniform(-vary, vary) * .4) for c in colour], 1); v[self.hold] = int(hold or core); v[self.dist] = dist
        if core:
            for f in {f for v in verts for f in v.link_faces}: f.material_index = 1
        return verts

    def box(self, m, size, colour, bevel=.0, rough=.0, **kw):
        g = bmesh.ops.create_cube(self.bm, size=1, matrix=m @ Matrix.Diagonal((*size, 1)))["verts"]
        if bevel: g = list({v for f in bmesh.ops.bevel(self.bm, geom=list({e for v in g for e in v.link_edges}), offset=bevel, segments=1, affect="EDGES")["faces"] for v in f.verts})
        for v in g: v.co += V([self.R.uniform(-rough, rough) for _ in range(3)])
        return self.paint(g, colour, **kw)

    def cone(self, m, r0, r1, h, sides, colour, rough=.0, **kw):
        g = bmesh.ops.create_cone(self.bm, cap_ends=True, segments=sides, radius1=r0, radius2=max(r1, .0005), depth=h, matrix=m @ at(0, 0, h / 2))["verts"]
        for v in g: v.co += V([self.R.uniform(-rough, rough) for _ in range(3)])
        return self.paint(g, colour, **kw)

    def ball(self, m, size, colour, sub=1, **kw): return self.paint(bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=1, matrix=m @ Matrix.Diagonal((*size, 1)))["verts"], colour, **kw)

    def tube(self, pts, radii, sides, colour, dists=None, **kw):
        pts = [V(p) for p in pts]; n = len(pts); rings, ref = [], V((.31, .93, .2)); radii = radii if hasattr(radii, "__len__") else [radii] * n
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized(); s = t.cross(ref).normalized(); u = t.cross(s)
            ring = [self.bm.verts.new(p + (s * math.cos(a) + u * math.sin(a)) * radii[i]) for a in (j / sides * 2 * math.pi for j in range(sides))]
            self.paint(ring, colour, dist=dists[i] if dists else 0.0, **kw); rings.append(ring)
        for a, b in zip(rings, rings[1:]):
            for j in range(sides): self.bm.faces.new((a[j], b[j], b[(j + 1) % sides], a[(j + 1) % sides]))
        self.bm.faces.new(rings[0]); self.bm.faces.new(rings[-1][::-1])
        if kw.get("core"):
            for face in {f for ring in rings for v in ring for f in v.link_faces}: face.material_index = 1

    def leaf(self, p, n, size, colour, long=1.0, **kw):
        """a small folded diamond"""
        n = V(n).normalized(); a = n.cross(V((self.R.uniform(-1, 1), self.R.uniform(-1, 1), .3))).normalized(); b = n.cross(a); p = V(p)
        g = [self.bm.verts.new(p + q) for q in (-a * size * long, b * size * .6 + n * size * .25, a * size * long, -b * size * .6 + n * size * .25)]
        self.bm.faces.new((g[0], g[1], g[2])); self.bm.faces.new((g[0], g[2], g[3])); self.paint(g, colour, hold=True, vary=.22, **kw)

    def rope(self, a, b, sag, r=.045):
        pts = [V(a).lerp(V(b), t / 14) - V((0, 0, sag * 4 * (t / 14) * (1 - t / 14))) for t in range(15)]
        for s in (0, math.pi): self.tube([p + V((0, math.cos(i * 1.5 + s), math.sin(i * 1.5 + s))) * r * .6 for i, p in enumerate(pts)], r * .72, 5, ROPE, hold=True)
        for i in (3, 7, 11):                                                    # folded paper
            p = pts[i]
            for k in range(3): self.box(at(p.x + (.05 if k % 2 else -.02), p.y - .06, p.z - .12 - k * .11), (.09, .008, .11), (.95, .93, .88), hold=True, vary=.02)

    def moss(self, amount, colour=MOSS):
        """moss on what looks up and near the ground"""
        self.bm.normal_update()
        for v in self.bm.verts:
            if v[self.hold]: continue
            k = max(0, min(1, (v.normal.z * .7 + noise.noise(v.co * 2.3) * .9 + amount - .55 + max(0, .5 - v.co.z) * .5) * 1.6)); c = v[self.col]
            v[self.col] = (*[c[i] * (1 - k) + colour[i] * k for i in range(3)], 1)

    def save(self, budget):
        global shelf
        bmesh.ops.triangulate(self.bm, faces=self.bm.faces); bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        uv = self.bm.loops.layers.uv.new("dist")
        for f in self.bm.faces:
            for l in f.loops: l[uv].uv = (l.vert[self.dist], 0)
        me = bpy.data.meshes.new(self.name); self.bm.to_mesh(me); self.bm.free()
        for m in MATS.values(): me.materials.append(m)
        me.color_attributes.active_color = me.color_attributes["Col"]; ob = bpy.data.objects.new(self.name, me); bpy.context.collection.objects.link(ob)
        bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True); bpy.context.view_layer.objects.active = ob; n = len(me.polygons)
        if n > budget:
            d = ob.modifiers.new("Decimate", "DECIMATE"); d.ratio = budget / n; bpy.ops.object.modifier_apply(modifier="Decimate")
        bpy.ops.wm.obj_export(filepath=os.path.join(OUT, self.name + ".obj"), export_selected_objects=True, export_colors=True, export_normals=False, export_uv=True, export_materials=True, export_triangulated_mesh=True, path_mode="STRIP")
        mtl = os.path.join(OUT, self.name + ".mtl"); os.path.exists(mtl) and os.remove(mtl)
        print("MODEL %-10s %5d -> %5d triangles" % (self.name, n, len(ob.data.polygons))); ob.location.x = shelf; shelf += max(ob.dimensions.x, 1) + 1.5
