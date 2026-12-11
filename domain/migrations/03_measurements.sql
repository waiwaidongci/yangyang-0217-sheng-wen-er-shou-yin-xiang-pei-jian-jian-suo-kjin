CREATE TABLE part_readings (
    part TEXT NOT NULL REFERENCES stock(part),
    revision INTEGER NOT NULL,
    inspected_at INTEGER NOT NULL,
    fitting TEXT,
    diameter REAL,
    depth REAL,
    error REAL,
    instrument TEXT NOT NULL,
    state TEXT NOT NULL,
    PRIMARY KEY(part,revision),
    CHECK (revision>0),
    CHECK (state IN ('accepted','missing','revoked')),
    CHECK (state<>'accepted' OR
          (fitting IS NOT NULL AND diameter>0 AND depth>0 AND error>0))
);
CREATE TABLE measurement_corrections (
    part TEXT NOT NULL,
    revision INTEGER NOT NULL,
    reason TEXT NOT NULL,
    observed_at INTEGER NOT NULL,
    PRIMARY KEY(part,revision),
    FOREIGN KEY (part,revision) REFERENCES part_readings(part,revision)
);
CREATE INDEX measurement_by_time ON part_readings(part,inspected_at);
