ALTER TABLE conferences
    ADD COLUMN conference_id CHAR(6)
        GENERATED ALWAYS AS (LPAD(id::text, 6, '0')) STORED,
    ADD CONSTRAINT conferences_conference_id_key UNIQUE (conference_id),
    ADD CONSTRAINT conferences_id_conference_id_range CHECK (id BETWEEN 1 AND 999999);

ALTER TABLE teams
    DROP CONSTRAINT teams_conference_id_fkey;

ALTER TABLE teams
    ALTER COLUMN conference_id TYPE CHAR(6)
        USING LPAD(conference_id::text, 6, '0');

ALTER TABLE teams
    ADD CONSTRAINT teams_conference_id_fkey
        FOREIGN KEY (conference_id) REFERENCES conferences(conference_id);
