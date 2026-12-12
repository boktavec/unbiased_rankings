CREATE TABLE games (
    id               INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    cfbd_id          INTEGER UNIQUE,
    home_team_id     INTEGER NOT NULL REFERENCES teams(id),
    away_team_id     INTEGER NOT NULL REFERENCES teams(id),
    home_team_score  INTEGER,
    away_team_score  INTEGER,
    stadium_id       INTEGER REFERENCES stadiums(id),
    kickoff_at       TIMESTAMPTZ,
    season           INTEGER NOT NULL
);
