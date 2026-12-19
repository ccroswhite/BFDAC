"""Watch tub1_hand.kicad_pcb and snapshot every save into backups/.
Run: python utils/watch_tub1_hand.py   (leave running during placement sessions)
"""
import os, time, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "..", "hw", "kicad_tub1_hand", "tub1_hand.kicad_pcb")
BAK = os.path.join(HERE, "..", "hw", "kicad_tub1_hand", "backups")
os.makedirs(BAK, exist_ok=True)

last_mtime = 0
print("watching", PCB)
while True:
    try:
        m = os.path.getmtime(PCB)
        if m != last_mtime:
            last_mtime = m
            time.sleep(1)                       # let the write finish
            dst = os.path.join(BAK, "tub1_hand_" + time.strftime("%Y%m%d_%H%M%S") + ".kicad_pcb")
            shutil.copy2(PCB, dst)
            print("snapshotted ->", os.path.basename(dst))
    except FileNotFoundError:
        pass
    time.sleep(2)
