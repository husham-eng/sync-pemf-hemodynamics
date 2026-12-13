import pcbnew, sys, os
from design import COMPONENTS
OUT=sys.argv[1]; PRJ=os.path.dirname(OUT)
FPROOT='/usr/share/kicad/footprints'
W,H=135,115
POS={
 'J1':(13,8,0),'F1':(25,9,0),'D1':(43,9,0),'J2':(64,8,0),'J3':(80,8,0),'C1':(100,9,0),'J5':(116,8,0),
 'U2':(14,24,0),'C2':(26,24,0),'C3':(33,24,0),'R1':(40,21,0),'D2':(51,21,0),
 'R22':(58,21,0),'R23':(58,25,0),'C8':(70,23,0),'D4':(98,22,0),
 'J4':(6,33,0),'U3':(15,38,0),'C4':(27,38,90),'R2':(32,36,0),'R3':(32,40,0),'R4':(32,44,0),'R5':(32,48,0),
 'R6':(14,57,0),'R7':(14,61,0),'D3':(14,65,0),
 'Q1':(45,40,0),'R8':(45,48,0),'R9':(45,52,0),
 'J6':(6,64,90),'J7':(6,86,90),'K1':(20,104,90),'Q2':(42,84,0),'R10':(40,72,0),'R11':(40,76,0),'D5':(30,64,0),
 'U1':(68,38,0),
 'J8':(60,108,0),'R12':(58,100,90),'C5':(63,100,90),
 'J9':(73,108,0),'R13':(70,100,90),'R14':(74,100,90),'C6':(78,100,90),
 'J10':(86,108,0),'R15':(83,100,90),'R16':(87,100,90),'C7':(91,100,90),
 'J11':(99,108,0),'J12':(112,108,0),'R17':(100,100,90),
 'J15':(128,86,0),
 'J13':(106,38,0),'JP1':(112,60,0),'J14':(126,60,0),'J16':(126,38,0),'R18':(113,40,90),'R19':(117,40,90),
 'R20':(100,66,0),'J17':(126,70,0),'R21':(100,74,0),'D6':(114,74,0),
 'H1':(4.2,4.2,0),'H2':(W-4.2,4.2,0),'H3':(4.2,H-4.2,0),'H4':(W-4.2,H-4.2,0),
}
b=pcbnew.BOARD()
nets={}
def net(n):
    if n not in nets:
        ni=pcbnew.NETINFO_ITEM(b,n); b.Add(ni); nets[n]=ni
    return nets[n]
for c in COMPONENTS:
    lib,name=c['fp'].split(':')
    path=os.path.join(PRJ,'empulse.pretty') if lib=='EMPULSE' else os.path.join(FPROOT,lib+'.pretty')
    fp=pcbnew.FootprintLoad(path,name)
    assert fp, c['fp']
    fp.SetReference(c['ref']); fp.SetValue(c['value'])
    fp.SetFPID(pcbnew.LIB_ID(lib,name))
    b.Add(fp)
    x,y,r=POS[c['ref']]
    fp.SetPosition(pcbnew.VECTOR2I_MM(x,y)); fp.SetOrientationDegrees(r)
    for pad in fp.Pads():
        n=c['pins'].get(pad.GetNumber())
        if n: pad.SetNet(net(n))
    fp.Reference().SetTextSize(pcbnew.VECTOR2I_MM(1,1)); fp.Reference().SetTextThickness(pcbnew.FromMM(0.15))
# outline
pts=[(0,0),(W,0),(W,H),(0,H),(0,0)]
for (x1,y1),(x2,y2) in zip(pts,pts[1:]):
    s=pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(pcbnew.VECTOR2I_MM(x1,y1)); s.SetEnd(pcbnew.VECTOR2I_MM(x2,y2))
    s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(pcbnew.FromMM(0.1)); b.Add(s)
def text(t,x,y,size=1.5,layer=pcbnew.F_SilkS):
    tx=pcbnew.PCB_TEXT(b); tx.SetText(t); tx.SetPosition(pcbnew.VECTOR2I_MM(x,y)); tx.SetLayer(layer)
    tx.SetTextSize(pcbnew.VECTOR2I_MM(size,size)); tx.SetTextThickness(pcbnew.FromMM(size*0.15)); b.Add(tx)
text('EMPULSE controller v1.0',42,29.3,1.3)
text('Research prototype - not for use on people',42,31.4,0.8)
b.Save(OUT)
print('saved',len(COMPONENTS))
