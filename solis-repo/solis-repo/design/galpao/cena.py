"""A sala montada: o prédio, o Solis no meio e tudo que ele e os agentes usam. Metros; entrada em y=0, janelão em y=17."""
from nucleo import *; import arq,luz,pecas as P,moveis as F
G=math.radians; D=-math.pi/2; E_=math.pi/2          # D: encostado na direita, E_: na esquerda
def centro():
    P.bancada((.15,8.7,0)); P.solis((.15,9.0,2.78),4.99,.64)
    F.quadro(3.9,2.7,(.2,8.6,.013),P.foto('tapete','tapete.png',.97),(-math.pi/2,0,G(3))); caixa(3.92,2.72,.01,(.2,8.6,.006),'la',.003,(0,0,G(3)))
    z=.92; T=lambda n,x,y,r=0,**k:obj(n,(x,y,z),G(r),**k)
    T('industrial_microscope',-.55,9.0,150); T('circuit_board',.05,8.75,14); T('retro_multimeter',.42,9.02,-20); T('hand_plane_no4',-1.15,8.95,30); T('small_oil_can_01',-1.36,8.7,200); T('magnifying_glass_01',.02,8.36,0,rot=(-math.pi/2,0,G(40))); T('seadogs_compass',.72,8.5,-24); T('brass_blowtorch',-.95,8.55,120); T('screwdrivers_02',-.2,8.38,70)
    T('measuring_tape_01',-.62,8.42,60); T('pocket_watch',.55,8.3,0,rot=(-math.pi/2,0,G(20))); T('tea_set_01',1.02,8.38,0,parte='cup_small_01'); T('office_notepads',.95,8.75,12,parte='yellow_pad'); T('stationery_supplies',.86,9.05,0,parte=['pencilcup','pencil_new','pen_fancy','pencil_used'],rot=(0,0,0)) if 0 else None
    P.quadro(.44,.31,(.36,8.38,.946),P.foto('caderno','caderno.png',.85),(-math.pi/2,0,G(9))); caixa(.45,.32,.022,(.36,8.38,.934),'nogueira',.004,(0,0,G(9)))
    P.pilha((1.42,9.02,z),5,3); P.pilha((-1.3,9.1,z),3,9); obj('bench_vice_01',(-1.42,8.27,z),G(-90),s=.9)
    P.braco((1.12,9.12,z),(.45,8.5,z),w=70); P.braco((-1.02,9.12,z),(-.4,8.6,z),w=60)
    for i,(r,x,y) in enumerate(((.13,-.02,9.08),(.10,.2,9.1))): o=P.aro(r,.014,.005,'latao'); o.rotation_euler=(0,0,0); o.location=(x,y,z+.012+.012*i)      # anéis de uma peça pela metade
    obj('metal_stool_01',(.35,7.55,0),G(20),s=.86); obj('wooden_stool_01',(-1.0,7.65,0),G(50),s=1.25); obj('bar_chair_round_01',(1.35,9.75,0),G(160))
    obj('wooden_crate_02',(-.55,8.75,.385),G(90),s=.62); P.pilha((.35,8.72,.385),4,21); obj('metal_toolbox',(1.0,8.72,.385),G(10),s=.8)
def viver():
    """o canto de sentar: couro velho, tapete, disco tocando"""
    obj('sofa_03',(-4.45,4.0,0),E_,s=.93,tinta=(.92,.80,.72)); obj('mid_century_lounge_chair',(-2.35,5.55,0),G(-28)); obj('Ottoman_01',(-2.0,4.35,0),G(-14),s=.72,tinta=(1.5,1.05,.8)); obj('industrial_coffee_table',(-3.0,3.95,0),G(4),s=.8)
    F.quadro(3.1,2.2,(-3.15,4.2,.012),P.foto('tapete2','tapete.png',.97),(-math.pi/2,0,G(92))); caixa(2.2,3.1,.01,(-3.15,4.2,.005),'la',.003,(0,0,G(2)))
    obj('chess_set',(-2.95,3.95,.512),G(12),s=.75); P.pilha((-3.18,4.2,.512),2,14)
    F.poltrona_pe((-4.75,5.75,0),None,150); obj('vintage_wooden_drawer_01',(-5.0,8.95,0),E_,s=.62); F.tocadiscos((-5.05,9.05,.672),E_); F.discos((-4.98,8.6,.672),16,5,E_); F.discos((-5.0,8.2,0),26,6,E_)
    obj('boombox',(-4.95,5.65,1.0),E_,s=.0001) if 0 else None
def janelas():
    for i,(y,w) in enumerate(arq.JAN): P.radiador((-5.33,y,0),E_)
    B=.952
    obj('potted_plant_02',(-5.35,3.2,B),0,s=.62); obj('potted_plant_04',(-5.3,4.55,B),1); obj('potted_plant_01',(-5.3,6.7,B),2,s=.55); obj('potted_plant_04',(-5.3,7.6,B),2.2,s=.8); obj('vintage_oil_lamp',(-5.3,8.05,B),0,s=.7); obj('potted_plant_02',(-5.32,10.2,B),2,s=.5); obj('watering_can_metal_01',(-5.3,11.2,B),1,s=.9)
    obj('potted_plant_04',(-5.3,13.6,B),.4); obj('wine_bottles_01',(-5.3,14.6,B),0,parte='burgundy'); obj('Camera_01',(-5.28,14.3,B),E_)
    obj('hanging_picture_frame_03',(-5.23,5.6,2.0),E_); obj('vintage_telephone_wall_clock',(-5.2,9.0,1.75),E_); obj('fancy_picture_frame_01',(-5.23,12.4,2.0),E_,s=.62)
    # o janelão: banco comprido, livros, telescópio e as plantas grandes
    ob=caixa(4.6,.5,.07,(-.6,16.62,.5),'tampo',.01)
    for x in (-2.7,-1.3,.1,1.5): caixa(.06,.42,.465,(x,16.62,.232),'ferrov',.006)
    caixa(1.7,.46,.09,(-1.75,16.62,.58),'couroe',.035,seg=4); P.pilha((-.45,16.62,.535),7,31); P.pilha((-.1,16.66,.535),4,32); obj('globo',(0,0,0)) if 0 else None
    obj('marble_bust_01',(1.25,16.66,.535),G(-12),s=.8); obj('dutch_ship_medium',(.55,16.66,.54),G(8),s=.021)
    F.telescopio((-1.35,15.35,0),G(200),26)
    for n,x,y,s in (('d',2.0,16.35,1.15),('c',-3.35,16.35,1.3)): obj('pachira_aquatica_01',(x,y,.2),x,s=s,parte=['bark_'+n,'leaves_'+n]); obj('planter_pot_clay',(x,y,0),0,s=1.6)
    obj('fern_02',(-3.0,15.9,.26),1,parte='_b',s=.8); obj('wicker_basket_01',(-3.0,15.9,.0),0,s=1.0); obj('planter_pot_clay',(-3.0,15.9,.02),0,s=1.1)
def treino():
    F.saco((-3.55,12.4,1.55),4.99); F.barra((-4.15,11.2,0),G(84)); caixa(1.3,2.2,.02,(-3.7,11.9,.01),'preto',.004)
    for r,y,x in ((.225,10.35,-5.1),(.17,10.2,-4.98)): obj_=torno([(.03,0),(r*.55,.0),(r*.6,.012),(r*.86,.012),(r*.9,0),(r,.004),(r,.04),(r*.9,.045),(r*.55,.045),(.03,.045)],(x,y,r),'ferro',56,(0,G(80),0))
def ideias():
    P.lousa((-2.35,14.25,0),G(20)); obj('standing_chalkboard_01',(-4.55,15.4,0),G(38),s=.0001) if 0 else None; obj('wooden_ladder',(-4.75,15.9,0),G(40),s=1.35)
def monitores():
    """a bancada das telas, embaixo do mezanino"""
    x=5.08; Z=(.74,1.32,1.88)
    for y in (9.15,10.7,12.25):
        for dx in (-.22,.24): tubo([(x+dx,y,0),(x+dx,y,2.36)],.019,'ferro',14); cil(.045,.012,(x+dx,y,0),'ferro',20)
        for z in Z: tubo([(x-.22,y,z-.045),(x+.24,y,z-.045)],.016,'ferro',12)
    for z in Z: caixa(.56,3.26,.04,(x,10.7,z-.02),'tampo',.007)
    A=[('a',9.62,0,'rede',.06,1),('b',10.18,0,'term',-.04,1),('a',10.78,0,'sol',0,1.06),('b',11.34,0,'onda',.05,1.05),('a',11.88,0,'codigo',-.1,.96),
       ('b',9.5,1,'barras',.12,1.02),('c',10.12,1,'codigo',.05,.82),('a',10.76,1,'barras',0,1),('b',11.3,1,'rede',-.05,1.06),('b',11.8,1,'term',-.12,1),
       ('b',10.0,2,'onda',.08,.98),('b',11.1,2,'relogio',-.02,1)]
    for k,y,n,i,r,s in A: F.tv(k,(x+.02,y,Z[n]+.001),D+r,i,4.2,s,tinta=(.8,.78,.72) if (y*10)%2>1 else None)
    obj('vintage_spacecraft_instrument',(x,10.55,Z[2]+.001),D+.05); obj('vintage_radio_transceiver',(x+.05,11.72,Z[2]+.001),D,fora='antenna'); obj('cassette_player',(x-.05,9.42,Z[2]+.001),D); obj('cardboard_box_01',(x,9.62,Z[2]+.42) ,1,s=.0001) if 0 else None
    q=random.Random(8)
    for k in range(16):
        y=q.uniform(9.3,12.1); z=q.choice(Z); y2=y+q.uniform(-.5,.5); tubo([(x+.2,y,z+.1),(x+.33,y+.03,z-.02),(x+.36,(y+y2)/2,z*.55),(x+.33,y2,.1),(x+.05,y2+q.uniform(-.2,.2),.012),(x-.4+q.uniform(-.2,.1),y2,.01)],q.choice((.004,.005,.007)),'preto',8,6)
    # a mesa de trabalho virada pra elas
    obj('metal_office_desk',(3.95,10.75,0),E_,tinta=(.62,.66,.60)); obj('mid_century_lounge_chair',(3.02,10.8,0),G(82),s=.94); z=.79
    F.tv('c',(3.98,10.75,z),E_*-1+.0,'term',4.2,.8); obj('desk_lamp_arm_01',(4.1,11.45,z),G(150),tinta=('#04140f','#2d6a55',.0,.75)); obj('office_notepads',(3.75,10.2,z),G(80),parte='yellow_pad'); obj('tea_set_01',(3.7,11.2,z),0,parte='cup_small_02'); obj('clipboard',(3.85,9.98,z),G(-70)); P.pilha((4.15,9.95,z),4,44); obj('portable_cassette_player',(3.72,11.5,z),0,rot=(-math.pi/2,0,1)); luz.mancha((3.98,11.2,1.35),(3.85,10.9,.79),55,'#ffb469',120,.03,.6)
    F.cabos((4.5,9.4,0),4,3,.24); obj('metal_trash_can',(3.4,9.45,0),0,parte='a',s=.62)
def fundo():
    P.arquivo((5.04,14.2,0),D); obj('vintage_grandfather_clock_01',(2.75,16.72,0),0); obj('vintage_cabinet_01',(4.2,16.62,0),0,s=.95); obj('wooden_ladder',(4.35,13.1,0),G(-70),s=.0001) if 0 else None
    obj('ArmChair_01',(3.1,14.9,0),G(38),tinta=('#1a0d08','#7a4a2c',.1,.8)); obj('round_wooden_table_01',(3.75,15.55,0),0,s=.55); obj('brass_candleholders',(3.75,15.6,.55),0,parte='02',s=.8); P.pilha((3.6,15.45,.55),2,51); obj('vintage_suitcase',(2.45,15.9,0),G(70),parte='_01'); P.pilha((4.75,13.05,0),8,61)
    obj('antique_estoc',(5.42,12.72,1.1),0,rot=(0,0,D),s=.0001) if 0 else None
def oficina():
    """perto da entrada, na direita: ferramenta pendurada, furadeira, caixas; embaixo do letreiro velho"""
    F.letreiro((5.487,3.7,3.45),D,4.3); F.ferramentas((5.47,3.35,1.62),D); caixa(.72,2.5,.07,(5.1,3.35,.9),'tampo',.01)
    for y in (2.2,4.5):
        for x in (4.82,5.38): caixa(.08,.08,.87,(x,y,.435),'viga',.008)
    caixa(.6,2.3,.04,(5.1,3.35,.28),'viga',.006)
    obj('old_drill_press',(5.1,2.35,.935),D,s=.95); obj('metal_tool_chest',(5.12,4.2,.935),D); obj('drill_press_01',(5.1,3.0,.935),D,s=.0001) if 0 else None; obj('Drill',(0,0,0)) if 0 else None; obj('oil_tin',(5.25,3.72,.935),2); obj('metal_jerrycan',(5.1,2.6,.3),1); obj('wooden_crate_01',(5.1,3.35,.3),D,s=.9); obj('old_military_crate',(5.1,4.1,.3),D,parte='_a',s=.9)
    obj('worn_metal_rack',(5.12,1.05,0),D,s=1.02); 
    for n,y,z,r,s in (('cardboard_box_01',.85,1.36,.1,.9),('wooden_bucket_01',1.25,1.36,.4,.7),('power_box_01',1.05,.93,0,.8),('boombox',1.05,.5,.1,.9),('portable_searchlight',.8,.93,.3,1),('cardboard_box_01',1.0,1.94,.2,1)): obj(n,(5.12,y,z),D+r,s=s)
    obj('tool_cart',(4.15,5.25,0),G(80),s=.86); obj('wooden_military_crate',(4.4,.45,0),G(6)); obj('wooden_ladder',(4.25,1.6,0),G(20),s=1.2) if 0 else None
    obj('industrial_storage_cart',(4.8,5.9,0),D,s=.0001) if 0 else None; obj('metal_stool_02',(4.35,3.2,0),.3,s=1.25)
    P.braco((5.25,3.05,.935),(4.95,3.4,.935),w=80); obj('security_camera_01',(5.3,6.4,4.0),D+.6)
    F.relogio((-2.35,5.6,3.95),0,4.99)
def cima():
    """o mezanino: livros, cama, uma luz acesa e as plantas que caem pela guarda"""
    z=arq.MEZ
    for k,y in enumerate((8.7,11.05,13.4)): P.estante((5.42,y,z),D,2.25,1.72,4,k+1)
    F.cama((4.2,15.6,z),D); F.poltrona_pe((3.2,16.5,z),None,110); obj('ArmChair_01',(3.0,9.2,z),G(-150),tinta=('#0d1a14','#355646',.1,.8)); F.poltrona_pe((3.75,8.35,z),None,150); obj('side_table_01',(3.6,9.9,z),0,s=.8); P.pilha((3.6,9.9,z+.44),3,71); obj('vintage_suitcase',(4.6,12.2,z),G(20),parte='_02') 
    for i,(y,n,s) in enumerate(((9.3,'_b',.9),(10.5,'_c',.8),(11.8,'_b',1.0),(13.2,'_d',1.1),(14.4,'_c',.9))): obj('fern_02',(arq.MX+.16,y,z+.13),i*2.1,parte=n,s=s); obj('planter_pot_clay',(arq.MX+.2,y,z),i,s=.8)
def lampadas():
    arq.luminaria(4.0,9.4,2.3,2.6,150); arq.luminaria(4.0,12.6,2.3,2.6,170); arq.luminaria(3.6,14.9,2.3,2.6,170); arq.luminaria(4.1,3.4,2.75,5.6,320); arq.luminaria(-2.6,13.2,3.0,5.0,300); arq.luminaria(3.6,11.6,4.75,6.6,260); arq.luminaria(-3.0,4.1,2.9,6.3,170)
def entrada():
    F.montacargas(0); F.espada((3.0,-.92,1.95),math.pi); obj('painted_wooden_cabinet',(3.0,-.6,0),math.pi,tinta=(.75,.72,.62)); obj('katana_stand_01',(2.85,-.6,1.18),math.pi,s=1.5); obj('antique_katana_01',(2.83,-.6,1.36),0,rot=(0,math.pi/2,0),pivo=True,s=.9); obj('korean_public_payphone_01',(1.85,-.8,1.05),math.pi,s=.0001) if 0 else None
    obj('CoffeeCart_01',(-3.6,-.35,0),math.pi,s=.72); obj('ornate_mirror_01',(-3.6,-.9,1.95),math.pi,s=1.3); obj('potted_plant_02',(-5.0,.2,0),1,s=1.25); obj('vintage_suitcase',(4.45,-.5,0),math.pi+.2,parte='_02')
    arq.luminaria(-3.6,.2,2.7,6.0,150)
    for x in (-1.72,1.72): obj('industrial_wall_lamp',(x,-.93,2.15),math.pi,pivo=True); luz.ponto((x,-.78,2.12),26,'#ffbe78',.04)
def canos():
    for z,r,m in ((3.55,.016,'cobre'),(3.62,.012,'ferro')): pass
    tubo([(5.4,.3,0),(5.4,.3,4.4)],.055,'ferro',20); tubo([(-5.38,2.05,0),(-5.38,2.05,4.5)],.03,'cobre',14); tubo([(-5.40,2.2,.0),(-5.40,2.2,4.5)],.018,'ferro',12)
    tubo([(5.42,-.5,4.25),(5.42,7.1,4.25)],.018,'cobre',12); tubo([(5.42,3.4,4.25),(5.42,3.4,3.0)],.012,'ferro',12) if 0 else None
PARTES=(centro,viver,janelas,treino,ideias,monitores,fundo,oficina,cima,lampadas,entrada,canos)
def monta():
    antes('cena.py','moveis.py','arq.py'); arq.monta()
    for f in PARTES: f()
    luz.portais([((-.6,17.02,2.85),(math.pi/2,0,math.pi),4.3,4.2)]+[((-5.52,y,2.5),(0,-math.pi/2,0),3.1,2.5) for y,_ in arq.JAN]+[((-3.45,9.8,6.3),(0,G(26),0),2.4,3.6)])
