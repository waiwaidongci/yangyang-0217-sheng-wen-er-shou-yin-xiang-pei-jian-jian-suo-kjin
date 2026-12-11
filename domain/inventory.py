"""Physical stock intake, quarantine, sale, and location records."""
from domain.fields import number, one, rows, text, token
from runtime.errors import BusinessError


def load(conn, part):
    return one(conn,"SELECT * FROM stock WHERE part=?",(part,),"Unknown part")


def available(conn, part):
    result = load(conn,part)
    if result["disposition"]!="on_shelf":
        raise BusinessError("The part is no longer available",code="part_unavailable")
    return result


def intake(conn, body, role):
    part=token(body,"part")
    family=token(body,"family")
    bin_code=token(body,"bin")
    donor=token(body,"donor") if body.get("donor") is not None else None
    note=text(body,"note")
    at=number(body,"at")
    conn.execute(
        "INSERT INTO stock(part,family,bin_code,donor,seller_note,arrived_at) VALUES(?,?,?,?,?,?)",
        (part,family,bin_code,donor,note,at),
    )
    conn.execute("INSERT INTO stock_moves VALUES(?,1,?,'on_shelf',?)",(part,at,note))
    return {"part":part,"revision":1,"bin":bin_code}


def transition(conn, body, target):
    part=token(body,"part")
    stock=available(conn,part)
    at=number(body,"at",minimum=stock["arrived_at"])
    if number(body,"expected",minimum=1)!=stock["revision"]:
        raise BusinessError("Part location or status was reissued",code="stock_changed")
    revision=stock["revision"]+1
    reason=text(body,"reason")
    conn.execute("UPDATE stock SET disposition=?, revision=? WHERE part=?",(target,revision,part))
    conn.execute("INSERT INTO stock_moves VALUES(?,?,?,?,?)",(part,revision,at,target,reason))
    return {"part":part,"revision":revision,"disposition":target}


def quarantine(conn,body,role):
    return transition(conn,body,"quarantined")


def sell(conn,body,role):
    return transition(conn,body,"sold")


def inspect(conn,body,role):
    part=token(body,"part")
    return {
        "stock":dict(load(conn,part)),
        "history":rows(conn,"SELECT * FROM stock_moves WHERE part=? ORDER BY revision",part),
        "transfers":rows(conn,"SELECT * FROM bin_transfers WHERE part=? ORDER BY revision",part),
    }


def stock_bin(conn,body,role):
    bin_code=token(body,"bin")
    entries=rows(conn,"SELECT part,family,revision,disposition FROM stock WHERE bin_code=? ORDER BY part",bin_code)
    return {"bin":bin_code,"parts":entries,"available":sum(row["disposition"]=="on_shelf" for row in entries)}


def transfer(conn,body,role):
    stock=available(conn,token(body,"part"))
    destination=token(body,"bin")
    if destination==stock["bin_code"]:
        raise BusinessError("Part already occupies the requested bin",code="same_bin")
    if number(body,"expected",minimum=1)!=stock["revision"]:
        raise BusinessError("Stock revision needs refresh",code="stock_changed")
    at=number(body,"at",minimum=stock["arrived_at"])
    last=conn.execute("SELECT MAX(moved_at) FROM bin_transfers WHERE part=?",(stock["part"],)).fetchone()[0]
    if last is not None and at < last:
        raise BusinessError("Transfer predates last move",code="backdated_move")
    revision=stock["revision"]+1
    identifier=token(body,"transfer")
    conn.execute(
        "INSERT INTO bin_transfers VALUES(?,?,?,?,?,?)",
        (stock["part"],identifier,revision,stock["bin_code"],destination,at),
    )
    conn.execute("UPDATE stock SET bin_code=?,revision=? WHERE part=?",(destination,revision,stock["part"]))
    return {"part":stock["part"],"transfer":identifier,"bin":destination,"revision":revision}


def open_bins(conn,body,role):
    family=token(body,"family")
    records=rows(
        conn,
        """SELECT bin_code,
                  SUM(CASE WHEN disposition='on_shelf' THEN 1 ELSE 0 END) AS available,
                  SUM(CASE WHEN disposition='quarantined' THEN 1 ELSE 0 END) AS quarantined,
                  SUM(CASE WHEN disposition='sold' THEN 1 ELSE 0 END) AS sold,
                  COUNT(donor) AS traced
           FROM stock WHERE family=? GROUP BY bin_code ORDER BY bin_code""",
        family,
    )
    total=sum(record["available"] for record in records)
    return {
        "family":family,
        "available":total,
        "bins":records,
        "state":"inventory_present" if total else "check_intake",
    }
