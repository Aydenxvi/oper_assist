PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS state (
    one INTEGER PRIMARY KEY CHECK (one = 1),
    revision INTEGER NOT NULL CHECK (revision >= 0)
);

CREATE TABLE IF NOT EXISTS agents (
    id INTEGER PRIMARY KEY CHECK (id BETWEEN 1 AND 16),
    name TEXT NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity BETWEEN 1 AND 8),
    online INTEGER NOT NULL CHECK (online IN (0, 1))
);

CREATE TABLE IF NOT EXISTS skills (
    agent_id INTEGER NOT NULL REFERENCES agents(id),
    language TEXT NOT NULL CHECK (language IN ('en','ky','ru','tr','kk')),
    PRIMARY KEY (agent_id, language)
);

CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY,
    customer TEXT NOT NULL CHECK (length(customer) BETWEEN 1 AND 60),
    subject TEXT NOT NULL CHECK (length(subject) BETWEEN 1 AND 100),
    message TEXT NOT NULL CHECK (length(message) BETWEEN 1 AND 1000),
    language TEXT NOT NULL CHECK (language IN ('en','ky','ru','tr','kk')),
    priority TEXT NOT NULL CHECK (priority IN ('urgent','normal','low')),
    created INTEGER NOT NULL,
    agent_id INTEGER,
    assigned INTEGER,
    resolved INTEGER,
    resolution TEXT,
    FOREIGN KEY (agent_id, language) REFERENCES skills(agent_id, language),
    CHECK ((agent_id IS NULL) = (assigned IS NULL)),
    CHECK (assigned IS NULL OR assigned >= created),
    CHECK ((resolved IS NULL) = (resolution IS NULL)),
    CHECK (resolved IS NULL OR (assigned IS NOT NULL AND resolved >= assigned)),
    CHECK (resolution IS NULL OR length(resolution) BETWEEN 1 AND 500)
);

CREATE INDEX IF NOT EXISTS work_in_progress
    ON tickets(agent_id) WHERE resolved IS NULL;

CREATE TRIGGER IF NOT EXISTS check_allocation
BEFORE UPDATE OF agent_id ON tickets WHEN NEW.agent_id IS NOT NULL
BEGIN
    SELECT CASE WHEN OLD.agent_id IS NOT NULL OR
        (SELECT online FROM agents WHERE id = NEW.agent_id) = 0 OR
        (SELECT count(*) FROM tickets WHERE agent_id = NEW.agent_id AND resolved IS NULL)
          >= (SELECT capacity FROM agents WHERE id = NEW.agent_id)
    THEN RAISE(ABORT, 'Unavailable agent or ticket already assigned') END;
END;
