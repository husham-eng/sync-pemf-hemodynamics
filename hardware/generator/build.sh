#!/usr/bin/env bash
# Regenerate the EMPULSE controller KiCad project from design.py (KiCad 7.x with its Python pcbnew module, scipy, numpy).
# usage: bash build.sh WORKDIR
set -euo pipefail
W=${1:-build}; HERE=$(cd "$(dirname "$0")" && pwd); mkdir -p "$W"
cp "$HERE/../kicad/empulse_controller.kicad_pro" "$HERE/../kicad/fp-lib-table" "$HERE/../kicad/sym-lib-table" "$W/"   # net classes + library tables
cp -r "$HERE/../kicad/empulse.pretty" "$W/"
cd "$HERE"
python3 gen_sch.py "$W/empulse_controller.kicad_sch"                     # schematic + empulse.kicad_sym
kicad-cli sch export netlist -o "$W/net.net" "$W/empulse_controller.kicad_sch"
python3 checknet.py "$W/net.net"                                            # must report 0 errors
python3 gen_pcb.py "$W/empulse_controller.kicad_pcb"                       # outline + placement + nets
python3 iterate.py "$W"                                                     # grid A* autorouter with rip-up priority; prints BEST
BEST=$(ls -t "$W"/routed_*.kicad_pcb | head -1)
python3 finish.py "$BEST" "$W/empulse_controller.kicad_pcb"                # GND pours on both layers + fill
kicad-cli pcb export gerbers -o "$W/gerbers/" --layers F.Cu,B.Cu,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts "$W/empulse_controller.kicad_pcb"
kicad-cli pcb export drill -o "$W/gerbers/" --format excellon --excellon-separate-th "$W/empulse_controller.kicad_pcb"
python3 gen_bom.py "$W/BOM.csv"
python3 render_pcb.py "$W/empulse_controller.kicad_pcb" "$W/img"
python3 draw_concept.py "$W/img"
echo "done -> $W  (open empulse_controller.kicad_pro in KiCad and run DRC before ordering)"
