CREATE OR REPLACE FUNCTION public.generate_team_public_id() RETURNS CHAR(6)
LANGUAGE plpgsql VOLATILE
SET search_path = public, pg_temp
AS $$
DECLARE
    candidate TEXT;
BEGIN
    PERFORM pg_advisory_xact_lock(2025, 101);
    LOOP
        candidate := lower(substr(replace(gen_random_uuid()::text, '-', ''), 1, 6));
        IF NOT EXISTS (SELECT 1 FROM teams WHERE team_id = candidate::CHAR(6)) THEN
            RETURN candidate::CHAR(6);
        END IF;
    END LOOP;
END;
$$;

CREATE OR REPLACE FUNCTION public.generate_conference_public_id() RETURNS CHAR(6)
LANGUAGE plpgsql VOLATILE
SET search_path = public, pg_temp
AS $$
DECLARE
    candidate TEXT;
BEGIN
    PERFORM pg_advisory_xact_lock(2025, 102);
    LOOP
        candidate := lower(substr(replace(gen_random_uuid()::text, '-', ''), 1, 6));
        IF NOT EXISTS (SELECT 1 FROM conferences WHERE conference_id = candidate::CHAR(6)) THEN
            RETURN candidate::CHAR(6);
        END IF;
    END LOOP;
END;
$$;

CREATE FUNCTION public.generate_stadium_public_id() RETURNS CHAR(6)
LANGUAGE plpgsql VOLATILE
SET search_path = public, pg_temp
AS $$
DECLARE
    candidate TEXT;
BEGIN
    PERFORM pg_advisory_xact_lock(2025, 103);
    LOOP
        candidate := lower(substr(replace(gen_random_uuid()::text, '-', ''), 1, 6));
        IF NOT EXISTS (SELECT 1 FROM stadiums WHERE stadium_id = candidate::CHAR(6)) THEN
            RETURN candidate::CHAR(6);
        END IF;
    END LOOP;
END;
$$;

ALTER TABLE teams
    DROP CONSTRAINT teams_team_id_format,
    DROP CONSTRAINT teams_conference_id_fkey,
    DROP CONSTRAINT teams_stadium_id_fkey;
ALTER TABLE stadiums
    DROP CONSTRAINT stadiums_team_id_fkey,
    DROP CONSTRAINT stadiums_id_stadium_id_range;
ALTER TABLE games
    DROP CONSTRAINT games_home_team_id_fkey,
    DROP CONSTRAINT games_away_team_id_fkey,
    DROP CONSTRAINT games_stadium_id_fkey;
ALTER TABLE conferences DROP CONSTRAINT conferences_conference_id_format;

ALTER TABLE teams ALTER COLUMN team_id SET DEFAULT public.generate_team_public_id();
ALTER TABLE conferences ALTER COLUMN conference_id SET DEFAULT public.generate_conference_public_id();
ALTER TABLE stadiums ALTER COLUMN stadium_id DROP EXPRESSION;
ALTER TABLE stadiums ALTER COLUMN stadium_id SET DEFAULT public.generate_stadium_public_id();

CREATE TEMP TABLE team_public_id_map (
    id INTEGER PRIMARY KEY,
    old_id CHAR(6) NOT NULL UNIQUE,
    new_id CHAR(6)
) ON COMMIT DROP;
INSERT INTO team_public_id_map (id, old_id) SELECT id, team_id FROM teams;
DO $$
DECLARE
    row_id INTEGER;
    new_public_id CHAR(6);
BEGIN
    FOR row_id IN SELECT id FROM team_public_id_map ORDER BY id LOOP
        new_public_id := public.generate_team_public_id();
        UPDATE teams SET team_id = new_public_id WHERE id = row_id;
        UPDATE team_public_id_map SET new_id = new_public_id WHERE id = row_id;
    END LOOP;
END;
$$;
UPDATE stadiums s SET team_id = m.new_id
FROM team_public_id_map m WHERE s.team_id = m.old_id;
UPDATE games g SET home_team_id = m.new_id
FROM team_public_id_map m WHERE g.home_team_id = m.old_id;
UPDATE games g SET away_team_id = m.new_id
FROM team_public_id_map m WHERE g.away_team_id = m.old_id;

CREATE TEMP TABLE conference_public_id_map (
    id INTEGER PRIMARY KEY,
    old_id CHAR(6) NOT NULL UNIQUE,
    new_id CHAR(6)
) ON COMMIT DROP;
INSERT INTO conference_public_id_map (id, old_id) SELECT id, conference_id FROM conferences;
DO $$
DECLARE
    row_id INTEGER;
    new_public_id CHAR(6);
BEGIN
    FOR row_id IN SELECT id FROM conference_public_id_map ORDER BY id LOOP
        new_public_id := public.generate_conference_public_id();
        UPDATE conferences SET conference_id = new_public_id WHERE id = row_id;
        UPDATE conference_public_id_map SET new_id = new_public_id WHERE id = row_id;
    END LOOP;
END;
$$;
UPDATE teams t SET conference_id = m.new_id
FROM conference_public_id_map m WHERE t.conference_id = m.old_id;

CREATE TEMP TABLE stadium_public_id_map (
    id INTEGER PRIMARY KEY,
    old_id CHAR(6) NOT NULL UNIQUE,
    new_id CHAR(6)
) ON COMMIT DROP;
INSERT INTO stadium_public_id_map (id, old_id) SELECT id, stadium_id FROM stadiums;
DO $$
DECLARE
    row_id INTEGER;
    new_public_id CHAR(6);
BEGIN
    FOR row_id IN SELECT id FROM stadium_public_id_map ORDER BY id LOOP
        new_public_id := public.generate_stadium_public_id();
        UPDATE stadiums SET stadium_id = new_public_id WHERE id = row_id;
        UPDATE stadium_public_id_map SET new_id = new_public_id WHERE id = row_id;
    END LOOP;
END;
$$;
UPDATE teams t SET stadium_id = m.new_id
FROM stadium_public_id_map m WHERE t.stadium_id = m.old_id;
UPDATE games g SET stadium_id = m.new_id
FROM stadium_public_id_map m WHERE g.stadium_id = m.old_id;

ALTER TABLE teams
    ADD CONSTRAINT teams_team_id_format CHECK (team_id ~ '^[0-9a-f]{6}$'),
    ADD CONSTRAINT teams_conference_id_fkey
        FOREIGN KEY (conference_id) REFERENCES conferences(conference_id),
    ADD CONSTRAINT teams_stadium_id_fkey
        FOREIGN KEY (stadium_id) REFERENCES stadiums(stadium_id);
ALTER TABLE conferences
    ADD CONSTRAINT conferences_conference_id_format CHECK (conference_id ~ '^[0-9a-f]{6}$');
ALTER TABLE stadiums
    ADD CONSTRAINT stadiums_stadium_id_format CHECK (stadium_id ~ '^[0-9a-f]{6}$'),
    ADD CONSTRAINT stadiums_team_id_fkey FOREIGN KEY (team_id) REFERENCES teams(team_id);
ALTER TABLE games
    ADD CONSTRAINT games_home_team_id_fkey FOREIGN KEY (home_team_id) REFERENCES teams(team_id),
    ADD CONSTRAINT games_away_team_id_fkey FOREIGN KEY (away_team_id) REFERENCES teams(team_id),
    ADD CONSTRAINT games_stadium_id_fkey FOREIGN KEY (stadium_id) REFERENCES stadiums(stadium_id);
