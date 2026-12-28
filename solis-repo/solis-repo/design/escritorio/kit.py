"""O kit: peças de escritório e personagens, montados por código (Blender/bpy)."""
import bpy, bmesh, math, random, os, sys
from mathutils import Matrix, Vector, Euler
from contextlib import contextmanager
AQUI = os.path.dirname(os.path.abspath(__file__))
_m = [Matrix()]; _mats = {}; _col = [None]
PAL = {}          # nome → dict do material (cada estilo muda)
PROC = {}         # nome → função que monta os nós

def limpar():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear(); _m[:] = [Matrix()]; _col[0] = bpy.context.scene.collection

@contextmanager
def em(x=0, y=0, z=0, r=0, s=1):
    _m.append(_m[-1] @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(r), 4, 'Z') @ Matrix.Scale(s, 4))
    try: yield
    finally: _m.pop()

@contextmanager
def colecao(nome):
    c = bpy.data.collections.get(nome) or bpy.data.collections.new(nome)
    if c.name not in bpy.context.scene.collection.children: bpy.context.scene.collection.children.link(c)
    a = _col[0]; _col[0] = c
    try: yield c
    finally: _col[0] = a

def hexa(h, a=1):
    h = h.lstrip('#'); h = ''.join(c*2 for c in h) if len(h) == 3 else h; f = lambda c: c/12.92 if c <= .04045 else ((c+.055)/1.055)**2.4
    return tuple(f(int(h[i:i+2], 16)/255) for i in (0, 2, 4)) + (a,)

def mat(nome):
    if nome in _mats: return _mats[nome]
    d = PAL.get(nome)
    if d is None: d = {'c': nome if nome.startswith('#') else '#ff00ff'}
    if isinstance(d, str): d = {'c': d}
    m = bpy.data.materials.new(nome); m.use_nodes = True
    n = m.node_tree.nodes; b = n.get('Principled BSDF') or next(x for x in n if x.type == 'BSDF_PRINCIPLED')
    S = lambda k, v: k in b.inputs and setattr(b.inputs[k], 'default_value', v)
    S('Base Color', hexa(d['c'])); S('Roughness', d.get('r', .55)); S('Metallic', d.get('m', 0))
    if d.get('t'): S('Transmission Weight', d['t']); S('IOR', d.get('ior', 1.45))
    if d.get('coat'): S('Coat Weight', d['coat']); S('Coat Roughness', .08)
    if d.get('sss'): S('Subsurface Weight', d['sss']); S('Subsurface Radius', (.12, .05, .03)); S('Subsurface Scale', .4)
    if d.get('sheen'): S('Sheen Weight', d['sheen'])
    if d.get('e'): S('Emission Color', hexa(d.get('ec', d['c']))); S('Emission Strength', d['e'])
    if d.get('a') is not None: S('Alpha', d['a'])
    if d.get('img'):
        t = n.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(d['img'], check_existing=True)
        if d.get('e'):
            m.node_tree.links.new(t.outputs[0], b.inputs['Emission Color']); S('Base Color', (0, 0, 0, 1))
        else: m.node_tree.links.new(t.outputs[0], b.inputs['Base Color'])
    if d.get('proc'): PROC[d['proc']](m, b, d)
    _mats[nome] = m
    return m

# — texturas por nós —
def _nos(m): return m.node_tree.nodes, m.node_tree.links
def _coord(n, l, esc):
    g = n.new('ShaderNodeNewGeometry'); mp = n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = esc
    l.new(g.outputs['Position'], mp.inputs[0]); return mp
def _taco(m, b, d):
    n, l = _nos(m); mp = _coord(n, l, (1, 1, 1)); mp.inputs['Location'].default_value = (90.3, 90.1, 0)
    br = n.new('ShaderNodeTexBrick'); br.offset = .37; br.squash = 1
    c = hexa(d['c']); f = lambda k: tuple(min(1, x*k) for x in c[:3]) + (1,)
    br.inputs['Color1'].default_value = f(1.12); br.inputs['Color2'].default_value = f(.72); br.inputs['Mortar'].default_value = f(.25)
    br.inputs['Scale'].default_value = 1; br.inputs['Mortar Size'].default_value = .004; br.inputs['Brick Width'].default_value = 1.5; br.inputs['Row Height'].default_value = .17
    l.new(mp.outputs[0], br.inputs['Vector'])
    mp2 = _coord(n, l, (1.2, 22, 1)); no = n.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value = 2; no.inputs['Detail'].default_value = 8; l.new(mp2.outputs[0], no.inputs['Vector'])
    mx = n.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'OVERLAY'; mx.inputs[0].default_value = .45
    l.new(br.outputs[0], mx.inputs[6]); l.new(no.outputs[0], mx.inputs[7]); l.new(mx.outputs[2], b.inputs['Base Color'])
    bp = n.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .18; bp.inputs['Distance'].default_value = .01
    l.new(br.outputs[1], bp.inputs['Height']); bp.invert = True; l.new(bp.outputs[0], b.inputs['Normal'])
def _madeira(m, b, d):
    n, l = _nos(m); tc = n.new('ShaderNodeTexCoord'); mp = n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.2, 14, 14)
    l.new(tc.outputs['Object'], mp.inputs[0]); no = n.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value = 1.6; no.inputs['Detail'].default_value = 9; no.inputs['Distortion'].default_value = .6
    l.new(mp.outputs[0], no.inputs['Vector']); r = n.new('ShaderNodeValToRGB'); c = hexa(d['c'])
    r.color_ramp.elements[0].position = .3; r.color_ramp.elements[0].color = tuple(x*.55 for x in c[:3]) + (1,); r.color_ramp.elements[1].position = .7; r.color_ramp.elements[1].color = tuple(min(1, x*1.15) for x in c[:3]) + (1,)
    l.new(no.outputs[0], r.inputs[0]); l.new(r.outputs[0], b.inputs['Base Color'])
def _tapete(m, b, d):
    n, l = _nos(m); mp = _coord(n, l, (1, 1, 1)); no = n.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value = 190; no.inputs['Detail'].default_value = 3
    l.new(mp.outputs[0], no.inputs['Vector']); bp = n.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .55; bp.inputs['Distance'].default_value = .012
    l.new(no.outputs[0], bp.inputs['Height']); l.new(bp.outputs[0], b.inputs['Normal'])
    r = n.new('ShaderNodeValToRGB'); c = hexa(d['c']); r.color_ramp.elements[0].position = .3; r.color_ramp.elements[1].position = .7
    r.color_ramp.elements[0].color = tuple(x*.72 for x in c[:3]) + (1,); r.color_ramp.elements[1].color = tuple(min(1, x*1.2) for x in c[:3]) + (1,)
    l.new(no.outputs[0], r.inputs[0]); l.new(r.outputs[0], b.inputs['Base Color'])
def _concreto(m, b, d):
    n, l = _nos(m); mp = _coord(n, l, (1, 1, 1)); no = n.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value = .9; no.inputs['Detail'].default_value = 12; no.inputs['Roughness'].default_value = .65
    l.new(mp.outputs[0], no.inputs['Vector']); r = n.new('ShaderNodeValToRGB'); c = hexa(d['c']); r.color_ramp.elements[0].position = .3; r.color_ramp.elements[1].position = .72
    r.color_ramp.elements[0].color = tuple(x*.7 for x in c[:3]) + (1,); r.color_ramp.elements[1].color = tuple(min(1, x*1.15) for x in c[:3]) + (1,)
    l.new(no.outputs[0], r.inputs[0]); l.new(r.outputs[0], b.inputs['Base Color'])
    q = n.new('ShaderNodeMapRange'); q.inputs[3].default_value = d.get('r', .4)*.55; q.inputs[4].default_value = d.get('r', .4)*1.35; l.new(no.outputs[0], q.inputs[0]); l.new(q.outputs[0], b.inputs['Roughness'])
def _vidro(m, b, d):
    n, l = _nos(m); t = n.new('ShaderNodeBsdfTransparent'); t.inputs[0].default_value = hexa(d['c']); g = n.new('ShaderNodeBsdfGlossy'); g.inputs['Roughness'].default_value = d.get('r', .04); g.inputs[0].default_value = (1, 1, 1, 1)
    f = n.new('ShaderNodeLayerWeight'); f.inputs[0].default_value = d.get('f', .25); mu = n.new('ShaderNodeMath'); mu.operation = 'MULTIPLY_ADD'; mu.inputs[1].default_value = .55; mu.inputs[2].default_value = d.get('min', .05); l.new(f.outputs[0], mu.inputs[0])
    mx = n.new('ShaderNodeMixShader'); l.new(mu.outputs[0], mx.inputs[0]); l.new(t.outputs[0], mx.inputs[1]); l.new(g.outputs[0], mx.inputs[2]); o = next(x for x in n if x.type == 'OUTPUT_MATERIAL'); l.new(mx.outputs[0], o.inputs[0])
PROC.update(vidro=_vidro, taco=_taco, madeira=_madeira, tapete=_tapete, concreto=_concreto)

# — formas —
def _obj(nome, me, m, liso=True, mundo=None):
    o = bpy.data.objects.new(nome, me); _col[0].objects.link(o); o.matrix_world = _m[-1] @ (mundo or Matrix())
    if m: me.materials.append(mat(m))
    if liso:
        for p in me.polygons: p.use_smooth = True
    return o
SEGMAX = [99]
def _bevel(o, w, seg=3):
    seg = min(seg, SEGMAX[0])
    if w > 0:
        b = o.modifiers.new('b', 'BEVEL'); b.width = w; b.segments = seg; b.limit_method = 'ANGLE'; b.angle_limit = math.radians(40); b.harden_normals = True
    return o
def caixa(w, d, h, x=0, y=0, z=0, m='parede', b=.012, r=0, rx=0, ry=0, seg=3):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=(w, d, h), verts=bm.verts); bmesh.ops.translate(bm, vec=(0, 0, h/2), verts=bm.verts)
    me = bpy.data.meshes.new('caixa'); bm.to_mesh(me); bm.free()
    return _bevel(_obj('caixa', me, m, True, Matrix.Translation((x, y, z)) @ Euler((math.radians(rx), math.radians(ry), math.radians(r))).to_matrix().to_4x4()), min(b, min(w, d, h)*.49), seg)
def cil(r, h, x=0, y=0, z=0, m='metal', b=.008, r2=None, seg=40, rx=0, ry=0, rz=0):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
    bmesh.ops.translate(bm, vec=(0, 0, h/2), verts=bm.verts); me = bpy.data.meshes.new('cil'); bm.to_mesh(me); bm.free()
    return _bevel(_obj('cil', me, m, True, Matrix.Translation((x, y, z)) @ Euler((math.radians(rx), math.radians(ry), math.radians(rz))).to_matrix().to_4x4()), min(b, h*.49, r*.49))
def bola(r, x=0, y=0, z=0, m='metal', sx=1, sy=1, sz=1, seg=32, rx=0, ry=0, rz=0):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg//2, radius=r); me = bpy.data.meshes.new('bola'); bm.to_mesh(me); bm.free()
    return _obj('bola', me, m, True, Matrix.Translation((x, y, z)) @ Euler((math.radians(rx), math.radians(ry), math.radians(rz))).to_matrix().to_4x4() @ Matrix.Diagonal((sx, sy, sz, 1)))
def tubo(pts, r, m='metal', raios=None, suave=True, fecha=False, res=8, lados=12):
    P = [Vector(p) for p in pts]; Q = raios or [1]*len(P); n = len(P)
    if suave and n > 2:                                   # Catmull-Rom centrípeta simples
        C, K = [], []; tr = n if fecha else n-1; g = lambda i: P[i % n] if fecha else (P[0]*2-P[1] if i < 0 else P[-1]*2-P[-2] if i >= n else P[i])
        for i in range(tr):
            a, b, c, d = g(i-1), g(i), g(i+1), g(i+2)
            for k in range(res):
                t = k/res; C.append(.5*((2*b)+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3)); K.append(Q[i % n]*(1-t)+Q[(i+1) % n]*t)
        if not fecha: C.append(P[-1]); K.append(Q[-1])
    else: C, K = P, Q
    n = len(C); bm = bmesh.new(); an = []; up = None
    for i, c in enumerate(C):
        a, b = (C[(i-1) % n], C[(i+1) % n]) if fecha else (C[max(0, i-1)], C[min(n-1, i+1)]); t = (b-a).normalized()
        if up is None: up = t.orthogonal().normalized()
        up = (up-t*up.dot(t)).normalized(); w = t.cross(up)
        an.append([bm.verts.new(c+(up*math.cos(2*math.pi*k/lados)+w*math.sin(2*math.pi*k/lados))*r*K[i]) for k in range(lados)])
    for i in range(n if fecha else n-1):
        A, B = an[i], an[(i+1) % n]
        for k in range(lados): bm.faces.new((A[k], A[(k+1) % lados], B[(k+1) % lados], B[k]))
    if not fecha: bm.faces.new(an[0][::-1]); bm.faces.new(an[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new('tubo'); bm.to_mesh(me); bm.free(); return _obj('tubo', me, m)
def torno(perfil, m, x=0, y=0, z=0, seg=48, sx=1, sy=1, r=0):
    """Perfil [(raio, altura)] girado em volta do eixo."""
    bm = bmesh.new(); aneis = []
    for (ra, h) in perfil:
        aneis.append([bm.verts.new((ra*math.cos(2*math.pi*i/seg)*sx, ra*math.sin(2*math.pi*i/seg)*sy, h)) for i in range(seg)] if ra > 1e-5 else [bm.verts.new((0, 0, h))])
    for a, b in zip(aneis, aneis[1:]):
        for i in range(seg):
            j = (i+1) % seg
            f = [a[i % len(a)], a[j % len(a)], b[j % len(b)], b[i % len(b)]]; f = list(dict.fromkeys(f))
            if len(f) > 2: bm.faces.new(f)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new('torno'); bm.to_mesh(me); bm.free()
    return _obj('torno', me, m, True, Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(r), 4, 'Z'))
def painel(w, h, x=0, y=0, z=0, m='tela', r=0, rx=90, curva=0):
    """Plano em pé com UV (telas, quadros), virado pra -y."""
    N = 16 if curva else 1; bm = bmesh.new(); uv = bm.loops.layers.uv.new('u'); vs = []
    for i in range(N+1):
        t = i/N-.5; px = t*w; py = (4*t*t)*-curva
        vs.append((bm.verts.new((px, -h/2, -py)), bm.verts.new((px, h/2, -py)), i/N))
    for a, b in zip(vs, vs[1:]):
        f = bm.faces.new((a[0], b[0], b[1], a[1]))
        for lo, (u, v) in zip(f.loops, ((a[2], 0), (b[2], 0), (b[2], 1), (a[2], 1))): lo[uv].uv = (u, v)
    me = bpy.data.meshes.new('painel'); bm.to_mesh(me); bm.free()
    return _obj('painel', me, m, True, Matrix.Translation((x, y, z)) @ Euler((math.radians(rx), 0, math.radians(r)), 'XYZ').to_matrix().to_4x4())
def luz(tipo, x, y, z, w, cor='#ffffff', tam=1, rx=0, ry=0, rz=0, tam2=None, spot=60):
    l = bpy.data.lights.new('luz', tipo); l.energy = w; l.color = hexa(cor)[:3]
    if tipo == 'AREA':
        l.size = tam
        if tam2: l.shape = 'RECTANGLE'; l.size_y = tam2
    elif tipo == 'SUN': l.angle = tam
    else: l.shadow_soft_size = tam
    if tipo == 'SPOT': l.spot_size = math.radians(spot); l.spot_blend = .6
    o = bpy.data.objects.new('luz', l); _col[0].objects.link(o)
    o.matrix_world = _m[-1] @ Matrix.Translation((x, y, z)) @ Euler((math.radians(rx), math.radians(ry), math.radians(rz))).to_matrix().to_4x4(); return o

# — móveis (de frente pra -y: quem usa a mesa senta em -y e olha pra +y) —
def monitor(x=0, y=0, z=0, tela='tela_codigo', w=.62, h=.36, r=0, curva=.0):
    with em(x, y, z, r):
        caixa(.24, .17, .014, m='metal', b=.006); tubo([(0, .03, .01), (0, .05, .14), (0, .035, .26)], .016, 'metal')
        zc = .13+h/2; caixa(w+.022, .022, h+.022, y=.014, z=zc-h/2-.011, m='preto', b=.009); painel(w, h, 0, .0015, zc, tela)
def teclado(x=0, y=0, z=0, r=0):
    with em(x, y, z, r):
        caixa(.44, .14, .016, m='tecladobase', b=.007)
        for l in range(4):
            for c in range(13): caixa(.026, .026, .009, -.192+c*.032, -.047+l*.031, .015, 'tecla' if (c*7+l*3) % 11 else 'destaque', b=.004, seg=2)
def cadeira(x=0, y=0, r=0, cor='estofado', z=0):
    with em(x, y, z, r):
        for i in range(5):
            a = 2*math.pi*i/5; tubo([(0, 0, .085), (.15*math.cos(a), .15*math.sin(a), .075), (.27*math.cos(a), .27*math.sin(a), .055)], .017, 'metal'); bola(.028, .27*math.cos(a), .27*math.sin(a), .028, 'preto', seg=16)
        cil(.027, .32, z=.08, m='metal'); caixa(.5, .48, .085, z=.4, m=cor, b=.038, seg=5)
        caixa(.46, .075, .56, y=-.235, z=.52, m=cor, b=.036, rx=9, seg=5)
        for s in (-1, 1): tubo([(s*.24, .02, .43), (s*.29, .02, .5), (s*.29, .02, .62)], .015, 'metal'); caixa(.06, .27, .03, s*.29, .03, .62, 'preto', b=.014)
def planta(x, y, s=1, tipo=0, z=0, sem=1):
    R = random.Random(sem*97+tipo)
    with em(x, y, z, R.uniform(0, 360), s):
        torno([(0, 0), (.13, 0), (.15, .02), (.2, .33), (.205, .36), (.185, .36), (.17, .3), (0, .3)], 'vaso'); cil(.17, .01, z=.3, m='terra')
        if tipo == 0:      # folhas largas
            for i in range(15):
                a = i*2.4; L = R.uniform(.45, .85); inc = R.uniform(.35, .95); folha(a, L, inc, .11+.05*R.random(), .3+.25*R.random())
        elif tipo == 1:    # espada
            for i in range(17):
                a = i*2.4; L = R.uniform(.5, .95); folha(a, L, R.uniform(.05, .22), .045, .3, reta=True)
        else:              # árvore em bola
            tubo([(0, 0, .3), (.02, .01, .7), (-.02, 0, 1.15)], .024, 'madeira')
            for i in range(90):
                a, b = R.uniform(0, 6.28), R.uniform(-.7, 1.5); q = .31; bola(R.uniform(.055, .1), q*math.cos(a)*math.cos(b), q*math.sin(a)*math.cos(b), 1.35+q*math.sin(b), 'folha' if i % 3 else 'folha2', seg=12)
def folha(a, L, inc, larg, z0, reta=False):
    N = 9; bm = bmesh.new(); vs = []
    for i in range(N+1):
        t = i/N; ang = inc if reta else inc+t*t*1.15; d = L*t
        rr = d*math.sin(ang) if not reta else d*math.sin(inc); zz = z0+d*math.cos(ang)
        w = larg*(math.sin(math.pi*min(1, t*.93+.07))**.75 if not reta else (1-t**3)*.9+.05)
        vs.append([bm.verts.new((rr, s*w, zz+(abs(s)*.28*w))) for s in (-1, 0, 1)])
    for p, q in zip(vs, vs[1:]):
        for k in (0, 1): bm.faces.new((p[k], p[k+1], q[k+1], q[k]))
    bmesh.ops.rotate(bm, matrix=Matrix.Rotation(a, 3, 'Z'), verts=bm.verts); me = bpy.data.meshes.new('folha'); bm.to_mesh(me); bm.free()
    o = _obj('folha', me, 'folha' if int(a*10) % 3 else 'folha2'); s = o.modifiers.new('s', 'SOLIDIFY'); s.thickness = .004; u = o.modifiers.new('u', 'SUBSURF'); u.levels = u.render_levels = 1
def livros(w, x, y, z, sem=1, h=.24, d=.17):
    R = random.Random(sem); p = -w/2
    while p < w/2-.03:
        e = R.uniform(.018, .045)
        if R.random() < .1: p += R.uniform(.03, .09); continue
        if p+e > w/2: break
        caixa(e*.94, d*R.uniform(.8, 1), h*R.uniform(.72, 1), x+p+e/2, y, z, R.choice(['livro1', 'livro2', 'livro3', 'livro4', 'livro5', 'livro6']), b=.003, seg=1, ry=0); p += e
def estante(x, y, r=0, w=1.4, h=2.1, z=0, sem=1, n=5):
    with em(x, y, z, r):
        for s in (-1, 1): caixa(.035, .3, h, s*(w/2-.017), 0, 0, 'madeira', b=.005)
        caixa(w-.07, .015, h, 0, .14, 0, 'madeira', b=0)
        for i in range(n+1):
            zz = .04+(h-.075)*i/n; caixa(w-.07, .28, .03, 0, 0, zz, 'madeira', b=.004)
            if i < n:
                R = random.Random(sem*31+i); esp = (h-.075)/n-.05
                if R.random() < .75: livros(w*.62, -w*.13, .02, zz+.03, sem*50+i, min(.28, esp*.9)); objeto_estante(w*.33, .0, zz+.03, R, esp)
                else: livros(w*.5, w*.18, .02, zz+.03, sem*50+i, min(.28, esp*.9)); objeto_estante(-w*.3, .0, zz+.03, R, esp)
def objeto_estante(x, y, z, R, esp):
    k = R.randrange(5)
    if k == 0: torno([(0, 0), (.05, 0), (.075, .06), (.03, .15), (.04, .18), (.03, .18), (0, .1)], 'ceramica', x, y, z)
    elif k == 1: bola(.07, x, y, z+.09, 'destaque', seg=24); cil(.045, .02, x, y, z, 'metal')
    elif k == 2:
        for i in range(3): caixa(.2-.02*i, .16, .035, x, y, z+.036*i, ['livro2', 'livro5', 'livro1'][i], b=.003, r=R.uniform(-9, 9), seg=1)
    elif k == 3: caixa(.2, .2, min(.18, esp*.7), x, y, z, 'cesto', b=.02)
    else:
        with em(x, y, z, 0, .42): planta(0, 0, 1, 1, sem=R.randrange(99))
def caneca(x, y, z, m='ceramica'):
    torno([(0, 0), (.033, 0), (.037, .008), (.038, .085), (.034, .085), (.033, .012), (0, .012)], m, x, y, z, seg=28); cil(.032, .002, x, y, z+.072, 'cafe', b=0)
    tubo([(x+.036, y, z+.068), (x+.066, y, z+.06), (x+.064, y, z+.03), (x+.036, y, z+.02)], .006, m)
def luminaria(x, y, z, r=0):
    with em(x, y, z, r):
        cil(.075, .016, m='preto'); tubo([(0, 0, .01), (-.1, 0, .22)], .009, 'preto', suave=False); tubo([(-.1, 0, .22), (.1, 0, .4)], .009, 'preto', suave=False); bola(.016, -.1, 0, .22, 'destaque', seg=14)
        with em(.1, 0, .4): torno([(.02, .05), (.03, .05), (.075, -.03), (.07, -.03), (.025, .043)], 'destaque'); bola(.026, 0, 0, -.004, 'lampada', seg=16)
def papeis(x, y, z, n=5, sem=1, m='papel'):
    R = random.Random(sem)
    for i in range(n): caixa(.21, .297, .0025, x+R.uniform(-.012, .012), y+R.uniform(-.012, .012), z+.003*i, m, b=0, r=R.uniform(-8, 8))
def mesa(x=0, y=0, r=0, w=1.7, d=.78, h=.74, telas=('tela_codigo',), z=0, tampo='madeira', curva=False, extras=True, sem=1):
    R = random.Random(sem)
    with em(x, y, z, r):
        caixa(w, d, .035, z=h-.035, m=tampo, b=.012)
        for s in (-1, 1): tubo([(s*(w/2-.09), -d/2+.07, 0), (s*(w/2-.13), -d/2+.1, h-.035)], .02, 'metal', suave=False); tubo([(s*(w/2-.09), d/2-.07, 0), (s*(w/2-.13), d/2-.1, h-.035)], .02, 'metal', suave=False)
        caixa(.4, d-.18, .46, w/2-.36, .03, h-.5, 'gaveta', b=.01)
        for i in range(3): caixa(.38, .012, .14, w/2-.36, -d/2+.115, h-.49+.15*i, 'gaveta', b=.006); caixa(.12, .014, .012, w/2-.36, -d/2+.105, h-.41+.15*i, 'destaque', b=.004)
        n = len(telas); L = .64
        for i, t in enumerate(telas):
            k = i-(n-1)/2; monitor(k*L*.98, .2-abs(k)*abs(k)*.13, h, t, r=-k*24)
        teclado(0, -.15, h); caixa(.06, .1, .025, .31, -.15, h, 'tecladobase', b=.012, seg=5); caixa(.8, .32, .004, .06, -.15, h-.001, 'tapetemouse', b=.0015)
        if extras:
            caneca(-w/2+.2, -.12, h, R.choice(['destaque', 'ceramica'])); papeis(w/2-.22, -.1, h, 6, sem); luminaria(-w/2+.17, .22, h, R.uniform(10, 40))
            with em(w/2-.2, .23, h, 0, .3): planta(0, 0, 1, sem % 2, sem=sem)
            cil(.035, .1, w/2-.42, .22, h, 'preto')
            for i in range(4): cil(.005, .16, w/2-.42+R.uniform(-.015, .015), .22+R.uniform(-.015, .015), h+.02, ['livro1', 'livro3', 'destaque', 'livro5'][i], b=0, rx=R.uniform(-9, 9), ry=R.uniform(-9, 9))
def sofa(x, y, r=0, w=1.9, z=0, cor='sofa'):
    with em(x, y, z, r):
        for s in (-1, 1):
            for t in (-1, 1): cil(.02, .13, s*(w/2-.12), t*.28, 0, 'madeira', r2=.028)
        caixa(w, .84, .2, z=.12, m=cor, b=.06, seg=6); n = 2
        for i in range(n): k = (i-(n-1)/2)*(w-.36)/n; caixa((w-.36)/n-.01, .64, .17, k, -.06, .31, cor, b=.065, seg=6); caixa((w-.36)/n-.02, .2, .42, k, .25, .43, cor, b=.085, rx=-10, seg=6)
        for s in (-1, 1): caixa(.19, .84, .46, s*(w/2-.09), 0, .14, cor, b=.085, seg=6)
        caixa(w, .17, .62, 0, .36, .14, cor, b=.08, seg=6)
        caixa(.4, .13, .38, -w/2+.4, .02, .5, 'almofada', b=.06, rx=-22, r=14, seg=6); caixa(.38, .13, .36, w/2-.42, .03, .5, 'destaque', b=.06, rx=-20, r=-16, seg=6)
def quadro(x, y, z, w, h, r=0, img='quadro'):
    with em(x, y, z, r): caixa(w+.06, .03, h+.06, y=.016, z=-h/2-.03, m='madeira', b=.006); painel(w, h, 0, -.0015, 0, img)
def rack(x, y, r=0, h=2, z=0, sem=1):
    R = random.Random(sem)
    with em(x, y, z, r):
        caixa(.64, .8, h, m='preto', b=.015); caixa(.56, .02, h-.12, 0, -.4, .06, 'racki', b=.004)
        n = int((h-.18)/.088)
        for i in range(n):
            zz = .09+i*.088; caixa(.53, .03, .078, 0, -.41, zz, 'metalescuro', b=.005, seg=1)
            for k in range(9): caixa(.022, .008, .05, -.2+k*.032, -.427, zz+.014, 'preto', b=0)
            for k in range(3): cil(.0065, .006, .13+k*.035, -.424, zz+.04, R.choice(['led1', 'led1', 'led2', 'led3']), b=0, rx=90, seg=10)
def lampada_teto(x, y, z, r=.26, fio=1.2, cor='destaque'):
    with em(x, y, z): torno([(.02, .2), (.05, .2), (.09, .16), (r, 0), (r-.012, 0), (.08, .145), (.02, .18)], cor); bola(.06, 0, 0, .06, 'lampada', seg=20); cil(.006, fio, z=.2, m='preto', b=0, seg=10)

# — gente —
PELES = {'manager': '#8d5a3b', 'atlas': '#f0c3a0', 'nexus': '#c98d62', 'athena': '#5f3a26', 'sentinel': '#e7b08a'}
def pessoa(quem, x=0, y=0, r=0, pose='pe', z=0, s=1.0, cor=None):
    """Boneco de vinil: ~1,42 m, cabeça grande. Olha pra +y. pose: pe, sentado, anda, aponta, tablet, reuniao."""
    pele, blusa, calca, cab = f'pele_{quem}', f'cor_{quem}', f'calca_{quem}', f'cabelo_{quem}'
    PAL.setdefault(pele, {'c': PELES[quem], 'r': .45, 'sss': .25, 'coat': .12})
    sent = pose in ('sentado', 'reuniao')
    q = .47 if sent else .52                       # altura do quadril
    with em(x, y, z, r, s):
        inc = .05 if sent else 0
        # tronco (moletom)
        torno([(0, 0), (.13, .0), (.172, .03), (.178, .1), (.165, .25), (.14, .36), (.095, .43), (.05, .45), (0, .45)], blusa, 0, inc*.3, q, sx=1.05, sy=.8)
        torno([(.075, .0), (.1, .012), (.105, .035), (.085, .055), (.06, .05)], blusa, 0, inc*.3, q+.415, sx=1.05, sy=.95)   # gola
        cil(.05, .1, 0, inc*.3, q+.42, pele, b=0)
        # pernas
        for sd in (-1, 1):
            if sent: tubo([(sd*.075, .0, q+.05), (sd*.085, .22, q+.055), (sd*.09, .36, q-.0), (sd*.09, .37, .2), (sd*.09, .37, .07)], .075, calca, [1.05, 1, .92, .82, .78]); pe = (sd*.09, .4)
            elif pose == 'anda':
                f = sd*.19; tubo([(sd*.075, 0, q+.04), (sd*.08, f*.55, q*.55), (sd*.08, f-(.05 if sd < 0 else 0), .09 if sd > 0 else .13)], .078, calca, [1.05, .9, .8]); pe = (sd*.08, f+.03)
            else: tubo([(sd*.075, 0, q+.04), (sd*.085, .005, q*.5), (sd*.09, 0, .08)], .078, calca, [1.05, .92, .82]); pe = (sd*.09, .035)
            caixa(.115, .235, .085, pe[0], pe[1], 0, 'tenis', b=.041, seg=6); caixa(.12, .24, .028, pe[0], pe[1], 0, 'sola', b=.012, seg=4)
        # braços
        om = q+.36
        maos = {'pe': [(-.215, .06, q+.02), (.215, .06, q+.02)], 'sentado': [(-.13, .4, .8), (.13, .4, .8)], 'reuniao': [(-.16, .36, .79), (.17, .35, .8)], 'anda': [(-.11, .27, q+.11), (.15, .27, q+.11)],
                'aponta': [(-.2, .1, q+.12), (.33, .36, q+.56)], 'tablet': [(-.09, .24, q+.2), (.11, .25, q+.21)]}[pose]
        for sd, (mx, my, mz) in zip((-1, 1), maos):
            ax, ay, az = sd*.152, inc*.3, om
            cx, cy, cz = (sd*.25, .02, (az+mz)/2-.05) if pose not in ('aponta',) or sd < 0 else (.27, .14, q+.38)
            if sent: cx, cy, cz = sd*.25, .12, q+.2
            tubo([(ax, ay, az), (cx, cy, cz), (mx-(mx-cx)*.12, my-(my-cy)*.12, mz-(mz-cz)*.12)], .054, blusa, [1.12, 1, .92]); bola(.0605, ax, ay, az, blusa, seg=24); bola(.052, mx, my, mz, pele, seg=20, sy=1.12)
        if pose == 'tablet': caixa(.26, .19, .014, .01, .3, q+.2, 'preto', b=.006, rx=38); painel(.235, .165, .01, .3-.012*.6, q+.2+.0165, 'tela_ok', rx=38)
        if pose == 'anda' and quem == 'athena': caixa(.24, .3, .05, .02, .26, q+.13, 'livro2', b=.008); caixa(.23, .29, .05, .02, .26, q+.18, 'livro3', b=.008, r=6); caixa(.21, .28, .045, .02, .26, q+.23, 'livro5', b=.008, r=-5)
        # cabeça
        hy, hz = inc*.3+(.02 if sent else 0), q+.655
        with em(0, hy, hz):
            bola(.195, m=pele, sx=1, sy=.96, sz=1.02, seg=48)
            for sd in (-1, 1): bola(.042, sd*.19, -.01, -.015, pele, sx=.55, seg=18); bola(.0235, sd*.07, .177, .0, 'olho', sy=.5, sz=1.3, seg=18); bola(.0075, sd*.07+.008, .1885, .012, 'brilho', seg=10); bola(.036, sd*.115, .148, -.06, 'bochecha', sy=.18, sz=.7, rz=-sd*36, seg=16)
            bola(.021, 0, .193, -.032, pele, seg=16); tubo([(-.044, .182, -.07), (-.024, .182, -.088), (0, .182, -.094), (.024, .182, -.088), (.044, .182, -.07)], .0058, 'olho')
            for sd in (-1, 1): tubo([(sd*.044, .187, .066), (sd*.07, .181, .073), (sd*.1, .166, .06)], .0075, cab)
            cabelo(quem, cab)

def calota(m, r=.21, corte=.03, frente=.09, sy=.98, z=0):
    """Casca de cabelo: a esfera menos o rosto."""
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=28, radius=r)
    fora = [v for v in bm.verts if (v.co.y > .02 and v.co.z < frente+.25*abs(v.co.x)*0+(-.9*max(0, abs(v.co.x)-.1))) or v.co.z < corte-.16]
    bmesh.ops.delete(bm, geom=fora, context='VERTS'); me = bpy.data.meshes.new('cabelo'); bm.to_mesh(me); bm.free()
    o = _obj('cabelo', me, m, True, Matrix.Translation((0, -.006, .008+z)) @ Matrix.Diagonal((1.02, sy, 1.03, 1))); s = o.modifiers.new('s', 'SOLIDIFY'); s.thickness = .022; s.offset = -1; b = o.modifiers.new('b', 'BEVEL'); b.width = .009; b.segments = 3; return o
def cabelo(quem, m):
    R = random.Random(quem)
    if quem == 'manager':
        calota(m, .207, .06, .1); tubo([(-.12, .15, .13), (.0, .175, .165), (.13, .12, .15)], .034, m, [.7, 1, .6])
        oculos('preto')
    elif quem == 'atlas':
        calota(m, .2, .02, .11)
        for i in range(70):
            a = R.uniform(0, 6.283); b = R.uniform(.12, 1.5); p = Vector((math.cos(a)*math.cos(b), math.sin(a)*math.cos(b), math.sin(b)))*.205
            if p.y > .05 and p.z < .115: continue
            bola(R.uniform(.034, .05), *p, m, seg=12)
        oculos('metal', redondo=True)
    elif quem == 'nexus':
        calota(m, .212, -.0, .1)
        for i in range(9): x = -.13+i*.0325; tubo([(x*.8, .06, .2), (x, .16, .165), (x+.02, .188, .1+.02*(i % 2))], .026, m, [1, .9, .35])
        for sd in (-1, 1): cil(.066, .045, sd*.19, -.005, -.01, 'preto', b=.015, ry=sd*90); cil(.05, .02, sd*.228, -.005, -.01, 'cor_nexus', b=.008, ry=sd*90)
        tubo([(-.215, -.005, .03), (-.17, -.005, .19), (0, -.005, .252), (.17, -.005, .19), (.215, -.005, .03)], .015, 'preto')
    elif quem == 'athena':
        calota(m, .211, .0, .105); bola(.095, 0, -.1, .24, m, seg=28); torno([(.06, 0), (.075, .012), (.06, .024)], 'cor_athena', 0, -.075, .18)
        for sd in (-1, 1): bola(.014, sd*.2, .01, -.07, 'ouro', seg=14)
    else:
        calota(m, .205, .05, .12); torno([(.0, .0), (.0, .0)], m) if False else None
        # barba
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=28, radius=.204)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.y < -.02 or v.co.z > -.045 or (v.co.z > -.105 and abs(v.co.x) < .05)], context='VERTS')
        me = bpy.data.meshes.new('barba'); bm.to_mesh(me); bm.free(); o = _obj('barba', me, m); s = o.modifiers.new('s', 'SOLIDIFY'); s.thickness = .02; s.offset = -1
def oculos(m, redondo=False):
    for sd in (-1, 1):
        N = 24; k = .046; tubo([(sd*.07+k*math.cos(2*math.pi*i/N)*(1 if redondo else 1.12), .205-.004*abs(math.cos(2*math.pi*i/N)), k*math.sin(2*math.pi*i/N)*(1 if redondo else .82)) for i in range(N)], .006, m, fecha=True, res=2)
        tubo([(sd*.118, .2, .008), (sd*.18, .12, .012), (sd*.2, .0, .0)], .005, m)
    tubo([(-.025, .207, .006), (0, .211, .012), (.025, .207, .006)], .005, m)

# — câmera e render —
def camera_iso(alvo=(0, 0, .6), larg=20, az=-45, el=35.264, dist=60):
    c = bpy.data.cameras.new('cam'); c.type = 'ORTHO'; c.ortho_scale = larg; c.clip_end = 300; o = bpy.data.objects.new('cam', c); bpy.context.scene.collection.objects.link(o)
    a, e = math.radians(az), math.radians(el); d = Vector((math.cos(a)*math.cos(e), math.sin(a)*math.cos(e), math.sin(e))); o.location = Vector(alvo)+d*dist; o.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler(); bpy.context.scene.camera = o; return o
def camera(de, para, mm=35, f=None, foco=None):
    c = bpy.data.cameras.new('cam'); c.lens = mm; c.clip_end = 2000; o = bpy.data.objects.new('cam', c); bpy.context.scene.collection.objects.link(o); o.location = de; o.rotation_euler = (Vector(para)-Vector(de)).to_track_quat('-Z', 'Y').to_euler(); bpy.context.scene.camera = o
    if f: c.dof.use_dof = True; c.dof.aperture_fstop = f; c.dof.focus_distance = (Vector(foco or para)-Vector(de)).length
    return o
def mundo(cor='#ffffff', f=1.0, exr=None, giro=0):
    w = bpy.data.worlds.new('w'); bpy.context.scene.world = w; w.use_nodes = True; n = w.node_tree.nodes; l = w.node_tree.links; bg = n.get('Background') or n.new('ShaderNodeBackground')
    bg.inputs[0].default_value = hexa(cor); bg.inputs[1].default_value = f
    if exr:
        t = n.new('ShaderNodeTexEnvironment'); t.image = bpy.data.images.load(os.path.join(bpy.utils.resource_path('LOCAL'), 'datafiles/studiolights/world', exr+'.exr')); tc = n.new('ShaderNodeTexCoord'); mp = n.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value[2] = math.radians(giro); l.new(tc.outputs['Generated'], mp.inputs[0]); l.new(mp.outputs[0], t.inputs[0]); l.new(t.outputs[0], bg.inputs[0])
    if not any(x.type == 'OUTPUT_WORLD' for x in n): l.new(bg.outputs[0], n.new('ShaderNodeOutputWorld').inputs[0])
    return w
def render(saida, w=1600, h=1000, amostras=64, look='AgX - Medium High Contrast', exp=0, transparente=False):
    s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.device = 'CPU'; s.cycles.samples = min(amostras, 36); s.cycles.use_denoising = True; s.cycles.denoiser = 'OPENIMAGEDENOISE'; s.cycles.use_adaptive_sampling = True; s.cycles.adaptive_threshold = .02
    s.cycles.max_bounces = 8; s.cycles.diffuse_bounces = 4; s.cycles.glossy_bounces = 4; s.cycles.transmission_bounces = 8; s.cycles.sample_clamp_indirect = 6; s.cycles.caustics_reflective = s.cycles.caustics_refractive = False
    s.render.resolution_x = w; s.render.resolution_y = h; s.render.resolution_percentage = 100; s.render.film_transparent = transparente; s.render.filepath = saida; s.render.image_settings.file_format = 'PNG'
    s.view_settings.view_transform = 'AgX'; s.view_settings.look = look; s.view_settings.exposure = exp
    bpy.ops.render.render(write_still=True)
def projetar(pontos):
    from bpy_extras.object_utils import world_to_camera_view as w
    bpy.context.view_layer.update(); s = bpy.context.scene
    return {k: [round(c, 4) for c in w(s, s.camera, Vector(p))[:2]] for k, p in pontos.items()}
