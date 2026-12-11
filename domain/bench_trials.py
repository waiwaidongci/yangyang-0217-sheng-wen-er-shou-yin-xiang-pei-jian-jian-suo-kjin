"""Bind a manual trial to the exact geometry, measurement, and inventory lineage."""
from domain import bench, candidates, inventory, measurements
from domain.fields import flag, number, one, rows, text, token
from runtime.errors import BusinessError


def open_trial(conn,body,role):
    trial=token(body,"trial")
    part=token(body,"part")
    receiver=token(body,"receiver")
    position=token(body,"position")
    serial=number(body,"serial")
    outcome=candidates.explain(conn,body,role)
    if outcome["state"]!="verified":
        raise BusinessError("Only verified shortlist entries may be trialled",code="no_verified_fit")
    note=text(body,"note")
    conn.execute(
        """INSERT INTO fit_trials(trial,part,receiver,position,serial,drawing_revision,
                                 stock_revision,measurement_revision,operator_note)
           VALUES(?,?,?,?,?,?,?,?,?)""",
        (trial,part,receiver,position,serial,outcome["drawing_revision"],outcome["stock_revision"],
         outcome["measurement_revision"],note),
    )
    return inspect(conn,{"trial":trial},role)


def load(conn,trial):
    return one(conn,"SELECT * FROM fit_trials WHERE trial=?",(trial,),"Unknown bench trial")


def inspect(conn,body,role):
    trial=token(body,"trial")
    row=load(conn,trial)
    check=conn.execute("SELECT * FROM trial_checks WHERE trial=?",(trial,)).fetchone()
    return {**dict(row),"check":dict(check) if check else None}


def stale_reason(conn,row):
    try:
        stock=inventory.available(conn,row["part"])
        socket=bench.socket_for(conn,row["receiver"],row["position"],row["serial"])
    except BusinessError as error:
        return error.code
    reading=measurements.latest(conn,row["part"])
    if stock["revision"]!=row["stock_revision"]:
        return "stock_changed"
    if socket["revision"]!=row["drawing_revision"]:
        return "drawing_changed"
    if reading is None or reading["revision"]!=row["measurement_revision"]:
        return "measurement_changed"
    return None


def close(conn,row,at,result,note):
    if row["state"]!="pending":
        raise BusinessError("Closed trials do not accept a second check",code="trial_closed")
    reading=one(conn,"SELECT inspected_at FROM part_readings WHERE part=? AND revision=?",
                (row["part"],row["measurement_revision"]),"Measurement missing")
    if at<reading["inspected_at"]:
        raise BusinessError("Trial check predates the underlying measurement",code="early_trial")
    conn.execute("INSERT INTO trial_checks VALUES(?,?,?,?)",(row["trial"],at,result,note))
    conn.execute("UPDATE fit_trials SET state=? WHERE trial=?",(result,row["trial"]))


def complete(conn,body,role):
    row=load(conn,token(body,"trial"))
    at=number(body,"at")
    actual_fit=flag(body,"fits")
    note=text(body,"note")
    reason=stale_reason(conn,row)
    result="stale" if reason else ("passed" if actual_fit else "failed")
    close(conn,row,at,result,reason or note)
    return inspect(conn,{"trial":row["trial"]},role)


def cancel(conn,body,role):
    row=load(conn,token(body,"trial"))
    close(conn,row,number(body,"at"),"cancelled",text(body,"reason"))
    return inspect(conn,{"trial":row["trial"]},role)


def review(conn,body,role):
    receiver=token(body,"receiver")
    entries=rows(conn,"SELECT * FROM fit_trials WHERE receiver=? ORDER BY trial",receiver)
    for row in entries:
        row["blocking_reason"]=stale_reason(conn,row) if row["state"]=="pending" else None
    return {"receiver":receiver,"trials":entries,"blocked_pending":sum(bool(row["blocking_reason"]) for row in entries)}


def services_by_day(conn,body,role):
    start=number(body,"from")
    end=number(body,"to",minimum=start+1)
    receiver=token(body,"receiver")
    entries=rows(
        conn,
        """SELECT f.part,f.position,f.drawing_revision,
                  c.observed_at,c.result,c.observation,f.trial
           FROM fit_trials f JOIN trial_checks c USING(trial)
           WHERE f.receiver=? AND c.observed_at>=? AND c.observed_at<?
           ORDER BY c.observed_at,f.trial""",
        receiver,start,end,
    )
    totals={}
    for entry in entries:
        outcome=entry["result"]
        totals[outcome]=totals.get(outcome,0)+1
    return {
        "receiver":receiver,
        "from":start,
        "to":end,
        "results":totals,
        "checks":entries,
    }
