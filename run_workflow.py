import argparse,json,time
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen,Request
p=argparse.ArgumentParser()
p.add_argument("prompt",type=Path,help="ComfyUI API prompt JSON")
p.add_argument("--url",default="http://127.0.0.1:8188")
args=p.parse_args()
u=urlparse(args.url)
if u.scheme!="http" or u.hostname not in ("127.0.0.1","localhost","::1"):
    raise SystemExit("Only use a local ComfyUI HTTP server.")
base=args.url.rstrip("/")
def get(path):
    with urlopen(base+path,timeout=30) as r:return json.load(r)
q=get("/queue")
if q.get("queue_running") or q.get("queue_pending"):raise SystemExit("ComfyUI is busy; try when idle.")
prompt=json.loads(args.prompt.read_text(encoding="utf-8-sig"))
print("Devices:",[x.get("name") for x in get("/system_stats").get("devices",[])])
payload=json.dumps({"prompt":prompt}).encode()
with urlopen(Request(base+"/prompt",data=payload,headers={"Content-Type":"application/json"}),timeout=30) as r:job=json.load(r)
print("Submitted:",job["prompt_id"])
for _ in range(1200):
    h=get("/history/"+job["prompt_id"]).get(job["prompt_id"])
    if h:print(json.dumps({"status":h.get("status"),"outputs":h.get("outputs")},ensure_ascii=False,indent=2));break
    time.sleep(3)
else:raise SystemExit("Timed out waiting; inspect ComfyUI output, don't immediately resubmit.")
