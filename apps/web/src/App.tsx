import React, { useCallback, useEffect, useState } from "react";
import { Link, Navigate, Route, Routes, useLocation, useNavigate, useParams } from "react-router-dom";
import type { LanguagePackBundle, PackManifest, UserRole } from "@vaani/contracts";
import {
  fetchClasses,
  fetchClassRoster,
  fetchLanguagePackBundle,
  fetchPackManifests,
  flushOutboxToServer,
  getApiBaseUrl,
  type ClassSummaryItem,
  type StudentRosterItem,
} from "./lib/apiClient";
import { localDB, requestPersistentStorage } from "./lib/localStore";
import { TopStudioBar } from "./components/TopStudioBar";
import { ClassroomBriefView } from "./components/ClassroomBriefView";
import { AssessmentStudioView } from "./components/AssessmentStudioView";
import { MultigradeHubView } from "./components/MultigradeHubView";
import { RosterAndAnalyticsView } from "./components/RosterAndAnalyticsView";
import { PacksAndGovernanceView } from "./components/PacksAndGovernanceView";
import { DocsAndMiscHubView } from "./components/DocsAndMiscHubView";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { AuthAndSetupModal } from "./components/AuthAndSetupModal";
import { ClassesAndRolloverView } from "./components/ClassesAndRolloverView";
import { StudentsAndImportView } from "./components/StudentsAndImportView";
import { ContentLibraryView } from "./components/ContentLibraryView";
import { RubricsHubView } from "./components/RubricsHubView";
import { MonitorAndReportsView } from "./components/MonitorAndReportsView";
import { AdminAndHelpView } from "./components/AdminAndHelpView";
import { clearAuthTokens, fetchAuthStatus, logoutSession, type AuthUserSession } from "./lib/schoolApi";

const LanguageTypoRedirect: React.FC = () => {
  const { langCode } = useParams<{ langCode?: string }>();
  return <Navigate to={langCode ? `/languages/${langCode}` : "/languages"} replace />;
};

export const App: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();

  const [manifests, setManifests] = useState<PackManifest[]>([]);
  const [uiLang, setUiLang] = useState<string>(
    () => localStorage.getItem("vaani_ui_lang") || "en-IN"
  );
  const [readingLang, setReadingLang] = useState<string>(
    () => localStorage.getItem("vaani_reading_lang") || "hi-IN"
  );
  const [activeStateCode, setActiveStateCode] = useState<string>(
    () => localStorage.getItem("vaani_state_code") || "NATIONAL_REFERENCE"
  );
  const [uiPack, setUiPack] = useState<LanguagePackBundle | null>(null);
  const [readingPack, setReadingPack] = useState<LanguagePackBundle | null>(null);

  const [role, setRole] = useState<UserRole>("teacher");
  const [classes, setClasses] = useState<ClassSummaryItem[]>([]);
  const [activeClassId, setActiveClassId] = useState<string>("cls-3a");
  const [roster, setRoster] = useState<StudentRosterItem[]>([]);
  const [selectedStudent, setSelectedStudent] = useState<StudentRosterItem | null>(null);

  const [simulateOffline, setSimulateOffline] = useState<boolean>(false);
  const [pendingOutbox, setPendingOutbox] = useState<number>(0);
  const [demoTrigger, setDemoTrigger] = useState<number>(0);

  const [demoBanner, setDemoBanner] = useState<boolean>(true);
  const [authUser, setAuthUser] = useState<AuthUserSession | null>(null);
  const [authModal, setAuthModal] = useState<"login" | "setup" | "change_password" | null>(null);

  const applyAuthUser = (u: AuthUserSession | null) => {
    setAuthUser(u);
    if (u) {
      setRole(u.role);
      setAuthModal(u.must_change_password ? "change_password" : null);
    }
  };

  useEffect(() => {
    void fetchAuthStatus(false).then((st) => {
      setDemoBanner(st.demo_banner);
      if (st.authenticated_user) applyAuthUser(st.authenticated_user);
      else if (st.needs_initial_setup && st.app_mode === "production") setAuthModal("setup");
      else if (st.app_mode === "production") setAuthModal("login");
    });
  }, []);

  const refreshOutboxCount = useCallback(async () => {
    const cnt = await localDB.sync_outbox.where("synced").equals(0).count();
    setPendingOutbox(cnt);
  }, []);

  const refreshRosterData = useCallback(async () => {
    const clsList = await fetchClasses(role, simulateOffline);
    setClasses(clsList);
    if (role === "teacher" || role === "head_teacher") {
      try {
        const stuList = await fetchClassRoster(activeClassId, role, simulateOffline);
        setRoster(stuList);
      } catch {
        // Handled in aggregate role view
      }
    }
    await refreshOutboxCount();
  }, [role, activeClassId, simulateOffline, refreshOutboxCount]);

  useEffect(() => {
    void requestPersistentStorage();
    fetchPackManifests(simulateOffline).then(setManifests).catch(() => null);
  }, [simulateOffline]);

  useEffect(() => {
    let active = true;
    localStorage.setItem("vaani_ui_lang", uiLang);
    fetchLanguagePackBundle(uiLang, simulateOffline)
      .then((b) => {
        if (active) setUiPack(b);
      })
      .catch(() => null);
    return () => {
      active = false;
    };
  }, [uiLang, simulateOffline]);

  useEffect(() => {
    let active = true;
    localStorage.setItem("vaani_reading_lang", readingLang);
    fetchLanguagePackBundle(readingLang, simulateOffline)
      .then((b) => {
        if (active) setReadingPack(b);
      })
      .catch(() => null);
    return () => {
      active = false;
    };
  }, [readingLang, simulateOffline]);

  useEffect(() => {
    localStorage.setItem("vaani_state_code", activeStateCode);
  }, [activeStateCode]);

  useEffect(() => {
    void refreshRosterData();
  }, [refreshRosterData]);

  useEffect(() => {
    if (!simulateOffline) {
      flushOutboxToServer(getApiBaseUrl(), false)
        .then(() => refreshRosterData())
        .catch(() => null);
    }
  }, [simulateOffline, refreshRosterData]);

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [location.pathname]);

  const handleQuickDemo = (langOverride?: string) => {
    if (langOverride && langOverride !== readingLang) {
      setReadingLang(langOverride);
    }
    navigate("/assess/reading");
    setDemoTrigger((n) => n + 1);
  };

  const handleLaunchStudentObservation = (
    stu: StudentRosterItem,
    classOverride?: string,
    overrideRoster?: StudentRosterItem[]
  ) => {
    if (classOverride && classOverride !== activeClassId) {
      setActiveClassId(classOverride);
    }
    if (overrideRoster && overrideRoster.length > 0) {
      setRoster(overrideRoster);
    }
    setSelectedStudent(stu);
    if (stu.preferred_lang && stu.preferred_lang !== readingLang) {
      setReadingLang(stu.preferred_lang);
    }
    navigate(`/assess/ready?student=${encodeURIComponent(stu.id)}`);
  };

  const handleLaunchStageStudio = (
    grade: number,
    classOverride?: string,
    overrideRoster?: StudentRosterItem[]
  ) => {
    if (classOverride && classOverride !== activeClassId) {
      setActiveClassId(classOverride);
    }
    if (overrideRoster && overrideRoster.length > 0) {
      setRoster(overrideRoster);
    }
    setSelectedStudent(null);
    navigate(`/assess/ready?grade=${grade}`);
  };

  const activeClass = classes.find((c) => c.id === activeClassId) ?? classes[0];
  const uiStrings = uiPack?.ui ?? {};
  const isReadingPackMatched = Boolean(readingPack && readingPack.manifest.code === readingLang);

  return (
    <div className="studio-dot-canvas min-h-screen flex flex-col">
      <TopStudioBar
        manifests={manifests}
        uiLang={uiLang}
        setUiLang={setUiLang}
        readingLang={readingLang}
        setReadingLang={setReadingLang}
        uiStrings={uiStrings}
        role={role}
        setRole={(r) => {
          setRole(r);
          if (r === "crp_brp") navigate("/roster");
        }}
        pendingOutbox={pendingOutbox}
        simulateOffline={simulateOffline}
        setSimulateOffline={setSimulateOffline}
        onFlushSync={async () => {
          await flushOutboxToServer(getApiBaseUrl(), simulateOffline);
          await refreshRosterData();
        }}
        onQuickDemo={() => handleQuickDemo()}
        demoBanner={demoBanner}
        authUser={authUser}
        onOpenSignIn={() => setAuthModal("login")}
        onSignOut={async () => {
          await logoutSession();
          clearAuthTokens();
          setAuthUser(null);
          setRole("teacher");
          await refreshRosterData();
        }}
      />

      {authModal && (
        <AuthAndSetupModal
          mode={authModal}
          manifests={manifests}
          onClose={authModal === "login" && demoBanner ? () => setAuthModal(null) : undefined}
          onAuthenticated={(u) => {
            applyAuthUser(u);
            void refreshRosterData();
          }}
        />
      )}

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 sm:py-8">
        <ErrorBoundary key={location.pathname.split("/")[1] || "home"}>
          <Routes>
            <Route
              path="/"
              element={
                <ClassroomBriefView
                  manifests={manifests}
                  readingLang={readingLang}
                  onSelectReadingLang={(code) => setReadingLang(code)}
                  classes={classes}
                  activeClassId={activeClassId}
                  onSelectClass={setActiveClassId}
                  roster={roster}
                  onStartStudentAssessment={(stu) => handleLaunchStudentObservation(stu)}
                  onQuickDemo={handleQuickDemo}
                  onOpenRosterTab={() => navigate("/roster")}
                  uiStrings={uiStrings}
                />
              }
            />

            <Route
              path="/classes"
              element={
                <ClassesAndRolloverView
                  role={role}
                  classes={classes}
                  activeClassId={activeClassId}
                  onSelectClass={setActiveClassId}
                  roster={roster}
                  manifests={manifests}
                  simulateOffline={simulateOffline}
                  onRefresh={() => void refreshRosterData()}
                />
              }
            />
            <Route
              path="/students"
              element={
                <StudentsAndImportView
                  role={role}
                  classes={classes}
                  activeClassId={activeClassId}
                  onSelectClass={setActiveClassId}
                  roster={roster}
                  manifests={manifests}
                  simulateOffline={simulateOffline}
                  onRefresh={() => void refreshRosterData()}
                  onObserveStudent={(stu) => handleLaunchStudentObservation(stu)}
                />
              }
            />
            <Route
              path="/library"
              element={
                <ContentLibraryView
                  role={role}
                  manifests={manifests}
                  readingLang={readingLang}
                  simulateOffline={simulateOffline}
                  onLaunchObserveWithPassage={(lang, pid, g) => {
                    if (lang !== readingLang) setReadingLang(lang);
                    setSelectedStudent(null);
                    navigate(`/assess/ready?grade=${g}&passage=${encodeURIComponent(pid)}`);
                  }}
                />
              }
            />
            <Route
              path="/rubrics"
              element={
                <RubricsHubView
                  role={role}
                  classes={classes}
                  activeClassId={activeClassId}
                  uiLang={uiLang}
                  simulateOffline={simulateOffline}
                  onRefresh={() => void refreshRosterData()}
                />
              }
            />
            {["/monitor", "/reports"].map((p) => (
              <Route
                key={p}
                path={p}
                element={
                  <MonitorAndReportsView
                    initialTab={p === "/monitor" ? "monitor" : "reports"}
                    role={role}
                    classes={classes}
                    activeClassId={activeClassId}
                    onSelectClass={setActiveClassId}
                    roster={roster}
                    simulateOffline={simulateOffline}
                    onObserveStudent={(stu) => handleLaunchStudentObservation(stu)}
                    onRefresh={() => void refreshRosterData()}
                  />
                }
              />
            ))}
            {["/admin", "/help"].map((p) => (
              <Route
                key={p}
                path={p}
                element={
                  <AdminAndHelpView
                    mode={p === "/admin" ? "admin" : "help"}
                    role={role}
                    classes={classes}
                    roster={roster}
                    manifests={manifests}
                    uiLang={uiLang}
                    simulateOffline={simulateOffline}
                    onRefresh={() => void refreshRosterData()}
                  />
                }
              />
            ))}

            <Route path="/assess" element={<Navigate to="/assess/ready" replace />} />
            <Route
              path="/assess/:stage"
              element={
                readingPack && isReadingPackMatched ? (
                  <AssessmentStudioView
                    pack={readingPack}
                    classId={activeClassId}
                    schoolName={activeClass?.school_name || "PM SHRI Govt Primary School, Rampur"}
                    udiseCode={activeClass?.udise_code || "09140200102"}
                    activeStateCode={activeStateCode}
                    roster={roster}
                    initialStudent={
                      new URLSearchParams(location.search).get("student") ? selectedStudent : null
                    }
                    autoRunDemoTrigger={demoTrigger}
                    simulateOffline={simulateOffline}
                    onAssessmentSaved={() => {
                      void refreshRosterData();
                    }}
                    onAdvanceToStudent={(nextStu) => {
                      setSelectedStudent(nextStu);
                      if (nextStu.preferred_lang && nextStu.preferred_lang !== readingLang) {
                        setReadingLang(nextStu.preferred_lang);
                      }
                      navigate(`/assess/ready?student=${encodeURIComponent(nextStu.id)}`);
                    }}
                    uiStrings={uiStrings}
                  />
                ) : (
                  <div className="rounded-3xl border border-black/10 bg-white p-8 text-center text-sm text-[#5C5952]">
                    Loading {readingLang} language pack…
                  </div>
                )
              }
            />

            <Route
              path="/multigrade"
              element={
                <MultigradeHubView
                  role={role}
                  classes={classes}
                  manifests={manifests}
                  simulateOffline={simulateOffline}
                  onLaunchStudent={(stu, clsId, mgRoster) =>
                    handleLaunchStudentObservation(stu, clsId, mgRoster)
                  }
                  onLaunchStage={(grade, clsId, mgRoster) =>
                    handleLaunchStageStudio(grade, clsId, mgRoster)
                  }
                />
              }
            />

            <Route
              path="/roster"
              element={
                <RosterAndAnalyticsView
                  role={role}
                  classes={classes}
                  activeClassId={activeClassId}
                  onSelectClass={setActiveClassId}
                  roster={roster}
                  manifests={manifests}
                  simulateOffline={simulateOffline}
                  spotCheckMode={false}
                  onRefreshRoster={() => void refreshRosterData()}
                  onStartStudent={(stu) => handleLaunchStudentObservation(stu)}
                />
              }
            />

            {/* Consolidated duplicate Spot Check route into Roster & Drill with spotCheck=1 */}
            <Route path="/spot-check" element={<Navigate to="/roster?spotCheck=1" replace />} />

            {/* 18 Indian Languages route + common typo redirects (/lanuguages, /language, /packs) */}
            <Route
              path="/languages"
              element={
                <PacksAndGovernanceView
                  manifests={manifests}
                  activeStateCode={activeStateCode}
                  onSelectStateCode={setActiveStateCode}
                  simulateOffline={simulateOffline}
                  focusMode="languages"
                  readingLang={readingLang}
                  onSelectReadingLang={setReadingLang}
                  onQuickDemo={handleQuickDemo}
                />
              }
            />
            <Route
              path="/languages/:langCode"
              element={
                <PacksAndGovernanceView
                  manifests={manifests}
                  activeStateCode={activeStateCode}
                  onSelectStateCode={setActiveStateCode}
                  simulateOffline={simulateOffline}
                  focusMode="languages"
                  readingLang={readingLang}
                  onSelectReadingLang={setReadingLang}
                  onQuickDemo={handleQuickDemo}
                />
              }
            />
            <Route path="/lanuguages" element={<Navigate to="/languages" replace />} />
            <Route path="/lanuguages/:langCode" element={<LanguageTypoRedirect />} />
            <Route path="/language" element={<Navigate to="/languages" replace />} />
            <Route path="/language/:langCode" element={<LanguageTypoRedirect />} />
            <Route path="/packs" element={<Navigate to="/languages" replace />} />

            {/* Unified Docs & Misc Hub (/docs, /docs/nipun, /docs/scert, /docs/privacy) + legacy redirects */}
            <Route path="/docs" element={<Navigate to="/docs/nipun" replace />} />
            <Route
              path="/docs/:section"
              element={
                <DocsAndMiscHubView
                  manifests={manifests}
                  activeStateCode={activeStateCode}
                  onSelectStateCode={setActiveStateCode}
                  roster={roster}
                  uiLang={uiLang}
                  simulateOffline={simulateOffline}
                  onRosterChanged={() => void refreshRosterData()}
                />
              }
            />
            <Route path="/nipun" element={<Navigate to="/docs/nipun" replace />} />
            <Route path="/scert" element={<Navigate to="/docs/scert" replace />} />
            <Route path="/privacy" element={<Navigate to="/docs/privacy" replace />} />
            <Route path="/misc" element={<Navigate to="/docs/nipun" replace />} />

            <Route
              path="*"
              element={
                <div className="mx-auto max-w-2xl rounded-[32px] border border-black/[0.08] bg-white p-8 text-center shadow-xs">
                  <div className="font-mono-tech text-xs font-bold uppercase text-[#FF4F1F]">
                    [ 404 · ROUTE NOT FOUND ]
                  </div>
                  <h1 className="mt-2 font-editorial text-3xl text-[#141413]">
                    Route `{location.pathname}` is not mapped
                  </h1>
                  <p className="mt-2 text-xs text-[#5C5952]">
                    Jump directly to any active VaaniNIPUN classroom or documentation route below:
                  </p>
                  <div className="mt-5 flex flex-wrap justify-center gap-2">
                    {[
                      ["/", "Classroom Brief"],
                      ["/assess/ready", "Reading Observation"],
                      ["/multigrade", "Multigrade Hub"],
                      ["/roster", "Roster & Drill"],
                      ["/languages", "18 Languages"],
                      ["/docs/nipun", "Docs & Misc"],
                    ].map(([path, lbl]) => (
                      <Link
                        key={path}
                        to={path}
                        className="rounded-full border border-black/15 bg-[#FAF8F4] px-4 py-2 text-xs font-semibold text-[#141413] hover:bg-[#141413] hover:text-white"
                      >
                        {lbl} ({path})
                      </Link>
                    ))}
                  </div>
                </div>
              }
            />
          </Routes>
        </ErrorBoundary>
      </main>

      <footer className="no-print border-t border-black/[0.07] bg-white/60 py-4 text-center text-xs text-[#5C5952]">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-6">
          <span>
            {uiStrings["ethics.footer"] ||
              "Stress-free school-based observation aid — teacher decides. Never used for child ranking [S1:p136]."}
          </span>
          <span className="font-mono-tech text-[11px]">
            VaaniNIPUN Engine v2.0.0 · 18 Indian Languages · Open reading_observation.v1 (Draft Mapping; No Live Gov API Claimed)
          </span>
        </div>
      </footer>
    </div>
  );
};
