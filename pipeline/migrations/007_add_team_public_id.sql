ALTER TABLE teams
    ADD COLUMN team_id CHAR(6)
        GENERATED ALWAYS AS (LPAD(id::text, 6, '0')) STORED,
    ADD CONSTRAINT teams_team_id_key UNIQUE (team_id),
    ADD CONSTRAINT teams_id_team_id_range CHECK (id BETWEEN 1 AND 999999);

ALTER TABLE stadiums
    DROP CONSTRAINT stadiums_team_id_fkey;

ALTER TABLE games
    DROP CONSTRAINT games_home_team_id_fkey,
    DROP CONSTRAINT games_away_team_id_fkey;

ALTER TABLE stadiums
    ALTER COLUMN team_id TYPE CHAR(6) USING LPAD(team_id::text, 6, '0');

ALTER TABLE games
    ALTER COLUMN home_team_id TYPE CHAR(6) USING LPAD(home_team_id::text, 6, '0'),
    ALTER COLUMN away_team_id TYPE CHAR(6) USING LPAD(away_team_id::text, 6, '0');

ALTER TABLE stadiums
    ADD CONSTRAINT stadiums_team_id_fkey FOREIGN KEY (team_id) REFERENCES teams(team_id);

ALTER TABLE games
    ADD CONSTRAINT games_home_team_id_fkey FOREIGN KEY (home_team_id) REFERENCES teams(team_id),
    ADD CONSTRAINT games_away_team_id_fkey FOREIGN KEY (away_team_id) REFERENCES teams(team_id);
