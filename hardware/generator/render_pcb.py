import pcbnew, sys, math, html
PCB, OUTDIR = sys.argv[1], sys.argv[2]
b=pcbnew.LoadBoard(PCB)
bb=b.GetBoardEdgesBoundingBox()
X0,Y0=pcbnew.ToMM(bb.GetX()),pcbnew.ToMM(bb.GetY()); W,H=pcbnew.ToMM(bb.GetWidth()),pcbnew.ToMM(bb.GetHeight())
mm=pcbnew.ToMM
M=4
def P(v,mirror=False):
    x=mm(v.x)-X0; y=mm(v.y)-Y0
    return ((W-x) if mirror else x)+M, y+M
def shape_svg(s,color,mirror,width=None,fill='none'):
    st=s.GetShape(); w=width if width is not None else max(mm(s.GetWidth()),0.12)
    if st==pcbnew.SHAPE_T_SEGMENT:
        (x1,y1),(x2,y2)=P(s.GetStart(),mirror),P(s.GetEnd(),mirror)
        return f'<line x1="{x1:.3f}" y1="{y1:.3f}" x2="{x2:.3f}" y2="{y2:.3f}" stroke="{color}" stroke-width="{w:.3f}" stroke-linecap="round"/>'
    if st==pcbnew.SHAPE_T_RECT:
        (x1,y1),(x2,y2)=P(s.GetStart(),mirror),P(s.GetEnd(),mirror)
        return f'<rect x="{min(x1,x2):.3f}" y="{min(y1,y2):.3f}" width="{abs(x2-x1):.3f}" height="{abs(y2-y1):.3f}" stroke="{color}" stroke-width="{w:.3f}" fill="{fill}"/>'
    if st==pcbnew.SHAPE_T_CIRCLE:
        (cx,cy)=P(s.GetCenter(),mirror); r=mm(s.GetRadius())
        return f'<circle cx="{cx:.3f}" cy="{cy:.3f}" r="{r:.3f}" stroke="{color}" stroke-width="{w:.3f}" fill="{fill}"/>'
    if st==pcbnew.SHAPE_T_ARC:
        (x1,y1)=P(s.GetStart(),mirror);(xm,ym)=P(s.GetArcMid(),mirror);(x2,y2)=P(s.GetEnd(),mirror); r=mm(s.GetRadius())
        cross=(xm-x1)*(y2-y1)-(ym-y1)*(x2-x1)
        large=0; sweep=1 if cross<0 else 0
        # decide large arc via angle
        ang=abs(s.GetArcAngle().AsDegrees()) if hasattr(s,'GetArcAngle') else 90
        large=1 if ang>180 else 0
        return f'<path d="M{x1:.3f},{y1:.3f} A{r:.3f},{r:.3f} 0 {large} {sweep} {x2:.3f},{y2:.3f}" stroke="{color}" stroke-width="{w:.3f}" fill="none"/>'
    if st==pcbnew.SHAPE_T_POLY:
        poly=s.GetPolyShape(); out=''
        for i in range(poly.OutlineCount()):
            ol=poly.Outline(i); pts=' '.join('%.3f,%.3f'%P(ol.CPoint(k),mirror) for k in range(ol.PointCount()))
            out+=f'<polygon points="{pts}" stroke="{color}" stroke-width="{w:.3f}" fill="{fill if fill!="none" else color}"/>'
        return out
    return ''
def pad_svg(p,mirror,cu='#d4a84a',hole='#1a1a1a'):
    (cx,cy)=P(p.GetPosition(),mirror); sx,sy=mm(p.GetSize().x),mm(p.GetSize().y)
    ang=p.GetOrientation().AsDegrees(); sh=p.GetShape(); o=''
    if mirror: ang=-ang
    if sh==pcbnew.PAD_SHAPE_CIRCLE: o=f'<circle cx="{cx:.3f}" cy="{cy:.3f}" r="{sx/2:.3f}" fill="{cu}"/>'
    else:
        rx=min(sx,sy)/2 if sh==pcbnew.PAD_SHAPE_OVAL else (min(sx,sy)*0.15 if sh==pcbnew.PAD_SHAPE_ROUNDRECT else 0)
        o=f'<rect x="{cx-sx/2:.3f}" y="{cy-sy/2:.3f}" width="{sx:.3f}" height="{sy:.3f}" rx="{rx:.3f}" fill="{cu}" transform="rotate({-ang:.1f} {cx:.3f} {cy:.3f})"/>'
    if p.GetDrillSize().x>0:
        o+=f'<circle cx="{cx:.3f}" cy="{cy:.3f}" r="{mm(p.GetDrillSize().x)/2:.3f}" fill="{hole}"/>'
    return o
def render(side, assembled, fn):
    mirror = side=='B'
    CU=pcbnew.F_Cu if side=='F' else pcbnew.B_Cu
    SILK=pcbnew.F_SilkS if side=='F' else pcbnew.B_SilkS
    o=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{(W+2*M)*14:.0f}" height="{(H+2*M)*14:.0f}" viewBox="0 0 {W+2*M:.2f} {H+2*M:.2f}">',
       f'<rect x="0" y="0" width="{W+2*M}" height="{H+2*M}" fill="#ffffff"/>',
       f'<rect x="{M}" y="{M}" width="{W}" height="{H}" rx="1.5" fill="#0f5132"/>']
    for z in b.Zones():
        if z.GetLayer()!=CU: continue
        fp=z.GetFilledPolysList(CU)
        for i in range(fp.OutlineCount()):
            ol=fp.Outline(i); pts=' '.join('%.3f,%.3f'%P(ol.CPoint(k),mirror) for k in range(ol.PointCount()))
            o.append(f'<polygon points="{pts}" fill="#18744a"/>')
            for h in range(fp.HoleCount(i)):
                hl=fp.Hole(i,h); pts=' '.join('%.3f,%.3f'%P(hl.CPoint(k),mirror) for k in range(hl.PointCount()))
                o.append(f'<polygon points="{pts}" fill="#0f5132"/>')
    for t in b.GetTracks():
        if t.GetClass()=='PCB_VIA':
            (cx,cy)=P(t.GetPosition(),mirror); o.append(f'<circle cx="{cx:.3f}" cy="{cy:.3f}" r="{mm(t.GetWidth())/2:.3f}" fill="#2a8a5c"/><circle cx="{cx:.3f}" cy="{cy:.3f}" r="{mm(t.GetDrillValue())/2:.3f}" fill="#111"/>')
        elif t.GetLayer()==CU:
            (x1,y1),(x2,y2)=P(t.GetStart(),mirror),P(t.GetEnd(),mirror)
            o.append(f'<line x1="{x1:.3f}" y1="{y1:.3f}" x2="{x2:.3f}" y2="{y2:.3f}" stroke="#2a8a5c" stroke-width="{mm(t.GetWidth()):.3f}" stroke-linecap="round"/>')
    for fpt in b.GetFootprints():
        for p in fpt.Pads(): o.append(pad_svg(p,mirror))
    for fpt in b.GetFootprints():
        for g in fpt.GraphicalItems():
            if g.GetClass() in ('PCB_SHAPE','FP_SHAPE') and g.GetLayer()==SILK: o.append(shape_svg(g,'#f2f2f2',mirror))
        if not assembled or side=='B':
            r=fpt.Reference()
            if r.IsVisible() and not fpt.GetReference().startswith('H'):
                (x,y)=P(r.GetPosition(),mirror)
                o.append(f'<text x="{x:.2f}" y="{y+0.4:.2f}" font-family="DejaVu Sans" font-size="1.2" fill="#f2f2f2" text-anchor="middle">{html.escape(fpt.GetReference())}</text>')
    for d in b.GetDrawings():
        if d.GetClass()=='PCB_TEXT' and d.GetLayer()==SILK:
            (x,y)=P(d.GetPosition(),mirror); sz=mm(d.GetTextSize().y)
            o.append(f'<text x="{x:.2f}" y="{y+sz*0.4:.2f}" font-family="DejaVu Sans" font-size="{sz*1.1:.2f}" fill="#f2f2f2" text-anchor="middle">{html.escape(d.GetText())}</text>')
    if assembled and side=='F':
        for fpt in b.GetFootprints():
            ref=fpt.GetReference()
            if ref.startswith('H'): continue
            fab=[g for g in fpt.GraphicalItems() if g.GetClass() in ('PCB_SHAPE','FP_SHAPE') and g.GetLayer()==pcbnew.F_Fab]
            col='#3a3a3a'
            if ref.startswith('R'): col='#c9b48a'
            if ref.startswith('C'): col='#3d6fb6'
            if ref.startswith('J') and 'Screw' in str(fpt.GetFPID().GetLibItemName()) or ref in ('J1','J2','J3','J5','J6','J7'): col='#2e7d32'
            if ref=='K1': col='#1f4e9c'
            if ref=='U1': col='#202020'
            if ref.startswith('D'): col='#444'
            if ref in('J8','J9','J10','J11','J12'): col='#efefe6'
            for g in fab:
                if g.GetShape() in (pcbnew.SHAPE_T_RECT,pcbnew.SHAPE_T_CIRCLE,pcbnew.SHAPE_T_POLY):
                    o.append(shape_svg(g,'#00000055',False,0.15,col).replace('fill="'+col+'"',f'fill="{col}" fill-opacity="0.92"'))
            if not fab:
                cb=fpt.GetBoundingBox(False,False); (x1,y1)=P(cb.GetOrigin()); 
                o.append(f'<rect x="{x1:.2f}" y="{y1:.2f}" width="{mm(cb.GetWidth()):.2f}" height="{mm(cb.GetHeight()):.2f}" fill="{col}" fill-opacity="0.9" rx="0.6"/>')
            # outline-only fab (segments): fill bounding box of fab
            if fab and all(g.GetShape()==pcbnew.SHAPE_T_SEGMENT for g in fab):
                xs=[];ys=[]
                for g in fab:
                    for v in (g.GetStart(),g.GetEnd()): x,y=P(v); xs.append(x); ys.append(y)
                o.append(f'<rect x="{min(xs):.2f}" y="{min(ys):.2f}" width="{max(xs)-min(xs):.2f}" height="{max(ys)-min(ys):.2f}" fill="{col}" fill-opacity="0.92" rx="0.5"/>')
            (cx,cy)=P(fpt.GetPosition()); cbb=fpt.GetBoundingBox(False,False); (bx,by)=P(cbb.Centre())
            lbl=ref if ref!='U1' else 'ESP32-DevKitC'
            o.append(f'<text x="{bx:.2f}" y="{by:.2f}" font-family="DejaVu Sans" font-size="{2.2 if ref=="U1" else 1.25}" fill="#ffffff" text-anchor="middle" font-weight="bold">{lbl}</text>')
            if ref not in ('U1',):
                o.append(f'<text x="{bx:.2f}" y="{by+1.5:.2f}" font-family="DejaVu Sans" font-size="0.9" fill="#ffffffcc" text-anchor="middle">{html.escape(fpt.GetValue()[:16])}</text>')
    o.append('</svg>'); open(fn,'w').write('\n'.join(o))
import os
render('F',False,os.path.join(OUTDIR,'pcb_top_bare.svg'))
render('B',False,os.path.join(OUTDIR,'pcb_bottom_bare.svg'))
render('F',True,os.path.join(OUTDIR,'pcb_top_assembled.svg'))
