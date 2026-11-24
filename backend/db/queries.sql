-- queries.sql — ready-made SQL for the features not built yet.
-- Use with SQLAlchemy: db.execute(text(query), {"manager_id": 8})
-- Error codes (err.orig.sqlstate): 23505 duplicate, 23503 in use or not found,
-- 23514 rule broken (e.g. skill canceled in the catalog).
-- Reference only, not a script to run.

-- =====================================================================
-- Resource Manager (RM-01 to RM-10)
-- =====================================================================

-- RM-01 My Team
SELECT person_id, person_name, department, approved_skill_count, pending_request_count
FROM v_team_summary
WHERE manager_person_id = :manager_id
ORDER BY person_name;

-- Is this person a direct report? (check before every RM action)
SELECT EXISTS (SELECT 1 FROM person WHERE person_id = :person_id AND manager_person_id = :manager_id);

-- RM-02 a person's skill profile
SELECT person_skill_id, skill_id, skill_name, skill_type, skill_catalog_status,
       proficiency, proficiency_name, status, requested_date, employee_note,
       reviewed_by, reviewed_date, review_note
FROM v_person_skill_detail
WHERE person_id = :person_id
ORDER BY status, skill_name;

-- RM-03 skills that can be assigned
SELECT skill_id, skill_name, skill_type FROM skill WHERE status = 'Approved' ORDER BY skill_type, skill_name;

-- Proficiency levels for a skill
SELECT level_rank, level_name FROM proficiency_level WHERE skill_id = :skill_id ORDER BY level_rank;

-- RM-03 manager adds a skill (Approved right away)
INSERT INTO person_skill (person_id, skill_id, proficiency, status, requested_by, reviewed_by, reviewed_date)
VALUES (:person_id, :skill_id, :proficiency, 'Approved', :manager_id, :manager_id, now());

-- RM-04 remove a skill
UPDATE person_skill
SET status = 'Canceled', reviewed_by = :manager_id, reviewed_date = now(), review_note = :reason
WHERE person_id = :person_id AND skill_id = :skill_id AND status = 'Approved';

-- RM-05 change proficiency or bring back a Canceled skill
UPDATE person_skill
SET proficiency = :proficiency, status = 'Approved', reviewed_by = :manager_id, reviewed_date = now()
WHERE person_id = :person_id AND skill_id = :skill_id;

-- RM-06 pending requests
SELECT person_skill_id, person_id, person_name, skill_id, skill_name, skill_type,
       proficiency_name, requested_date, employee_note
FROM v_person_skill_detail
WHERE manager_person_id = :manager_id AND status = 'Requested'
ORDER BY requested_date;

-- RM-07 one request
SELECT * FROM v_person_skill_detail WHERE person_skill_id = :request_id;

-- RM-07 approve / RM-08 reject (:new_status = 'Approved' or 'Canceled')
UPDATE person_skill
SET status = :new_status, reviewed_by = :manager_id, reviewed_date = now(), review_note = :note
WHERE person_skill_id = :request_id AND status = 'Requested';

-- RM-09 bulk approve/reject
UPDATE person_skill
SET status = :new_status, reviewed_by = :manager_id, reviewed_date = now()
WHERE person_skill_id = ANY(:request_ids) AND status = 'Requested';

-- RM-10 find team members with a skill
SELECT person_id, person_name, proficiency, proficiency_name
FROM v_person_skill_detail
WHERE manager_person_id = :manager_id AND skill_id = :skill_id AND status = 'Approved'
ORDER BY proficiency DESC, person_name;

-- =====================================================================
-- Workforce Planner additions (WP-02, WP-05, WP-06, WP-07)
-- =====================================================================

-- WP-02 people who have a skill
SELECT person_id, person_name, proficiency_name
FROM v_person_skill_detail
WHERE skill_id = :skill_id AND status = 'Approved'
ORDER BY person_name;

-- WP-03 / WP-04 set a skill's description
UPDATE skill SET description = :description WHERE skill_id = :skill_id;

-- WP-05 skill types
SELECT t.skill_type, (SELECT count(*) FROM skill s WHERE s.skill_type = t.skill_type) AS skill_count
FROM skill_type t ORDER BY t.skill_type;
INSERT INTO skill_type (skill_type) VALUES (:name);
UPDATE skill_type SET skill_type = :new_name WHERE skill_type = :old_name;
DELETE FROM skill_type WHERE skill_type = :name;

-- WP-06 search skills by name
SELECT skill_id, skill_name, skill_type, status FROM skill
WHERE skill_name ILIKE '%' || :search || '%'
ORDER BY skill_name;

-- WP-07 proficiency levels
INSERT INTO proficiency_level (skill_id, level_rank, level_name) VALUES (:skill_id, :rank, :name);
UPDATE proficiency_level SET level_name = :name WHERE skill_id = :skill_id AND level_rank = :rank;
DELETE FROM proficiency_level WHERE skill_id = :skill_id AND level_rank = :rank;

-- =====================================================================
-- General User additions (GU-01, GU-06, GU-08)
-- =====================================================================

-- GU-01 a person's roles
SELECT is_resource_manager, is_org_leader, is_workforce_planner, is_business_ops
FROM v_person_roles WHERE person_id = :person_id;

-- GU-06 my requests
SELECT d.skill_name, d.status, d.requested_date, r.person_name AS reviewer, d.reviewed_date,
       COALESCE(d.review_note, 'No reason provided.') AS review_note
FROM v_person_skill_detail d
LEFT JOIN person r ON r.person_id = d.reviewed_by
WHERE d.person_id = :person_id
ORDER BY d.requested_date DESC;

-- GU-08 find people with a skill
SELECT d.person_id, d.person_name, o.organization_name, m.person_name AS manager, d.proficiency_name
FROM v_person_skill_detail d
JOIN organization o ON o.organization_id = d.organization_id
LEFT JOIN person m ON m.person_id = d.manager_person_id
WHERE d.skill_id = :skill_id AND d.status = 'Approved'
  AND (CAST(:organization_id AS INTEGER) IS NULL OR d.organization_id = :organization_id)
ORDER BY d.proficiency DESC, d.person_name;

-- =====================================================================
-- Organizational Leader (OL-01, OL-02)
-- =====================================================================

-- OL-01 skills in an organization
SELECT d.skill_id, d.skill_name, d.skill_type, count(*) AS people
FROM v_person_skill_detail d
WHERE d.organization_id = :organization_id AND d.status = 'Approved' AND d.skill_catalog_status = 'Approved'
GROUP BY d.skill_id, d.skill_name, d.skill_type
ORDER BY people DESC, d.skill_name;

-- OL-02 people in an organization with a skill
SELECT d.person_id, d.person_name, m.person_name AS manager, d.proficiency_name
FROM v_person_skill_detail d
LEFT JOIN person m ON m.person_id = d.manager_person_id
WHERE d.organization_id = :organization_id AND d.skill_id = :skill_id AND d.status = 'Approved'
ORDER BY d.proficiency DESC, d.person_name;

-- =====================================================================
-- Business Operations (BO-01 to BO-04)
-- =====================================================================

-- BO-01 import a skill
INSERT INTO skill (skill_name, status, skill_type, description)
VALUES (:name, 'Approved', :skill_type, :description)
ON CONFLICT DO NOTHING
RETURNING skill_id;   -- no row = duplicate

-- BO-02 import a person's skill
INSERT INTO person_skill (person_id, skill_id, proficiency, status, requested_by, reviewed_by, reviewed_date)
VALUES (:person_id, :skill_id, :proficiency, 'Approved', :imported_by, :imported_by, now())
ON CONFLICT (person_id, skill_id) DO NOTHING
RETURNING person_skill_id;   -- no row = duplicate

-- BO-03 import log
INSERT INTO import_job (dataset, file_name, imported_by, added_count, rejected_count)
VALUES (:dataset, :file_name, :imported_by, :added, :rejected)
RETURNING import_id;
INSERT INTO rejected_row (import_id, row_number, raw_data, reason) VALUES (:import_id, :row_number, :raw_data, :reason);
SELECT row_id, row_number, raw_data, reason FROM rejected_row WHERE import_id = :import_id AND NOT resolved ORDER BY row_number;
UPDATE rejected_row SET resolved = TRUE WHERE row_id = :row_id;

-- BO-04 export
SELECT person_id, person_name, skill_name, skill_type, proficiency_name, status
FROM v_person_skill_detail
WHERE CAST(:status AS VARCHAR) IS NULL OR status = :status
ORDER BY person_id, skill_name;
