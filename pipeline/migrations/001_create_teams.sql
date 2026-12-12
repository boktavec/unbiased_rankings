CREATE TABLE teams (
    id            INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    cfbd_id       INTEGER UNIQUE,
    name          TEXT NOT NULL,
    conference_id INTEGER,
    division_id   INTEGER,
    stadium_id    INTEGER
);
