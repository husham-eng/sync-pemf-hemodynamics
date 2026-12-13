import pcbnew, sys, json, os
SRC,OUT=sys.argv[1],sys.argv[2]
b=pcbnew.LoadBoard(SRC)
gnd=b.FindNet('GND')
bb=b.GetBoardEdgesBoundingBox()
for L in (pcbnew.F_Cu,pcbnew.B_Cu):
    z=pcbnew.ZONE(b); z.SetLayer(L); z.SetNet(gnd)
    ol=z.Outline(); ol.NewOutline()
    m=pcbnew.FromMM(0.5)
    for x,y in [(bb.GetX()+m,bb.GetY()+m),(bb.GetRight()-m,bb.GetY()+m),(bb.GetRight()-m,bb.GetBottom()-m),(bb.GetX()+m,bb.GetBottom()-m)]:
        ol.Append(x,y)
    z.SetLocalClearance(pcbnew.FromMM(0.35)); z.SetMinThickness(pcbnew.FromMM(0.3))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL); z.SetThermalReliefGap(pcbnew.FromMM(0.4)); z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.6))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    b.Add(z)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(OUT)
