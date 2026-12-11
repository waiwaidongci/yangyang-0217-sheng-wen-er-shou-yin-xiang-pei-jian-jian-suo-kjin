"""Merge origin, cross-reference, and measured geometries without bypassing fit checks."""
from domain import bench, inventory, measurements
from domain.fields import number, one, rows, text, token
from runtime.errors import BusinessError

CHANNELS={"donor":6,"crossref":4,"measured":1}


def link(conn,body,role):
    receiver=token(body,"receiver")
    bench.require_receiver(conn,receiver)
    part=token(body,"part")
    inventory.available(conn,part)
    position=token(body,"position")
    low=number(body,"low")
    high=number(body,"high",minimum=low)
    bench.socket_for(conn,receiver,position,low)
    bench.socket_for(conn,receiver,position,high)
    key=token(body,"link")
    authority=token(body,"authority")
    strength=number(body,"strength",minimum=1,maximum=100)
    conn.execute("INSERT INTO crossrefs VALUES(?,?,?,?,?,?,?,?,NULL)",(key,part,receiver,position,low,high,authority,strength))
    return {"link":key,"part":part,"source":authority}


def unlink(conn,body,role):
    key=token(body,"link")
    row=one(conn,"SELECT withdrawn_reason FROM crossrefs WHERE link=?",(key,),"Unknown cross-reference")
    if row["withdrawn_reason"] is not None:
        raise BusinessError("Cross-reference already withdrawn",code="crossref_withdrawn")
    reason=text(body,"reason")
    conn.execute("UPDATE crossrefs SET withdrawn_reason=? WHERE link=?",(reason,key))
    return {"link":key,"state":"withdrawn","reason":reason}


def browse(conn,body,role):
    part=token(body,"part")
    inventory.load(conn,part)
    return rows(conn,"SELECT * FROM crossrefs WHERE part=? ORDER BY strength DESC,link",part)


def locate(conn,body):
    receiver=token(body,"receiver")
    position=token(body,"position")
    serial=number(body,"serial")
    return bench.socket_for(conn,receiver,position,serial),serial


def by_source(conn,socket,serial):
    records=rows(conn,
        """SELECT part,MAX(strength) AS strength FROM crossrefs
           WHERE receiver=? AND position=? AND low_serial<=? AND high_serial>=? AND withdrawn_reason IS NULL
           GROUP BY part ORDER BY strength DESC,part""",
        socket["receiver"],socket["position"],serial,serial)
    crossref={row["part"]:row["strength"] for row in records}
    candidates=rows(conn,
        """SELECT * FROM shelf_readings WHERE donor=? OR family=? OR fitting=?
           OR part IN (SELECT part FROM crossrefs WHERE receiver=? AND position=?) ORDER BY part""",
        socket["receiver"],socket["position"],socket["fitting"],socket["receiver"],socket["position"])
    for row in candidates:
        channels={}
        if row["donor"]==socket["receiver"]:
            channels["donor"]=100
        if row["part"] in crossref:
            channels["crossref"]=crossref[row["part"]]
        if row["state"]=="accepted" and row["fitting"]==socket["fitting"]:
            channels["measured"]=100
        if channels or row["family"]==socket["position"]:
            yield row,channels


def assess(socket,row,channels):
    state,delta=measurements.fit(socket,row)
    return {
        "part":row["part"],"bin":row["bin_code"],"state":state,"deviation":delta,
        "drawing_revision":socket["revision"],"measurement_revision":row["measurement_revision"],
        "stock_revision":row["stock_revision"],"sources":channels,
        "priority":sum(CHANNELS[name]*weight for name,weight in channels.items()),
    }


def shortlist(conn,body,role):
    socket,serial=locate(conn,body)
    candidates=[assess(socket,row,channels) for row,channels in by_source(conn,socket,serial)]
    verified=[item for item in candidates if item["state"]=="verified"]
    verified.sort(key=lambda result:(-result["priority"],sum(result["deviation"].values()),result["part"]))
    reasons={}
    for item in candidates:
        if item["state"]!="verified":
            reasons[item["state"]]=reasons.get(item["state"],0)+1
    return {"receiver":socket["receiver"],"drawing_revision":socket["revision"],
            "verified":verified[:12],"excluded":reasons,"state":"ready" if verified else "manual_check"}


def explain(conn,body,role):
    socket,serial=locate(conn,body)
    part=token(body,"part")
    inventory.available(conn,part)
    for item,channels in by_source(conn,socket,serial):
        if item["part"]==part:
            return assess(socket,item,channels)
    return {"part":part,"state":"no_recall_source","drawing_revision":socket["revision"]}


def bulletin_summary(conn,body,role):
    socket,serial=locate(conn,body)
    sources={}
    measurement_states={}
    for row,channels in by_source(conn,socket,serial):
        for channel in channels:
            sources[channel]=sources.get(channel,0)+1
        outcome=assess(socket,row,channels)
        state=outcome["state"]
        measurement_states[state]=measurement_states.get(state,0)+1
    return {
        "bulletin":socket["bulletin"],"serial":serial,"drawing_revision":socket["revision"],
        "source_counts":sources,"measurement_states":measurement_states,
        "ready":measurement_states.get("verified",0),
    }
