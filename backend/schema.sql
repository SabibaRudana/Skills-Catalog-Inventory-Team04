-- schema.sql — all tables, rules and views for the app.
-- Safe to run again: it only adds what is missing and never deletes data.
-- Names and status words follow the sponsor's spreadsheet.

SET client_min_messages = warning;  -- hide "already exists" notices

-- =====================================================================
-- 1. Organization structure
-- =====================================================================

-- organization's manager key is added after person exists.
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
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_organization_manager') THEN
        ALTER TABLE organization
            ADD CONSTRAINT fk_organization_manager
            FOREIGN KEY (organization_manager_person_id) REFERENCES person (person_id);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'person_is_admin_0_or_1') THEN
        ALTER TABLE person ADD CONSTRAINT person_is_admin_0_or_1 CHECK (is_admin IN (0, 1));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'person_not_own_manager') THEN
        ALTER TABLE person ADD CONSTRAINT person_not_own_manager
            CHECK (manager_person_id IS NULL OR manager_person_id <> person_id);
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS person_manager_idx ON person (manager_person_id);         -- RM-01
CREATE INDEX IF NOT EXISTS person_organization_idx ON person (organization_id);      -- OL-01, OL-02

-- =====================================================================
-- 2. Skills catalog
-- =====================================================================

-- Skill types as a table so they can be added or renamed (WP-05).
CREATE TABLE IF NOT EXISTS skill_type (
    skill_type VARCHAR(20) PRIMARY KEY
);
INSERT INTO skill_type (skill_type)
VALUES ('Technology'), ('Experience'), ('Knowledge'), ('Other')
ON CONFLICT DO NOTHING;

CREATE TABLE IF NOT EXISTS skill (
    skill_id SERIAL PRIMARY KEY,
    skill_name VARCHAR(100) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL CHECK (status IN ('Approved', 'Canceled')),
    skill_type VARCHAR(20) NOT NULL
);
ALTER TABLE skill ADD COLUMN IF NOT EXISTS description TEXT;
ALTER TABLE skill ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT now();
ALTER TABLE skill ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT now();

DO $$
BEGIN
    -- Replace the old fixed list of types with a link to skill_type.
    IF EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'skill_skill_type_check') THEN
        ALTER TABLE skill DROP CONSTRAINT skill_skill_type_check;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_skill_skill_type') THEN
        ALTER TABLE skill ADD CONSTRAINT fk_skill_skill_type
            FOREIGN KEY (skill_type) REFERENCES skill_type (skill_type) ON UPDATE CASCADE;
    END IF;
END $$;

-- Skill names are unique, ignoring capitals (WP-03).
CREATE UNIQUE INDEX IF NOT EXISTS skill_name_unique_ci ON skill (lower(skill_name));
CREATE INDEX IF NOT EXISTS skill_type_idx ON skill (skill_type);

-- Proficiency levels per skill (WP-07). 1 = lowest.
CREATE TABLE IF NOT EXISTS proficiency_level (
    skill_id INTEGER NOT NULL REFERENCES skill (skill_id) ON DELETE CASCADE,
    level_rank SMALLINT NOT NULL CHECK (level_rank BETWEEN 1 AND 10),
    level_name VARCHAR(40) NOT NULL,
    PRIMARY KEY (skill_id, level_rank),
    UNIQUE (skill_id, level_name)
);
-- Add default levels to skills that do not have any.
INSERT INTO proficiency_level (skill_id, level_rank, level_name)
SELECT s.skill_id, l.level_rank, l.level_name
FROM skill s
CROSS JOIN (VALUES (1, 'Beginner'), (2, 'Intermediate'), (3, 'Expert')) AS l (level_rank, level_name)
WHERE NOT EXISTS (SELECT 1 FROM proficiency_level p WHERE p.skill_id = s.skill_id)
ON CONFLICT DO NOTHING;

-- =====================================================================
-- 3. Skills inventory
-- =====================================================================

-- One row per person and skill. Never deleted; set to 'Canceled' instead.
CREATE TABLE IF NOT EXISTS person_skill (
    person_id INTEGER NOT NULL REFERENCES person (person_id),
    skill_id INTEGER NOT NULL REFERENCES skill (skill_id),
    status VARCHAR(20) NOT NULL CHECK (status IN ('Requested', 'Approved', 'Canceled')),
    PRIMARY KEY (person_id, skill_id)
);
-- Request id and review details for the Resource Manager (RM-03 to RM-08).
ALTER TABLE person_skill ADD COLUMN IF NOT EXISTS person_skill_id SERIAL;
ALTER TABLE person_skill ADD COLUMN IF NOT EXISTS proficiency SMALLINT NOT NULL DEFAULT 1;
ALTER TABLE person_skill ADD COLUMN IF NOT EXISTS requested_by INTEGER REFERENCES person (person_id);  -- NULL = self
ALTER TABLE person_skill ADD COLUMN IF NOT EXISTS requested_date TIMESTAMPTZ NOT NULL DEFAULT now();
ALTER TABLE person_skill ADD COLUMN IF NOT EXISTS employee_note TEXT;
ALTER TABLE person_skill ADD COLUMN IF NOT EXISTS reviewed_by INTEGER REFERENCES person (person_id);
ALTER TABLE person_skill ADD COLUMN IF NOT EXISTS reviewed_date TIMESTAMPTZ;
ALTER TABLE person_skill ADD COLUMN IF NOT EXISTS review_note TEXT;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'person_skill_id_unique') THEN
        ALTER TABLE person_skill ADD CONSTRAINT person_skill_id_unique UNIQUE (person_skill_id);
    END IF;
    -- Proficiency must be a defined level for the skill.
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'fk_person_skill_level') THEN
        ALTER TABLE person_skill ADD CONSTRAINT fk_person_skill_level
            FOREIGN KEY (skill_id, proficiency) REFERENCES proficiency_level (skill_id, level_rank);
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS person_skill_skill_status_idx ON person_skill (skill_id, status);  -- counts
CREATE INDEX IF NOT EXISTS person_skill_requested_idx ON person_skill (status) WHERE status = 'Requested';  -- RM-06

-- =====================================================================
-- 4. Projects (Organizational Leader use cases)
-- =====================================================================

CREATE TABLE IF NOT EXISTS project (
    project_id SERIAL PRIMARY KEY,
    project_name VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'Approved' CHECK (status IN ('Approved', 'Canceled')),
    project_owning_organization_id INTEGER NOT NULL REFERENCES organization (organization_id),
    project_start_date DATE NOT NULL,
    project_end_date DATE NOT NULL,
    CONSTRAINT project_dates_valid CHECK (project_end_date >= project_start_date)
);

CREATE TABLE IF NOT EXISTS project_skill_required (
    project_id INTEGER NOT NULL REFERENCES project (project_id),
    skill_id INTEGER NOT NULL REFERENCES skill (skill_id),
    status VARCHAR(20) NOT NULL DEFAULT 'Approved' CHECK (status IN ('Approved', 'Canceled')),
    PRIMARY KEY (project_id, skill_id)
);

CREATE TABLE IF NOT EXISTS person_project_assignment (
    person_id INTEGER NOT NULL REFERENCES person (person_id),
    project_id INTEGER NOT NULL REFERENCES project (project_id),
    status VARCHAR(20) NOT NULL DEFAULT 'Requested' CHECK (status IN ('Requested', 'Approved', 'Canceled')),
    requested_by INTEGER REFERENCES person (person_id),
    requested_date TIMESTAMPTZ NOT NULL DEFAULT now(),
    reviewed_by INTEGER REFERENCES person (person_id),
    reviewed_date TIMESTAMPTZ,
    PRIMARY KEY (person_id, project_id)
);

-- =====================================================================
-- 5. Bulk import log (Business Operations, BO-01 to BO-03)
-- =====================================================================

CREATE TABLE IF NOT EXISTS import_job (
    import_id SERIAL PRIMARY KEY,
    dataset VARCHAR(20) NOT NULL CHECK (dataset IN ('Skills Catalog', 'Skills Inventory')),
    file_name VARCHAR(255) NOT NULL,
    imported_by INTEGER NOT NULL REFERENCES person (person_id),
    import_date TIMESTAMPTZ NOT NULL DEFAULT now(),
    added_count INTEGER NOT NULL DEFAULT 0 CHECK (added_count >= 0),
    rejected_count INTEGER NOT NULL DEFAULT 0 CHECK (rejected_count >= 0)
);

CREATE TABLE IF NOT EXISTS rejected_row (
    row_id SERIAL PRIMARY KEY,
    import_id INTEGER NOT NULL REFERENCES import_job (import_id) ON DELETE CASCADE,
    row_number INTEGER NOT NULL,
    raw_data TEXT NOT NULL,
    reason VARCHAR(500) NOT NULL,
    resolved BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE (import_id, row_number)
);

-- =====================================================================
-- 6. Business-rule triggers
-- =====================================================================

-- A skill canceled in the catalog can't be newly given, approved or brought back.
CREATE OR REPLACE FUNCTION trg_block_canceled_skill() RETURNS trigger AS $$
DECLARE
    catalog_status VARCHAR(20);
BEGIN
    SELECT status INTO catalog_status FROM skill WHERE skill_id = NEW.skill_id;
    IF catalog_status = 'Canceled' AND (
         TG_OP = 'INSERT'
         OR (OLD.status = 'Canceled' AND NEW.status <> 'Canceled')
         OR (OLD.status = 'Requested' AND NEW.status = 'Approved')
       ) THEN
        RAISE EXCEPTION 'Skill % is canceled in the catalog and cannot be assigned', NEW.skill_id
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END $$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS person_skill_canceled_skill_check ON person_skill;
CREATE TRIGGER person_skill_canceled_skill_check
    BEFORE INSERT OR UPDATE ON person_skill
    FOR EACH ROW EXECUTE FUNCTION trg_block_canceled_skill();

-- Set reviewed_date when a request is decided.
CREATE OR REPLACE FUNCTION trg_stamp_review_date() RETURNS trigger AS $$
BEGIN
    IF NEW.status <> 'Requested' AND NEW.reviewed_date IS NULL
       AND (TG_OP = 'INSERT' OR OLD.status IS DISTINCT FROM NEW.status) THEN
        NEW.reviewed_date := now();
    END IF;
    IF TG_OP = 'UPDATE' AND OLD.status <> 'Requested' AND NEW.status = 'Requested' THEN
        -- requested again after a cancel: clear the old review
        NEW.requested_date := now();
        NEW.reviewed_by := NULL;
        NEW.reviewed_date := NULL;
        NEW.review_note := NULL;
    END IF;
    RETURN NEW;
END $$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS person_skill_stamp_review ON person_skill;
CREATE TRIGGER person_skill_stamp_review
    BEFORE INSERT OR UPDATE ON person_skill
    FOR EACH ROW EXECUTE FUNCTION trg_stamp_review_date();

-- New skills get Beginner, Intermediate and Expert.
CREATE OR REPLACE FUNCTION trg_default_levels() RETURNS trigger AS $$
BEGIN
    INSERT INTO proficiency_level (skill_id, level_rank, level_name)
    VALUES (NEW.skill_id, 1, 'Beginner'), (NEW.skill_id, 2, 'Intermediate'), (NEW.skill_id, 3, 'Expert')
    ON CONFLICT DO NOTHING;
    RETURN NEW;
END $$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS skill_default_levels ON skill;
CREATE TRIGGER skill_default_levels
    AFTER INSERT ON skill
    FOR EACH ROW EXECUTE FUNCTION trg_default_levels();

-- Keep skill.updated_at current.
CREATE OR REPLACE FUNCTION trg_touch_updated_at() RETURNS trigger AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END $$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS skill_touch_updated_at ON skill;
CREATE TRIGGER skill_touch_updated_at
    BEFORE UPDATE ON skill
    FOR EACH ROW EXECUTE FUNCTION trg_touch_updated_at();

-- =====================================================================
-- 7. Views for the main screens
-- =====================================================================

-- GU-01: each person's roles, worked out from the data.
CREATE OR REPLACE VIEW v_person_roles AS
SELECT p.person_id,
       p.person_name,
       p.organization_id,
       o.organization_name,
       p.manager_person_id,
       EXISTS (SELECT 1 FROM person r WHERE r.manager_person_id = p.person_id) AS is_resource_manager,
       EXISTS (SELECT 1 FROM organization x WHERE x.organization_manager_person_id = p.person_id) AS is_org_leader,
       (p.is_admin = 1) AS is_workforce_planner,
       (p.is_admin = 1) AS is_business_ops
FROM person p
LEFT JOIN organization o ON o.organization_id = p.organization_id;

-- WP-01: skills with their Approved holder count.
CREATE OR REPLACE VIEW v_skill_catalog AS
SELECT s.skill_id,
       s.skill_name,
       s.description,
       s.status,
       s.skill_type,
       (SELECT count(*) FROM person_skill ps
         WHERE ps.skill_id = s.skill_id AND ps.status = 'Approved') AS approved_resource_count
FROM skill s;

-- person_skill rows with names filled in.
CREATE OR REPLACE VIEW v_person_skill_detail AS
SELECT ps.person_skill_id,
       ps.person_id,
       p.person_name,
       p.manager_person_id,
       p.organization_id,
       ps.skill_id,
       s.skill_name,
       s.skill_type,
       s.status AS skill_catalog_status,
       ps.proficiency,
       pl.level_name AS proficiency_name,
       ps.status,
       ps.requested_by,
       ps.requested_date,
       ps.employee_note,
       ps.reviewed_by,
       ps.reviewed_date,
       ps.review_note
FROM person_skill ps
JOIN person p ON p.person_id = ps.person_id
JOIN skill s ON s.skill_id = ps.skill_id
LEFT JOIN proficiency_level pl ON pl.skill_id = ps.skill_id AND pl.level_rank = ps.proficiency;

-- RM-01: direct reports with approved and pending counts.
CREATE OR REPLACE VIEW v_team_summary AS
SELECT p.manager_person_id,
       p.person_id,
       p.person_name,
       o.organization_name AS department,
       count(ps.skill_id) FILTER (WHERE ps.status = 'Approved') AS approved_skill_count,
       count(ps.skill_id) FILTER (WHERE ps.status = 'Requested') AS pending_request_count
FROM person p
LEFT JOIN organization o ON o.organization_id = p.organization_id
LEFT JOIN person_skill ps ON ps.person_id = p.person_id
GROUP BY p.manager_person_id, p.person_id, p.person_name, o.organization_name;
