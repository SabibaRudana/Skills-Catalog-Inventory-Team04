-- db_tests.sql — 26 database rule tests (DB-01 to DB-26 in the Test Plan).
-- Run with: python -m pytest   (or psql -d workforce_planner -f db/db_tests.sql)
-- Everything is rolled back at the end, so your data never changes.

\set QUIET on
\set ON_ERROR_STOP off
BEGIN;
\o /dev/null

CREATE TEMP TABLE results (id text, use_case text, description text, outcome text);

-- passes if the statement fails with the given error code
CREATE FUNCTION pg_temp.expect_error(p_id text, p_uc text, p_desc text, p_sql text, p_state text)
RETURNS void AS $$
BEGIN
    BEGIN
        EXECUTE p_sql;
        INSERT INTO results VALUES (p_id, p_uc, p_desc, 'FAIL (no error raised)');
    EXCEPTION WHEN OTHERS THEN
        INSERT INTO results VALUES (p_id, p_uc, p_desc,
            CASE WHEN SQLSTATE = p_state THEN 'PASS' ELSE 'FAIL (got ' || SQLSTATE || ': ' || SQLERRM || ')' END);
    END;
END $$ LANGUAGE plpgsql;

-- passes if the query returns TRUE
CREATE FUNCTION pg_temp.expect_true(p_id text, p_uc text, p_desc text, p_sql text)
RETURNS void AS $$
DECLARE ok boolean;
BEGIN
    EXECUTE p_sql INTO ok;
    INSERT INTO results VALUES (p_id, p_uc, p_desc, CASE WHEN ok THEN 'PASS' ELSE 'FAIL' END);
EXCEPTION WHEN OTHERS THEN
    INSERT INTO results VALUES (p_id, p_uc, p_desc, 'FAIL (' || SQLERRM || ')');
END $$ LANGUAGE plpgsql;

-- ---------- test data ----------
INSERT INTO skill (skill_name, status, skill_type) VALUES ('DB Test Skill One', 'Approved', 'Technology');
INSERT INTO skill (skill_name, status, skill_type) VALUES ('DB Test Skill Two', 'Approved', 'Knowledge');
INSERT INTO person_skill (person_id, skill_id, status, proficiency, reviewed_by)
SELECT 1, skill_id, 'Approved', 3, 8 FROM skill WHERE skill_name = 'DB Test Skill One';
INSERT INTO person_skill (person_id, skill_id, status)
SELECT 2, skill_id, 'Requested' FROM skill WHERE skill_name = 'DB Test Skill One';
INSERT INTO person_skill (person_id, skill_id, status, reviewed_by)
SELECT 3, skill_id, 'Canceled', 8 FROM skill WHERE skill_name = 'DB Test Skill One';
INSERT INTO person_skill (person_id, skill_id, status)
SELECT 4, skill_id, 'Requested' FROM skill WHERE skill_name = 'DB Test Skill Two';
CREATE TEMP TABLE t AS
SELECT (SELECT skill_id FROM skill WHERE skill_name = 'DB Test Skill One') AS s1,
       (SELECT skill_id FROM skill WHERE skill_name = 'DB Test Skill Two') AS s2;

-- ---------- sponsor data loaded ----------
SELECT pg_temp.expect_true('DB-01', 'Data load', 'Sponsor data loaded: 988 people, 7 organizations, skills 1-12',
  $q$SELECT (SELECT count(*) FROM person) = 988 AND (SELECT count(*) FROM organization) = 7
        AND (SELECT count(*) FROM skill WHERE skill_id BETWEEN 1 AND 12) = 12$q$);
SELECT pg_temp.expect_true('DB-02', 'Data load', 'Exactly one person at the top of the org chart (no manager)',
  $q$SELECT count(*) = 1 FROM person WHERE manager_person_id IS NULL$q$);
SELECT pg_temp.expect_true('DB-03', 'WP-07', 'Every skill has at least the 3 default proficiency levels',
  $q$SELECT bool_and(n >= 3) FROM (SELECT s.skill_id, count(p.level_rank) n FROM skill s
       LEFT JOIN proficiency_level p ON p.skill_id = s.skill_id GROUP BY s.skill_id) x$q$);

-- ---------- catalog (Workforce Planner) ----------
SELECT pg_temp.expect_error('DB-04', 'WP-03', 'Duplicate skill name rejected, ignoring capital letters',
  $q$INSERT INTO skill (skill_name, status, skill_type) VALUES ('JAVA', 'Approved', 'Technology')$q$, '23505');
SELECT pg_temp.expect_true('DB-05', 'WP-03', 'Valid new skill is saved and gets a new id',
  $q$WITH s AS (INSERT INTO skill (skill_name, status, skill_type) VALUES ('DB Test Skill New', 'Approved', 'Other') RETURNING skill_id)
     SELECT skill_id IS NOT NULL FROM s$q$);
SELECT pg_temp.expect_true('DB-06', 'WP-07', 'New skill gets Beginner, Intermediate and Expert automatically',
  $q$SELECT array_agg(level_name ORDER BY level_rank) = ARRAY['Beginner','Intermediate','Expert']::varchar[]
     FROM proficiency_level WHERE skill_id = (SELECT s1 FROM t)$q$);
SELECT pg_temp.expect_error('DB-07', 'WP-04', 'Invalid skill status rejected',
  $q$UPDATE skill SET status = 'Deleted' WHERE skill_id = (SELECT s1 FROM t)$q$, '23514');
SELECT pg_temp.expect_error('DB-08', 'WP-05', 'Cannot delete a skill type that still has skills',
  $q$DELETE FROM skill_type WHERE skill_type = 'Technology'$q$, '23503');
SELECT pg_temp.expect_error('DB-09', 'WP-07', 'Cannot remove a proficiency level that a person holds',
  $q$DELETE FROM proficiency_level WHERE skill_id = (SELECT s1 FROM t) AND level_rank = 3$q$, '23503');

-- ---------- canceled (retired) catalog skills ----------
SELECT pg_temp.expect_true('DB-10', 'WP-04', 'Canceling a skill in the catalog keeps existing Approved holders',
  $q$WITH u AS (UPDATE skill SET status = 'Canceled' WHERE skill_id = (SELECT s1 FROM t) RETURNING 1)
     SELECT (SELECT count(*) FROM u) = 1
        AND (SELECT status FROM person_skill WHERE person_id = 1 AND skill_id = (SELECT s1 FROM t)) = 'Approved'$q$);
SELECT pg_temp.expect_error('DB-11', 'WP-04, RM-03', 'Cannot give a canceled catalog skill to a new person',
  $q$INSERT INTO person_skill (person_id, skill_id, status) SELECT 5, s1, 'Approved' FROM t$q$, '23514');
SELECT pg_temp.expect_error('DB-12', 'RM-07', 'Cannot approve a request after the skill was canceled in the catalog',
  $q$UPDATE person_skill SET status = 'Approved' WHERE person_id = 2 AND skill_id = (SELECT s1 FROM t)$q$, '23514');
SELECT pg_temp.expect_error('DB-13', 'RM-05', 'Cannot reinstate a Canceled row for a canceled catalog skill',
  $q$UPDATE person_skill SET status = 'Approved' WHERE person_id = 3 AND skill_id = (SELECT s1 FROM t)$q$, '23514');

-- ---------- inventory (Resource Manager / General User) ----------
SELECT pg_temp.expect_error('DB-14', 'RM-03, GU-03', 'Same skill cannot be added twice to one person',
  $q$INSERT INTO person_skill (person_id, skill_id, status) SELECT 4, s2, 'Requested' FROM t$q$, '23505');
SELECT pg_temp.expect_error('DB-15', 'RM-05, WP-07', 'Proficiency outside the skill''s levels rejected',
  $q$UPDATE person_skill SET proficiency = 9 WHERE person_id = 4 AND skill_id = (SELECT s2 FROM t)$q$, '23503');
SELECT pg_temp.expect_true('DB-16', 'RM-07, RM-08', 'A decision is stamped with a review date automatically',
  $q$WITH u AS (UPDATE person_skill SET status = 'Approved', reviewed_by = 8
                 WHERE person_id = 4 AND skill_id = (SELECT s2 FROM t) RETURNING reviewed_date)
     SELECT reviewed_date IS NOT NULL FROM u$q$);
SELECT pg_temp.expect_error('DB-17', 'GU-03', 'Request for a person who does not exist rejected',
  $q$INSERT INTO person_skill (person_id, skill_id, status) SELECT 99999, s2, 'Requested' FROM t$q$, '23503');
SELECT pg_temp.expect_true('DB-18', 'RM-04, RM-08', 'Remove/reject keeps the row with status Canceled',
  $q$WITH u AS (UPDATE person_skill SET status = 'Canceled', reviewed_by = 8, review_note = 'test'
                 WHERE person_id = 4 AND skill_id = (SELECT s2 FROM t) RETURNING status)
     SELECT count(*) = 1 AND bool_and(status = 'Canceled') FROM u$q$);
SELECT pg_temp.expect_true('DB-19', 'RM-01', 'Team view counts only Approved skills and Requested badges',
  $q$SELECT bool_and(v.approved_skill_count = (SELECT count(*) FROM person_skill ps WHERE ps.person_id = v.person_id AND ps.status = 'Approved')
                 AND v.pending_request_count = (SELECT count(*) FROM person_skill ps WHERE ps.person_id = v.person_id AND ps.status = 'Requested'))
     FROM v_team_summary v WHERE v.manager_person_id = 8$q$);
SELECT pg_temp.expect_true('DB-20', 'WP-01', 'Catalog counter counts Approved holders only',
  $q$SELECT approved_resource_count = 1 FROM v_skill_catalog WHERE skill_id = (SELECT s1 FROM t)$q$);

-- ---------- organization structure and roles ----------
SELECT pg_temp.expect_error('DB-21', 'Integrity', 'Person cannot be their own manager',
  $q$UPDATE person SET manager_person_id = person_id WHERE person_id = 1$q$, '23514');
SELECT pg_temp.expect_true('DB-22', 'GU-01', 'Role view: person 8 is a Resource Manager, person 1 is not',
  $q$SELECT (SELECT is_resource_manager FROM v_person_roles WHERE person_id = 8)
        AND NOT (SELECT is_resource_manager FROM v_person_roles WHERE person_id = 1)$q$);
SELECT pg_temp.expect_true('DB-23', 'GU-01, OL-01', 'All 7 organization leaders found by the role view',
  $q$SELECT count(*) = 7 FROM v_person_roles WHERE is_org_leader$q$);

-- ---------- projects and imports ----------
SELECT pg_temp.expect_error('DB-24', 'OL-03', 'Project ending before it starts rejected',
  $q$INSERT INTO project (project_name, project_owning_organization_id, project_start_date, project_end_date)
     VALUES ('Bad dates', 1, '2026-12-01', '2026-01-01')$q$, '23514');
SELECT pg_temp.expect_true('DB-25', 'BO-02, NFR-8.1', 'Importing a duplicate person-skill pair adds nothing',
  $q$WITH x AS (INSERT INTO person_skill (person_id, skill_id, status) SELECT 4, s2, 'Approved' FROM t
               ON CONFLICT (person_id, skill_id) DO NOTHING RETURNING 1)
     SELECT count(*) = 0 FROM x$q$);
SELECT pg_temp.expect_error('DB-26', 'BO-03', 'Rejected row must belong to an existing import job',
  $q$INSERT INTO rejected_row (import_id, row_number, raw_data, reason) VALUES (99999, 1, 'x', 'y')$q$, '23503');

\o
\set QUIET off
SELECT id, use_case, outcome, description FROM results ORDER BY id;
SELECT count(*) FILTER (WHERE outcome = 'PASS') AS passed, count(*) AS total FROM results;
ROLLBACK;
