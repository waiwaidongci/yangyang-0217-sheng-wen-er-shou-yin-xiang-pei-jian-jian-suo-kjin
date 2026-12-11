"""Revisioned assembly geometry, partitioned by receiver serial range."""
from domain.fields import number, one, real, rows, text, token
from runtime.errors import BusinessError

FITTINGS = {"round","d-flat","splined","two-post"}


def geometry(body):
    fitting = token(body,"fitting")
    if fitting not in FITTINGS:
        raise BusinessError("Unknown connection profile",400,code="bad_fitting")
    return fitting, real(body,"diameter",minimum=0.01,maximum=400), real(body,"depth",minimum=0.01,maximum=400)


def require_receiver(conn, receiver):
    entry = one(conn,"SELECT * FROM receivers WHERE receiver=?",(receiver,),"Unknown receiver")
    if entry["withdrawn"]:
        raise BusinessError("Receiver was removed from used-parts service",code="receiver_retired")
    return entry


def register(conn, body, role):
    receiver = token(body,"receiver")
    conn.execute(
        "INSERT INTO receivers(receiver,series,label) VALUES(?,?,?)",
        (receiver,token(body,"series"),text(body,"label")),
    )
    return {"receiver":receiver,"state":"registered"}


def revise(conn, body, role):
    receiver = token(body,"receiver")
    require_receiver(conn,receiver)
    position = token(body,"position")
    low = number(body,"low")
    high = number(body,"high",minimum=low)
    fitting,diameter,depth = geometry(body)
    tolerance = real(body,"tolerance",minimum=0.01,maximum=min(diameter,depth)/2)
    bulletin = token(body,"bulletin")
    revision = conn.execute(
        "SELECT COALESCE(MAX(revision),0)+1 FROM socket_drawings WHERE receiver=? AND position=?",
        (receiver,position),
    ).fetchone()[0]
    conn.execute("INSERT INTO socket_drawings VALUES(?,?,?,?,?,?,?,?,?,?)",
                 (receiver,position,revision,low,high,fitting,diameter,depth,tolerance,bulletin))
    return {"receiver":receiver,"position":position,"revision":revision,"range":[low,high]}


def socket_for(conn, receiver, position, serial):
    require_receiver(conn, receiver)
    return one(
        conn,
        """SELECT * FROM socket_drawings
           WHERE receiver=? AND position=? AND low_serial<=? AND high_serial>=?
           ORDER BY revision DESC LIMIT 1""",
        (receiver,position,serial,serial),
        "No published drawing for this position and serial number",
    )


def find(conn, body, role):
    return dict(socket_for(conn,token(body,"receiver"),token(body,"position"),number(body,"serial")))


def history(conn, body, role):
    receiver = token(body,"receiver")
    entry = one(conn,"SELECT * FROM receivers WHERE receiver=?",(receiver,),"Unknown receiver")
    drawings = rows(conn,
        "SELECT * FROM socket_drawings WHERE receiver=? ORDER BY position,revision DESC",
        receiver,
    )
    retirement = conn.execute("SELECT day,bulletin FROM receiver_retirements WHERE receiver=?",(receiver,)).fetchone()
    return {"receiver":dict(entry),"retirement":dict(retirement) if retirement else None,"drawings":drawings}


def retire(conn, body, role):
    receiver=token(body,"receiver")
    require_receiver(conn,receiver)
    day=number(body,"day")
    bulletin=token(body,"bulletin")
    conn.execute("UPDATE receivers SET withdrawn=1 WHERE receiver=?",(receiver,))
    conn.execute("INSERT INTO receiver_retirements VALUES(?,?,?)",(receiver,day,bulletin))
    return {"receiver":receiver,"state":"retired","bulletin":bulletin}


def batch_compare(conn, body, role):
    receiver = token(body,"receiver")
    position = token(body,"position")
    left = number(body,"left")
    right = number(body,"right")
    require_receiver(conn,receiver)
    found = []
    for serial in (left,right):
        try:
            drawing = socket_for(conn,receiver,position,serial)
        except BusinessError as error:
            if error.status != 404:
                raise
            found.append({"serial":serial,"state":"unknown_drawing"})
        else:
            found.append({"serial":serial,"revision":drawing["revision"],"fitting":drawing["fitting"],
                          "diameter":drawing["diameter"],"depth":drawing["depth"]})
    return {"receiver":receiver,"position":position,"drawings":found}


def positions(conn,body,role):
    receiver = token(body,"receiver")
    serial = number(body,"serial")
    require_receiver(conn,receiver)
    return rows(conn,
        """SELECT d.position,d.revision,d.fitting,d.bulletin FROM socket_drawings d
           WHERE d.receiver=? AND d.low_serial<=? AND d.high_serial>=?
           AND d.revision=(SELECT MAX(other.revision) FROM socket_drawings other
                           WHERE other.receiver=d.receiver AND other.position=d.position
                           AND other.low_serial<=? AND other.high_serial>=?)
           ORDER BY d.position""",
        receiver,serial,serial,serial,serial)
