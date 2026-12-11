CREATE TABLE receivers (
    receiver TEXT PRIMARY KEY,
    series TEXT NOT NULL,
    label TEXT NOT NULL,
    withdrawn INTEGER NOT NULL DEFAULT 0,
    CHECK (withdrawn IN (0,1)),
    UNIQUE (series,label)
);
CREATE TABLE socket_drawings (
    receiver TEXT NOT NULL REFERENCES receivers(receiver),
    position TEXT NOT NULL,
    revision INTEGER NOT NULL,
    low_serial INTEGER NOT NULL,
    high_serial INTEGER NOT NULL,
    fitting TEXT NOT NULL,
    diameter REAL NOT NULL,
    depth REAL NOT NULL,
    tolerance REAL NOT NULL,
    bulletin TEXT NOT NULL,
    PRIMARY KEY(receiver,position,revision),
    CHECK (low_serial<=high_serial),
    CHECK (revision>0),
    CHECK (fitting IN ('round','d-flat','splined','two-post')),
    CHECK (diameter>0 AND depth>0),
    CHECK (tolerance>0 AND tolerance<diameter)
);
CREATE INDEX sockets_active_range ON socket_drawings(receiver,position,low_serial,high_serial,revision DESC);
CREATE TABLE receiver_retirements (
    receiver TEXT PRIMARY KEY REFERENCES receivers(receiver),
    day INTEGER NOT NULL,
    bulletin TEXT NOT NULL,
    CHECK (day>=0)
);
