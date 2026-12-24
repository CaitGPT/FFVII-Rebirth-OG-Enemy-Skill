"""Shared Blender helpers: import a game model, pose it from decoded UE local transforms, and render."""
import bpy, json, math, os, sys
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from paths import WORK as A
EXP = A + '/export'
MODEL = {'EN0201_00': 'Enemy/EN0201_00_Goblin_StandardEnd2', 'EN2226_00': 'Enemy/EN2226_00_2Faced_StandardEnd2', 'EB2140_00': 'Enemy/EB2140_00_GiNattak_Standard', 'EN2233_00': 'Enemy/EN2233_00_TouchMe_StandardEnd2',
         'EN2202_00': 'Enemy/EN2202_00_Dragon_StandardEnd2', 'EB2000_00': 'Enemy/EB2000_00_MateriaKeeper_Standard', 'EB2010_00': 'Enemy/EB2010_00_MidgarZolom_Standard', 'EN1001_00': 'Enemy/EN1001_00_Sweeper_Standard', 'PC0000_00': 'Player/PC0000_00_Cloud_Standard', 'PC0001_00': 'Player/PC0001_00_Barret_Standard', 'PC0002_00': 'Player/PC0002_00_Tifa_Standard',
         'PC0003_00': 'Player/PC0003_00_Aerith_Standard', 'PC0004_00': 'Player/PC0004_00_RedXIII_Standard', 'PC0005_00': 'Player/PC0005_00_Yuffie_Standard', 'PC0007_00': 'Player/PC0007_00_CaitSith_Standard',
         'PC0009_00': 'Player/PC0009_00_Zack_Standard', 'PC0010_00': 'Player/PC0010_00_Sephiroth_Standard', 'WE1021_00': 'Weapon/WE1021_00_SephirothIllusion_Masamune',
         'WE0000_00': 'Weapon/WE0000_00_Cloud_BusterSword', 'WE0001_00': 'Weapon/WE0001_00_Barret_GatlingGun', 'WE0002_00': 'Weapon/WE0002_00_Tifa_LeatherGlove', 'WE0003_00': 'Weapon/WE0003_00_Aerith_GuardRod',
         'WE0004_00': 'Weapon/WE0004_00_RedXIII_MythrilColor', 'WE0005_00': 'Weapon/WE0005_00_Yuffie_Shuriken', 'WE0007_00': 'Weapon/WE0007_00_CaitSith_Megaphone'}

def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module='bl_ext.user_default.io_scene_ueformat')

def dress(mesh, cid):
    """Weld the seams, rebuild the shading normals (the importer garbles Rebirth's) and wire each material's colour texture."""
    import bmesh, glob
    me = mesh.data
    bpy.context.view_layer.objects.active = mesh; mesh.select_set(True)
    if me.has_custom_normals: bpy.ops.mesh.customdata_custom_splitnormals_clear()
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bm.to_mesh(me); bm.free()
    for a in ('sharp_edge', 'sharp_face'):
        if a in me.attributes: me.attributes.remove(me.attributes[a])
    me.shade_smooth(); mesh.select_set(False)
    root = A + '/export-mat/End/Content'
    for slot in mesh.material_slots:
        m = slot.material; name = m.name.split('.')[0]; m.diffuse_color = (.45, .42, .4, 1)
        js = glob.glob(f'{root}/Character/**/Material/{name}.json', recursive=True)
        if not js: print('no material json for', name); continue
        t = json.load(open(js[0]))['Textures'].get('Color') or ''; f = root + t.split('.')[0].replace('/Game', '') + '.png'
        if not os.path.exists(f): print('no texture', name, t); continue
        m.use_nodes = True; n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(f, check_existing=True); n.image.alpha_mode = 'NONE'; m.node_tree.nodes.active = n

def load(cid):
    """Models are cached as .blend, because a player model takes 20 s to import."""
    cache = f'{A}/blend/{cid}.blend'
    if not os.path.exists(cache):
        arm, meshes = load_raw(cid)
        for m in meshes: dress(m, cid)
        if os.environ.get('NO_CACHE'): return arm, meshes
        os.makedirs(A + '/blend', exist_ok=True); bpy.data.libraries.write(cache, {arm, *meshes}, fake_user=True)
        return arm, meshes
    with bpy.data.libraries.load(cache) as (src, dst): dst.objects = src.objects
    for o in dst.objects: bpy.context.scene.collection.objects.link(o)
    return [o for o in dst.objects if o.type == 'ARMATURE'][0], [o for o in dst.objects if o.type == 'MESH']

def load_raw(cid):
    from bl_ext.user_default.io_scene_ueformat.importer.import_context import UEFormatImport
    from bl_ext.user_default.io_scene_ueformat.options import UEModelOptions
    before = set(bpy.data.objects)
    UEFormatImport(UEModelOptions(link=True, import_sockets=False, import_morph_targets=False)).import_file(f"{EXP + '-mat' if cid == 'WE0000_00' else EXP}/End/Content/Character/{MODEL[cid]}/Model/{cid}.uemodel")
    new = [o for o in bpy.data.objects if o not in before]
    arm = [o for o in new if o.type == 'ARMATURE'][0]; arm.name = cid
    return arm, [o for o in new if o.type == 'MESH']

def local(q, t, s=(1, 1, 1)):
    """UE bone-local transform (quat xyzw, cm) to Blender space (metres, Y mirrored)."""
    return Matrix.LocRotScale(Vector((t[0] * .01, -t[1] * .01, t[2] * .01)), Quaternion((-q[3], q[0], -q[1], q[2])), Vector(s))

class Rig:
    def __init__(self, cid):
        self.arm, self.meshes = load(cid)
        self.bones = {b['name']: b for b in json.load(open(f'{EXP}/{cid}.bones.json'))}
        self.rest = {}
        for pb in self.arm.pose.bones:
            b = pb.bone; self.rest[pb.name] = (b.parent.matrix_local.inverted() @ b.matrix_local) if b.parent else b.matrix_local.copy()
        worst = max((self.rest[n].translation - local(b['q'], b['t']).translation).length for n, b in self.bones.items() if n in self.rest)
        print(cid, 'bones', len(self.rest), 'worst rest offset vs game', round(worst, 5), 'm')
    def pose(self, tracks, frame=None):
        """tracks: {bone name: (10,) floats: quat xyzw, translation cm, scale}. Unlisted bones keep their rest pose."""
        for pb in self.arm.pose.bones:
            v = tracks.get(pb.name)
            if pb.name == 'Trans' and v is not None: v = [0, 0, 0, 1, *v[4:]]   # every clip has one constant root rotation the game ignores
            pb.matrix_basis = self.rest[pb.name].inverted() @ local(v[:4], v[4:7], v[7:10]) if v is not None else Matrix()
            if frame is not None and v is not None:
                pb.rotation_mode = 'QUATERNION'
                for p in ('location', 'rotation_quaternion', 'scale'): pb.keyframe_insert(p, frame=frame)

def weapon(rig, wid, bone='R_Weapon_a'):
    """Hang a weapon model on the hand's weapon bone, as the game does."""
    arm, meshes = load(wid); c = arm.constraints.new('COPY_TRANSFORMS'); c.target = rig.arm; c.subtarget = bone; return arm

def material(name, rgb):
    m = bpy.data.materials.new(name); m.diffuse_color = (*rgb, 1); return m

def stage(w=640, h=640, samples='FXAA'):
    s = bpy.context.scene; s.render.engine = 'BLENDER_WORKBENCH'; s.render.resolution_x, s.render.resolution_y = w, h
    d = s.display; d.shading.light = 'STUDIO'; d.shading.color_type = 'TEXTURE'; d.shading.show_cavity = True; d.shading.cavity_type = 'BOTH'; d.shading.show_shadows = True; d.render_aa = samples
    s.world = bpy.data.worlds.new('w'); s.world.color = (.16, .17, .2); s.render.image_settings.file_format = 'JPEG'; s.view_settings.view_transform = 'Standard'
    bpy.ops.mesh.primitive_plane_add(size=40); f = bpy.context.object; f.data.materials.append(material('floor', (.32, .33, .36)))
    line = material('line', (.5, .52, .56))
    for i in range(-10, 21):                                                # a line every metre, so travel can be read
        for size, loc in (((.012, 20, .002), (i, 0, 0)), ((20, .012, .002), (0, i, 0))):
            bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o = bpy.context.object; o.scale = size; o.data.materials.append(line)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); s.collection.objects.link(cam); s.camera = cam; return cam

def look(cam, target, dist, yaw, pitch, lens=50):
    """yaw 0 looks at the character's front (they face +X); positive yaw goes to their left."""
    t = Vector(target); y, p = math.radians(yaw), math.radians(pitch)
    cam.location = t + Vector((math.cos(y) * math.cos(p), math.sin(y) * math.cos(p), math.sin(p))) * dist
    cam.rotation_euler = (t - cam.location).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = lens

def shot(path):
    bpy.context.scene.render.filepath = path; bpy.ops.render.render(write_still=True)
