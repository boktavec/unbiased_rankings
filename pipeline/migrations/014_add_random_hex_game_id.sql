ALTER TABLE games ADD COLUMN game_id CHAR(6);

CREATE FUNCTION public.generate_game_public_id() RETURNS CHAR(6)
LANGUAGE plpgsql VOLATILE
SET search_path = public, pg_temp
AS $$
DECLARE
    candidate TEXT;
BEGIN
    PERFORM pg_advisory_xact_lock(2025, 104);
    LOOP
        candidate := lower(substr(replace(gen_random_uuid()::text, '-', ''), 1, 6));
        IF NOT EXISTS (SELECT 1 FROM games WHERE game_id = candidate::CHAR(6)) THEN
            RETURN candidate::CHAR(6);
        END IF;
    END LOOP;
END;
$$;

ALTER TABLE games ALTER COLUMN game_id SET DEFAULT public.generate_game_public_id();

DO $$
DECLARE
    row_id INTEGER;
    new_public_id CHAR(6);
BEGIN
    FOR row_id IN SELECT id FROM games ORDER BY id LOOP
        new_public_id := public.generate_game_public_id();
        UPDATE games SET game_id = new_public_id WHERE id = row_id;
    END LOOP;
END;
$$;

ALTER TABLE games
    ALTER COLUMN game_id SET NOT NULL,
    ADD CONSTRAINT games_game_id_key UNIQUE (game_id),
    ADD CONSTRAINT games_game_id_format CHECK (game_id ~ '^[0-9a-f]{6}$');
