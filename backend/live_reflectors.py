import json, time, re, logging
from pathlib import Path
from datetime import datetime, timezone
from node_paths import data_file

Y,D="ysfgateway","dstargateway"
log=logging.getLogger(__name__)

def setup(c,topics):
    c.reflectors={t[:-4]:g for t,g in topics.items() if g in (Y,D)}
    c.ref_due=0
    c.ref_calls=[]
    for base in c.reflectors:
        c.subscribe(base+"response",qos=0)

def tick(c):
    if not c or not getattr(c,"reflectors",None) or not c.is_connected() or time.monotonic()<c.ref_due:
        return
    c.ref_due=time.monotonic()+15
    for base,g in c.reflectors.items():
        for q in (["status","host"] if g==Y else ["Callsigns"]):
            c.publish(base+"command",q,retain=False)

def save(g,state,target):
    p=Path(data_file("live_"+g+".json"))
    tmp=p.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(state=state,target=target,at=time.time())))
    tmp.replace(p)

def receive(c,msg):
    if msg.retain:
        return
    for base,g in getattr(c,"reflectors",{}).items():
        if msg.topic not in (base+"response",base+"json"):
            continue
        x=msg.payload.decode(errors="replace").strip()
        if msg.topic.endswith("/json"):
            link=json.loads(x).get("link",{})
            if link:
                c.ref_due=0
                if link.get("action") in ("failed","unlinked","disconnected"):
                    save(g,"disconnected","")
                elif link.get("reason")=="established":
                    save(g,"connected",str(link.get("reflector","")).strip())
            return
        if g==Y:
            if x=="ysf:disc":
                save(g,"disconnected","")
            elif x.startswith('ysf:"') and x.endswith('"'):
                host=x[5:-1].strip()
                save(g,"connected" if host and host!="NONE" else "disconnected",host if host!="NONE" else "")
        elif x.startswith("Callsigns"):
            c.ref_calls=re.findall(r"R:([A-Za-z0-9_/-]{1,12})",x)[:8]
            for call in c.ref_calls:
                c.publish(base+"command","Repeater "+call,retain=False)
        elif x.startswith("Repeater ") and len(c.ref_calls)==1:
            if not x.startswith("Repeater "+c.ref_calls[0].replace("_"," ")+" "):
                return
            links=re.findall(r"(\S+\s+[A-Z])\s+(DCS|DExtra|DPlus|D-Plus)\s+1\s+outgoing\s+0",x,re.I)
            save(D,"connected" if links else "unknown",", ".join(t+" ("+p+")" for t,p in links))

def overlay(rows):
    for g in (Y,D):
        try:
            v=json.loads(Path(data_file("live_"+g+".json")).read_text())
            if not 0<=time.time()-v["at"]<45:
                v.update(target="",state="unknown")
            old=[r for r in rows if r["gateway"]==g]
            if not old or old[0].get("service_state")!="active":
                continue
            r=old[0]
            r.update(target=v["target"],state=v["state"],verified=v["state"]=="connected",fresh=v['state']!='unknown',action=v["state"],event_timestamp=datetime.fromtimestamp(v["at"],timezone.utc).isoformat(),status_message="",status_timestamp=None)
            for extra in old[1:]:
                rows.remove(extra)
        except (OSError,ValueError,TypeError,KeyError):
            continue
    return rows
