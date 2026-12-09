# Methods — Lumped-parameter model of the lower-limb arterial tree

*(Draft text for the manuscript. Adjust numbering of equations/figures to the paper.)*

## Model structure
Hemodynamics of one lower limb were simulated with a zero-dimensional (lumped-parameter) network model of the arterial tree from the common iliac artery to the three crural arteries (common iliac, internal iliac, external iliac, common femoral, profunda femoris, superficial femoral (SFA), popliteal, anterior tibial, posterior tibial and peroneal arteries; Fig. 1). Each arterial segment of radius *r* and length *l* was represented by a viscous resistance R = 8μl/(πr⁴), an inertance L = ρl/(πr²) and a compliance C = πr²l/(ρc²), where ρ = 1060 kg m⁻³, μ = 3.5 mPa s and c = 8 m s⁻¹ is the pulse-wave velocity. Each terminal vascular bed (pelvis, thigh and the three crural beds) was represented by a three-element Windkessel R₁–(C_b ∥ R₂) draining to a venous pressure of 5 mmHg, with R₁ equal to the characteristic impedance ρc/(πr²) of the feeding artery and C_b = τ_b/(R₁+R₂), τ_b = 0.3 s. Resting segment dimensions and target flows (pelvis 200, thigh 190, crural 25/30/20 mL min⁻¹) were taken as typical adult values, and R₁+R₂ of each bed was calibrated on the healthy limb so that the mean model flows matched these targets. The proximal boundary condition was a periodic iliac pressure waveform (130/80 mmHg, 70 beats min⁻¹). The resulting system of 25 ordinary differential equations was integrated with an adaptive LSODA solver (relative tolerance 10⁻⁶); results were analysed after 10 warm-up cycles over the following 6 cycles, once a periodic steady state had been reached.

## Peripheral arterial disease case
Stenosis of the SFA was modelled with the Young–Tsai pressure-drop relation, ΔP = (K_v μ/D₀)U + (K_t ρ/2)(A₀/A_s − 1)²|U|U + K_u ρ L_s dU/dt, with K_v = 32(L_s/D₀)(A₀/A_s)², K_t = 1.52 and K_u = 1.2, where U is the mean velocity in the unobstructed lumen. The reference PAD case was a 75 % diameter reduction over 3 cm, which yielded a resting ankle-to-inlet systolic pressure ratio of 0.64 (healthy limb 1.13), consistent with moderate disease. Severity was varied from 0 to 85 %.

## Vasodilation input
The magnetic-field effect itself was **not** modelled. Instead, the experimentally measured fractional diameter increase δ of the resistance vessels was imposed on the distal (R₂) resistance of the treated crural beds, R₂(t) = R₂,₀/(1 + δ(t))⁴, which follows from Poiseuille's law. Four delivery patterns were compared: (i) tonic, δ(t) = δ_max; (ii) cardiac-synchronised, one sin²-shaped dilation pulse of peak δ_max and width 30 % of the cardiac period per beat, starting at a fixed phase φ; (iii) worst-phase synchronisation; and (iv) unsynchronised delivery, represented by the average over uniformly distributed start phases (equivalent to pulses that drift randomly relative to the heartbeat, with an identical number of pulses). δ_max was varied from 0 to 15 % and φ over the whole cycle. A first-order vascular response, τ_v dδ/dt = δ_cmd − δ, with τ_v from 0 to 5 s, was used to test how slowly responding vessels affect the benefit of synchronisation. A measured dilation-versus-phase profile can be supplied directly in place of the idealised pulse.

## Outcome measures
Mean crural (calf) flow; ankle systolic pressure and its ratio to the inlet systolic pressure (ABI-like index); calf vascular resistance (mean popliteal pressure minus venous pressure, divided by calf flow; mmHg s mL⁻¹); mean trans-stenotic pressure drop; and wall shear stress τ_w = 4μQ/(πr³) in the SFA, the stenotic throat, the popliteal and posterior tibial arteries. Changes are reported relative to the untreated limb with the same stenosis.

## Limitations
The 0D formulation does not resolve wave propagation in detail, three-dimensional post-stenotic flow, or metabolic and myogenic autoregulation; inlet pressure is prescribed, so cardiac output does not adapt; wall shear stress is a Poiseuille estimate that underestimates peak values in pulsatile flow; geometry is generic rather than patient-specific. The model translates a measured vasodilation into hemodynamic consequences and cannot by itself demonstrate a biological effect of the magnetic field.

## Software availability
The model is written in Python 3 (NumPy, SciPy, Matplotlib) and released as open source; all figures are reproduced by `run_study.py`.

## Key results (default parameters) — for the Results section
- Tonic 10 % arteriolar dilation reduced calf vascular resistance by 29 % and increased calf flow by 40 % (healthy) and 30 % (PAD); popliteal mean wall shear stress rose by the same proportion.
- In the PAD limb, distal dilation lowered ankle systolic pressure by 8 % at δ = 10 %, because the larger flow increased the trans-stenotic pressure drop; the flow gain fell from 40 % without stenosis to 13 % at 85 % stenosis.
- For pulsed dilation, the most effective timing was a pulse starting at ≈0.25 of the cycle (systolic pressure peak). Relative to random timing, synchronisation increased the flow gain from 5.9 % to 8.8 % in the healthy limb but only from 4.8 % to 5.2 % in the PAD limb, where the stenosis damps the pressure pulse. The advantage practically vanished for vascular response time constants above ≈0.5 s.

## Suggested references
- Young DF, Tsai FY. Flow characteristics in models of arterial stenoses. II. Unsteady flow. *J Biomech* 1973;6:547–559.
- Westerhof N, Lankhaar JW, Westerhof BE. The arterial Windkessel. *Med Biol Eng Comput* 2009;47:131–141.
- Shi Y, Lawford P, Hose R. Review of zero-D and 1-D models of blood flow in the cardiovascular system. *Biomed Eng Online* 2011;10:33.
- Melis A. Gaussian process emulators for 1D vascular models (openBF). PhD thesis, University of Sheffield, 2017 — for optional 1D cross-validation.

*(Please verify every reference against the original before submission.)*
