CREATE TABLE crossrefs (
    link TEXT PRIMARY KEY,
    part TEXT NOT NULL REFERENCES stock(part),
    receiver TEXT NOT NULL REFERENCES receivers(receiver),
    position TEXT NOT NULL,
    low_serial INTEGER NOT NULL,
    high_serial INTEGER NOT NULL,
    authority TEXT NOT NULL,
    strength INTEGER NOT NULL,
    withdrawn_reason TEXT,
    UNIQUE(part,receiver,position,authority,low_serial,high_serial),
    CHECK (low_serial<=high_serial),
    CHECK (strength BETWEEN 1 AND 100)
);
CREATE INDEX crossrefs_target ON crossrefs(receiver,position,low_serial,high_serial,strength DESC)
  WHERE withdrawn_reason IS NULL;
CREATE VIEW shelf_readings AS
SELECT s.part,s.family,s.donor,s.bin_code,s.revision AS stock_revision,
       r.revision AS measurement_revision,r.state,r.fitting,r.diameter,r.depth,r.error
FROM stock s
LEFT JOIN part_readings r ON r.part=s.part
  AND r.revision=(SELECT MAX(x.revision) FROM part_readings x WHERE x.part=s.part)
WHERE s.disposition='on_shelf';
