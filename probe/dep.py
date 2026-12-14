import csv, io, zipfile, requests, json, gzip, collections
z=zipfile.ZipFile(io.BytesIO(requests.get("https://phoenixopendata.com/dataset/3eae9a4a-98b9-40c8-8df7-8c00c1756235/resource/28ccc0a5-49c8-495c-b91f-193de5ce2cb7/download/googletransit.zip",timeout=300).content))
rd=lambda n: csv.DictReader(io.TextIOWrapper(z.open(n),"utf-8-sig"))
trips={t["trip_id"]:(t["route_id"],t["service_id"],t.get("trip_headsign","")) for t in rd("trips.txt")}
st=collections.defaultdict(list)
for x in rd("stop_times.txt"):
    t=x["departure_time"] or x["arrival_time"]
    if t: h,m,s=map(int,t.split(":")); st[x["trip_id"]].append((int(x["stop_sequence"]),x["stop_id"],h*60+m))
pats={}; trips_by=collections.defaultdict(list)
for tid,l in st.items():
    l.sort(); start=l[0][2]; key=(trips[tid][0],trips[tid][2],tuple((s,t-start) for _,s,t in l))
    pid=pats.setdefault(key,len(pats)); trips_by[pid].append((trips[tid][1],start))
print("trips",len(st),"timing patterns",len(pats), "stop entries", sum(len(k[2]) for k in pats))
stoppat=collections.Counter(k[1] for k in pats)
obj={"p":[[k[0],k[1],[s for s,_ in k[2]],[o for _,o in k[2]]] for k in pats],"t":{str(p):v for p,v in trips_by.items()}}
b=json.dumps(obj,separators=(",",":")).encode(); print("raw",len(b),"gz",len(gzip.compress(b)))
