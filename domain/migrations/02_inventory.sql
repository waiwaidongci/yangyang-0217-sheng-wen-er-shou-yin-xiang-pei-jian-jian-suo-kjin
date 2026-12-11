CREATE TABLE stock (
    part TEXT PRIMARY KEY,
    family TEXT NOT NULL,
    bin_code TEXT NOT NULL,
    donor TEXT,
    seller_note TEXT NOT NULL,
    arrived_at INTEGER NOT NULL,
    disposition TEXT NOT NULL DEFAULT 'on_shelf',
    revision INTEGER NOT NULL DEFAULT 1,
    CHECK (disposition IN ('on_shelf','quarantined','sold')),
    CHECK (revision>0)
);
CREATE TABLE stock_moves (
    part TEXT NOT NULL REFERENCES stock(part),
    revision INTEGER NOT NULL,
    observed_at INTEGER NOT NULL,
    disposition TEXT NOT NULL,
    reason TEXT NOT NULL,
    PRIMARY KEY (part, revision),
    CHECK (disposition IN ('on_shelf','quarantined','sold'))
);
CREATE INDEX stock_family_ready ON stock(family,part) WHERE disposition='on_shelf';
CREATE INDEX stock_bin_status ON stock(bin_code,disposition,arrived_at);
CREATE TABLE bin_transfers (
    part TEXT NOT NULL REFERENCES stock(part),
    transfer_id TEXT NOT NULL UNIQUE,
    revision INTEGER NOT NULL,
    from_bin TEXT NOT NULL,
    to_bin TEXT NOT NULL,
    moved_at INTEGER NOT NULL,
    PRIMARY KEY (part,revision),
    CHECK (from_bin<>to_bin)
);
CREATE INDEX bin_transfer_timeline ON bin_transfers(part,moved_at DESC);
