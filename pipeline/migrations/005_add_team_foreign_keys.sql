ALTER TABLE teams
    ADD CONSTRAINT teams_conference_id_fkey
        FOREIGN KEY (conference_id) REFERENCES conferences(id),
    ADD CONSTRAINT teams_division_id_fkey
        FOREIGN KEY (division_id) REFERENCES divisions(id),
    ADD CONSTRAINT teams_stadium_id_fkey
        FOREIGN KEY (stadium_id) REFERENCES stadiums(id);
