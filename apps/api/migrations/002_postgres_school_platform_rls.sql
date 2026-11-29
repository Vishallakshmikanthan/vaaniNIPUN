-- SP-01..SP-15: PostgreSQL Row-Level Security (RLS) Policies for School Platform Tables
-- Enforces `org_path` prefix/ltree isolation via `current_setting('app.current_org_path', true)`

DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY[
        'users',
        'revoked_tokens',
        'api_tokens',
        'teacher_class_assignments',
        'academic_years',
        'cycles',
        'rollover_batches',
        'import_jobs',
        'content_sources',
        'content_items',
        'student_level_state',
        'level_recommendations',
        'support_plans',
        'rubrics',
        'class_rubric_assignments',
        'rubric_ratings',
        'cycle_student_statuses',
        'anecdotal_notes',
        'consents',
        'guardian_reports',
        'rights_requests',
        'feedback_entries'
    ]
    LOOP
        IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = tbl) THEN
            EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY;', tbl);
            EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY;', tbl);
            EXECUTE format('DROP POLICY IF EXISTS %I_org_isolation ON %I;', tbl, tbl);
            EXECUTE format(
                'CREATE POLICY %I_org_isolation ON %I USING (org_path = current_setting(''app.current_org_path'', true) OR org_path LIKE current_setting(''app.current_org_path'', true) || ''.%%'' OR org_path = ''in_state'');',
                tbl,
                tbl
            );
        END IF;
    END LOOP;
END $$;
