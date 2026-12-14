DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM teams t
        JOIN stadiums s ON s.stadium_id = t.stadium_id
        WHERE t.stadium_id IS NOT NULL
          AND s.team_id IS NOT NULL
          AND s.team_id <> t.team_id
    ) THEN
        RAISE EXCEPTION 'Conflicting team/stadium links; reconcile stadium ownership before dropping teams.stadium_id';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM teams
        WHERE stadium_id IS NOT NULL
        GROUP BY stadium_id
        HAVING count(*) > 1
    ) THEN
        RAISE EXCEPTION 'Multiple teams reference the same stadium; reconcile before dropping teams.stadium_id';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM teams t
        JOIN stadiums s ON s.team_id = t.team_id
        WHERE t.stadium_id IS NOT NULL
          AND s.stadium_id <> t.stadium_id
    ) THEN
        RAISE EXCEPTION 'A team owns a different stadium than its teams.stadium_id link; reconcile before dropping the column';
    END IF;
END;
$$;

UPDATE stadiums s
SET team_id = t.team_id
FROM teams t
WHERE t.stadium_id = s.stadium_id
  AND s.team_id IS NULL;

ALTER TABLE teams
    DROP CONSTRAINT teams_stadium_id_fkey,
    DROP COLUMN stadium_id;
