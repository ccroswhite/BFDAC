# patch_rescell.py — swap the BJT/cascode cell section for complementary
# driven-resistor cells (FF-driver hybrid, "131gr" exploration arch).
# Per cell: leg_p = 3.3*sel*pwa (high -> vrefd, else parked at vmid);
#           leg_m = 3.3*(1-sel*pwb); each leg -> Ron -> R_cell -> col_p/m.
# Faithful replica of the BJT base-drive logic (binary cells, rest = stream's
# balanced split). Usage: python utils/patch_rescell.py <TAG> [<OUT>]
import re
import sys

LT = r"C:\Users\ccros\Documents\LTspice"
TAG = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else TAG + "r"

lines = open(rf"{LT}\bfdac_cosim{TAG}.cir").read().splitlines()

# head: everything before the replica-ff drive-network marker (line starts '* ===== PASSIVE')
hi = next(i for i, l in enumerate(lines) if 'PASSIVE' in l and '=====' in l)
# keep pwa/pwb window sources + tail (.options onward)
pwa = next(i for i, l in enumerate(lines) if l.startswith('Vpwa'))
sel_end = next(i for i, l in enumerate(lines) if l.startswith('.options'))
windows = [l for l in lines[pwa:sel_end] if l.startswith(('Vpwa', 'Vpwb', 'R_pwa', 'R_pwb', 'Vnsch', 'R_nsch'))]

head = lines[:hi]
out = []
for l in head:
    if l.startswith('V_vg'):
        l = 'V_vg  v_vg  0  DC 1.65   ; rescell: V_VG = V_REF/2'
    elif l.startswith('V_roff') or l.startswith('R_off_'):
        continue                                    # R_off deleted (balanced rest)
    elif l.startswith('R_f_p'):
        l = 'R_f_p  out_p  col_p  124'
    elif l.startswith('R_f_m'):
        l = 'R_f_m  out_m  col_m  124'
    elif l.startswith('V_fr'):
        continue                                    # cascode bias refs not needed
    out.append(l)

out += [
    '',
    '* ===== RESCELL hybrid: FF-driver complementary resistor cells =====',
    '.param RCELL=2210 RON=20 RRAIL=0.001 RMID=0.001',
    'Vvref vrefd_raw 0 DC 3.3',
    'Rrail vrefd_raw vrefd {RRAIL}',
    'Vmid  vmid_raw  0 DC 1.65',
    'Rmid  vmid_raw  vmid  {RMID}',
] + windows + [
    '',
]

for n in range(1, 65):
    sel = rf'C:\Users\ccros\Documents\LTspice\pwl{TAG[:6]}\sel{n:02d}.txt'
    out += [
        f'Vsel{n} sel{n} 0 PWL file="{sel}"',
        f'Rsel{n} sel{n} 0 1Meg',
        f'Bdp{n} dp{n} 0 V={{ (V(sel{n})*V(pwa))>0.5 ? V(vrefd) : V(vmid) }}',
        f'Bdm{n} dm{n} 0 V={{ (1-V(sel{n})*V(pwb))>0.5 ? V(vrefd) : V(vmid) }}',
        f'Rrp{n} dp{n} dpi{n} {{RON}}',
        f'Rcp{n} dpi{n} col_p {{RCELL}}',
        f'Rrm{n} dm{n} dmi{n} {{RON}}',
        f'Rcm{n} dmi{n} col_m {{RCELL}}',
    ]

out += lines[sel_end:]
txt = '\n'.join(out).replace(TAG, OUT).replace(f'pwl{TAG[:6]}', f'pwl{OUT[:6]}')
open(rf"{LT}\bfdac_cosim{OUT}.cir", 'w').write(txt)
print(f'{OUT}: {len(out)} lines, 64 rescells, R_f 270->124, v_vg->1.65, R_off deleted')
