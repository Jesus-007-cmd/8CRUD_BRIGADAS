"""Arranca las dos páginas en este equipo, solo en la interfaz local."""
from pathlib import Path
import subprocess, sys, time
base=Path(__file__).resolve().parent
cmds=([sys.executable,"-m","http.server","8768","--bind","127.0.0.1","--directory",str(base)],[sys.executable,str(base/"tools"/"plantillas"/"plantillas.py")])
procs=[]
try:
 for cmd in cmds:procs.append(subprocess.Popen(cmd,cwd=base))
 print("Recorridos: http://127.0.0.1:8768/  |  Plantillas: http://127.0.0.1:8765/",flush=True)
 while all(p.poll() is None for p in procs):time.sleep(.4)
finally:
 for p in procs:
  if p.poll() is None:p.terminate()
 for p in procs:p.wait(timeout=4)
