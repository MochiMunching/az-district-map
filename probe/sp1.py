import subprocess,re,sys
sys.path.insert(0,"scripts/states")
from util import get
L=open("probe/sp1.log","w")
r=subprocess.run("python scripts/states/depth.py co depth",shell=True,capture_output=True,text=True); L.write(r.stdout+r.stderr[-1500:])
t=get("https://leg.colorado.gov/agenda/committee/2026121015345721").text; i=t.find("Scheduled Items"); L.write(re.sub(r"\n\s*\n+","\n",t[i-200:i+5000]))
