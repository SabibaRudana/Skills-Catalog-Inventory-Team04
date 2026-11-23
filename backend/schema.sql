-- schema.sql — creates the four tables for the Workforce Planner.
-- Run this once against an empty database before the seed script.

-- organization and person point at each other, so organization is created
-- first without its manager foreign key, which is added at the bottom.
CREATE TABLE IF NOT EXISTS organization (
    organization_id INTEGER PRIMARY KEY,
    organization_name VARCHAR(200) NOT NULL,
    organization_manager_person_id INTEGER
);

CREATE TABLE IF NOT EXISTS person (
    person_id INTEGER PRIMARY KEY,
    person_name VARCHAR(200) NOT NULL,
    manager_person_id INTEGER REFERENCES person (person_id),
    organization_id INTEGER REFERENCES organization (organization_id),
    is_admin SMALLINT NOT NULL DEFAULT 0
);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'fk_organization_manager'
    ) THEN
        ALTER TABLE organization
            ADD CONSTRAINT fk_organization_manager
            FOREIGN KEY (organization_manager_person_id) REFERENCES person (person_id);
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS skill (
    skill_id SERIAL PRIMARY KEY,
    skill_name VARCHAR(100) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL CHECK (status IN ('Approved', 'Canceled')),
    skill_type VARCHAR(20) NOT NULL CHECK (skill_type IN ('Knowledge', 'Experience', 'Technology', 'Other'))
);

CREATE TABLE IF NOT EXISTS person_skill (
    person_id INTEGER NOT NULL REFERENCES person (person_id),
    skill_id INTEGER NOT NULL REFERENCES skill (skill_id),
    status VARCHAR(20) NOT NULL CHECK (status IN ('Requested', 'Approved', 'Canceled')),
    PRIMARY KEY (person_id, skill_id)
);
