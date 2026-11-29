-- MOD-07b: Production PostgreSQL 16 Schema with `ltree` Hierarchy & Row-Level Security (RLS)
CREATE EXTENSION IF NOT EXISTS ltree;

CREATE TABLE IF NOT EXISTS orgs (
    id TEXT PRIMARY KEY,
    type TEXT NOT NULL CHECK (type IN ('state', 'district', 'block', 'cluster', 'school')),
    parent_id TEXT REFERENCES orgs(id),
    org_path ltree NOT NULL,
    udise_code TEXT,
    name TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_orgs_path_gist ON orgs USING GIST (org_path);

CREATE TABLE IF NOT EXISTS classes (
    id TEXT PRIMARY KEY,
    school_id TEXT NOT NULL REFERENCES orgs(id),
    org_path ltree NOT NULL,
    grade INTEGER NOT NULL CHECK (grade BETWEEN 1 AND 8),
    section TEXT NOT NULL,
    academic_year TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS students (
    id TEXT PRIMARY KEY,
    class_id TEXT NOT NULL REFERENCES classes(id) ON DELETE CASCADE,
    org_path ltree NOT NULL,
    roll_no INTEGER NOT NULL,
    student_ref TEXT NOT NULL UNIQUE,
    display_name TEXT,
    active_consent_id TEXT
);

CREATE TABLE IF NOT EXISTS assessments (
    id TEXT PRIMARY KEY,
    student_id TEXT NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    class_id TEXT NOT NULL REFERENCES classes(id),
    org_path ltree NOT NULL,
    passage_id TEXT NOT NULL,
    lang TEXT NOT NULL,
    grade INTEGER NOT NULL,
    mode TEXT NOT NULL,
    wcpm DOUBLE PRECISION NOT NULL,
    aksharas_per_min DOUBLE PRECISION NOT NULL,
    accuracy_pct DOUBLE PRECISION NOT NULL,
    cadence TEXT NOT NULL,
    benchmark_status TEXT NOT NULL,
    override_count INTEGER NOT NULL DEFAULT 0,
    approved BOOLEAN NOT NULL DEFAULT FALSE,
    result_json JSONB NOT NULL,
    engine_ver TEXT NOT NULL,
    pack_ver TEXT NOT NULL,
    benchmark_ver TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Enforce strict tenant isolation via session `app.current_org_path`
ALTER TABLE classes ENABLE ROW LEVEL SECURITY;
ALTER TABLE classes FORCE ROW LEVEL SECURITY;
CREATE POLICY classes_org_isolation ON classes
    USING (org_path <@ current_setting('app.current_org_path', true)::ltree);

ALTER TABLE students ENABLE ROW LEVEL SECURITY;
ALTER TABLE students FORCE ROW LEVEL SECURITY;
CREATE POLICY students_org_isolation ON students
    USING (org_path <@ current_setting('app.current_org_path', true)::ltree);

ALTER TABLE assessments ENABLE ROW LEVEL SECURITY;
ALTER TABLE assessments FORCE ROW LEVEL SECURITY;
CREATE POLICY assessments_org_isolation ON assessments
    USING (org_path <@ current_setting('app.current_org_path', true)::ltree);
