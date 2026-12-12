-- implements: DRAFT-DB-001-TIME-OFF-REQUESTS
-- Leave requests submitted through POST /api/time-off.
-- The table is public-write demo storage: rows are capped and wiped daily.
CREATE TABLE IF NOT EXISTS time_off_requests (
    id          BIGSERIAL PRIMARY KEY,
    emp_id      TEXT        NOT NULL,
    leave_type  TEXT        NOT NULL CHECK (leave_type IN ('Medical', 'Vacation', 'Training', 'Personal')),
    date_from   DATE        NOT NULL,
    date_to     DATE        NOT NULL CHECK (date_to >= date_from),
    note        TEXT        NOT NULL DEFAULT '' CHECK (length(note) <= 280),
    client_hash TEXT        NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS time_off_requests_client_created
    ON time_off_requests (client_hash, created_at);
