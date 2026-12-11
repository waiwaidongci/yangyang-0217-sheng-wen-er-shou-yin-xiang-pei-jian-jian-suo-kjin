CREATE TABLE fit_trials (
    trial TEXT PRIMARY KEY,
    part TEXT NOT NULL REFERENCES stock(part),
    receiver TEXT NOT NULL REFERENCES receivers(receiver),
    position TEXT NOT NULL,
    serial INTEGER NOT NULL,
    drawing_revision INTEGER NOT NULL,
    stock_revision INTEGER NOT NULL,
    measurement_revision INTEGER NOT NULL,
    operator_note TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'pending',
    FOREIGN KEY (receiver,position,drawing_revision)
      REFERENCES socket_drawings(receiver,position,revision),
    FOREIGN KEY (part,measurement_revision) REFERENCES part_readings(part,revision),
    CHECK (state IN ('pending','passed','failed','stale','cancelled'))
);
CREATE UNIQUE INDEX one_open_trial ON fit_trials(part) WHERE state='pending';
CREATE TABLE trial_checks (
    trial TEXT PRIMARY KEY REFERENCES fit_trials(trial),
    observed_at INTEGER NOT NULL,
    result TEXT NOT NULL,
    observation TEXT NOT NULL,
    CHECK (result IN ('passed','failed','stale','cancelled'))
);
CREATE INDEX trials_by_receiver ON fit_trials(receiver,position,state,trial);
CREATE INDEX trial_check_timeline ON trial_checks(observed_at,result,trial);
