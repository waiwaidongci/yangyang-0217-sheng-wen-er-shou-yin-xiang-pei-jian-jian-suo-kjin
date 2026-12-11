"""Caliper records with exclusive latest-reading semantics."""
from domain import bench, inventory
from domain.fields import number, one, real, rows, text, token
from runtime.errors import BusinessError


def latest(conn,part):
    return conn.execute(
        "SELECT * FROM part_readings WHERE part=? ORDER BY revision DESC LIMIT 1",(part,),
    ).fetchone()


def prepare(conn,body):
    part=token(body,"part")
    stock=inventory.available(conn,part)
    at=number(body,"at",minimum=stock["arrived_at"])
    old=latest(conn,part)
    if old and at < old["inspected_at"]:
        raise BusinessError("Reading predates the prior measurement",code="old_reading")
    revision=(old["revision"]+1) if old else 1
    return part,at,old,revision


def observe(conn,body,role):
    part,at,_,revision=prepare(conn,body)
    instrument=token(body,"instrument")
    dimensions=("fitting","diameter","depth","error")
    if any(body.get(key) is None for key in dimensions):
        data=(None,None,None,None)
        state="missing"
    else:
        fitting,diameter,depth=bench.geometry(body)
        error=real(body,"error",minimum=0.001,maximum=min(diameter,depth)/3)
        data=fitting,diameter,depth,error
        state="accepted"
    conn.execute("INSERT INTO part_readings VALUES(?,?,?,?,?,?,?,?,?)",
                 (part,revision,at,*data,instrument,state))
    return {"part":part,"measurement":revision,"state":state}


def invalidate(conn,body,role):
    part,at,old,revision=prepare(conn,body)
    if not old or old["state"]!="accepted":
        raise BusinessError("No active measurement to revoke",code="no_active_measurement")
    reason=text(body,"reason")
    conn.execute("INSERT INTO part_readings VALUES(?,?,?,NULL,NULL,NULL,NULL,?,'revoked')",
                 (part,revision,at,old["instrument"]))
    conn.execute("INSERT INTO measurement_corrections VALUES(?,?,?,?)",(part,revision,reason,at))
    return {"part":part,"measurement":revision,"state":"revoked","reason":reason}


def current(conn,body,role):
    part=token(body,"part")
    inventory.load(conn,part)
    row=latest(conn,part)
    return dict(row) if row else {"part":part,"state":"unmeasured","revision":None}


def history(conn,body,role):
    part=token(body,"part")
    inventory.load(conn,part)
    return rows(conn,
        """SELECT r.*,c.reason FROM part_readings r LEFT JOIN measurement_corrections c
           USING(part,revision) WHERE r.part=? ORDER BY r.revision DESC""",part)


def agreement(conn,body,role):
    part=token(body,"part")
    revisions=(number(body,"first",minimum=1),number(body,"second",minimum=1))
    items = [
        one(conn,"SELECT * FROM part_readings WHERE part=? AND revision=?",(part,rev),"Unknown reading")
        for rev in revisions
    ]
    if any(row["state"]!="accepted" for row in items):
        return {"part":part,"state":"inconclusive","reason":"reading_missing_or_revoked"}
    left,right=items
    delta={key:round(abs(left[key]-right[key]),6) for key in ("diameter","depth")}
    tolerance=round(left["error"]+right["error"],6)
    return {
        "part":part,"difference":delta,"combined_error":tolerance,
        "state":"agree" if left["fitting"]==right["fitting"] and max(delta.values())<=tolerance else "disagree",
        "instruments":[left["instrument"],right["instrument"]],
    }


def fit(socket,reading):
    if reading is None or reading["state"]!="accepted":
        return "unverified",None
    if reading["fitting"]!=socket["fitting"]:
        return "wrong_fitting",None
    error=reading["error"]
    deviations={key:round(abs(reading[key]-socket[key]),6) for key in ("diameter","depth")}
    if any(distance-error > socket["tolerance"] for distance in deviations.values()):
        return "outside_tolerance",deviations
    if any(distance+error > socket["tolerance"] for distance in deviations.values()):
        return "uncertain",deviations
    return "verified",deviations


def calibration_queue(conn,body,role):
    limit=number(body,"limit",minimum=1,maximum=80)
    since=number(body,"since")
    entries=rows(
        conn,
        """SELECT s.part,s.bin_code,s.family,r.revision,r.state,r.instrument,r.inspected_at
           FROM stock s LEFT JOIN part_readings r ON r.part=s.part
            AND r.revision=(SELECT MAX(x.revision) FROM part_readings x WHERE x.part=s.part)
           WHERE s.disposition='on_shelf'
             AND (r.state IS NULL OR r.state!='accepted' OR r.inspected_at<?)
           ORDER BY r.inspected_at,s.part LIMIT ?""",
        since,limit,
    )
    for entry in entries:
        entry["reason"]=entry["state"] or "unmeasured"
        if entry["state"]=="accepted":
            entry["reason"]="calibration_stale"
    return {"queued":entries,"since":since,"limit":limit}
