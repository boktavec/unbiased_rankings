ALTER TABLE stadiums
    ADD COLUMN stadium_id CHAR(6)
        GENERATED ALWAYS AS (LPAD(id::text, 6, '0')) STORED,
    ADD CONSTRAINT stadiums_stadium_id_key UNIQUE (stadium_id),
    ADD CONSTRAINT stadiums_id_stadium_id_range CHECK (id BETWEEN 1 AND 999999);

ALTER TABLE teams
    DROP CONSTRAINT teams_stadium_id_fkey;

ALTER TABLE games
    DROP CONSTRAINT games_stadium_id_fkey;

ALTER TABLE teams
    ALTER COLUMN stadium_id TYPE CHAR(6) USING LPAD(stadium_id::text, 6, '0');

ALTER TABLE games
    ALTER COLUMN stadium_id TYPE CHAR(6) USING LPAD(stadium_id::text, 6, '0');

ALTER TABLE teams
    ADD CONSTRAINT teams_stadium_id_fkey FOREIGN KEY (stadium_id) REFERENCES stadiums(stadium_id);

ALTER TABLE games
    ADD CONSTRAINT games_stadium_id_fkey FOREIGN KEY (stadium_id) REFERENCES stadiums(stadium_id);
