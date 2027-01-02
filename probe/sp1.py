import subprocess
L=open("probe/sp1.log","w")
for c in ("depth.py co hearings","check.py"):
    r=subprocess.run("python scripts/states/"+c,shell=True,capture_output=True,text=True); L.write(f"## {c} exit {r.returncode}\n"+"\n".join(l for l in r.stdout.split("\n") if not l.startswith("ok") or "co " in l[:9])[-2500:]+(r.stderr[-1500:] if r.returncode else "")+"\n"); L.flush()
