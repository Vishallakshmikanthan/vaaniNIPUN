import React, { useCallback, useEffect, useState } from "react";
import { Link, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import type { LanguagePackBundle, PackManifest, UserRole } from "@vaani/contracts";
import {
  fetchClasses,
  fetchClassRoster,
  fetchLanguagePackBundle,
  fetchPackManifests,
  flushOutboxToServer,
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
import { NipunAlignmentHubView } from "./components/NipunAlignmentHubView";
import { PrivacyAndAuditView } from "./components/PrivacyAndAuditView";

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
    localStorage.setItem("vaani_ui_lang", uiLang);
    fetchLanguagePackBundle(uiLang, simulateOffline).then(setUiPack).catch(() => null);
  }, [uiLang, simulateOffline]);

  useEffect(() => {
    localStorage.setItem("vaani_reading_lang", readingLang);
    fetchLanguagePackBundle(readingLang, simulateOffline).then(setReadingPack).catch(() => null);
  }, [readingLang, simulateOffline]);

  useEffect(() => {
    localStorage.setItem("vaani_state_code", activeStateCode);
  }, [activeStateCode]);

  useEffect(() => {
    void refreshRosterData();
  }, [refreshRosterData]);

  useEffect(() => {
    if (!simulateOffline) {
      flushOutboxToServer("", false)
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

  const handleLaunchStudentObservation = (stu: StudentRosterItem, classOverride?: string) => {
    if (classOverride && classOverride !== activeClassId) {
      setActiveClassId(classOverride);
    }
    setSelectedStudent(stu);
    if (stu.preferred_lang) {
      setReadingLang(stu.preferred_lang);
    }
    navigate(`/assess/ready?student=${encodeURIComponent(stu.id)}`);
  };

  const activeClass = classes.find((c) => c.id === activeClassId) ?? classes[0];
  const uiStrings = uiPack?.ui ?? {};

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
          await flushOutboxToServer("", simulateOffline);
          await refreshRosterData();
        }}
        onQuickDemo={() => handleQuickDemo()}
      />

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 sm:py-8">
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

          <Route path="/assess" element={<Navigate to="/assess/ready" replace />} />
          <Route
            path="/assess/:stage"
            element={
              readingPack ? (
                <AssessmentStudioView
                  pack={readingPack}
                  classId={activeClassId}
                  schoolName={activeClass?.school_name || "PM SHRI Govt Primary School, Rampur"}
                  udiseCode={activeClass?.udise_code || "09140200102"}
                  activeStateCode={activeStateCode}
                  roster={roster}
                  initialStudent={selectedStudent}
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
                onLaunchStudent={(stu, clsId) => handleLaunchStudentObservation(stu, clsId)}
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

          <Route
            path="/spot-check"
            element={
              <RosterAndAnalyticsView
                role={role}
                classes={classes}
                activeClassId={activeClassId}
                onSelectClass={setActiveClassId}
                roster={roster}
                manifests={manifests}
                simulateOffline={simulateOffline}
                spotCheckMode={true}
                onRefreshRoster={() => void refreshRosterData()}
                onStartStudent={(stu) => handleLaunchStudentObservation(stu)}
              />
            }
          />

          <Route
            path="/languages"
            element={
              <PacksAndGovernanceView
                manifests={manifests}
                activeStateCode={activeStateCode}
                onSelectStateCode={setActiveStateCode}
                simulateOffline={simulateOffline}
                focusMode="languages"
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
              />
            }
          />

          <Route
            path="/scert"
            element={
              <PacksAndGovernanceView
                manifests={manifests}
                activeStateCode={activeStateCode}
                onSelectStateCode={setActiveStateCode}
                simulateOffline={simulateOffline}
                focusMode="scert"
              />
            }
          />
          <Route path="/packs" element={<Navigate to="/languages" replace />} />

          <Route path="/nipun" element={<NipunAlignmentHubView />} />

          <Route
            path="/privacy"
            element={
              <PrivacyAndAuditView
                roster={roster}
                uiLang={uiLang}
                simulateOffline={simulateOffline}
                onRosterChanged={() => void refreshRosterData()}
              />
            }
          />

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
                  Jump directly to any active VaaniNIPUN v2 classroom route below:
                </p>
                <div className="mt-5 flex flex-wrap justify-center gap-2">
                  {[
                    ["/", "Classroom Brief"],
                    ["/assess/ready", "5-Stage Studio"],
                    ["/multigrade", "Multigrade Hub"],
                    ["/roster", "Roster & Drill"],
                    ["/spot-check", "ARP Spot Check"],
                    ["/languages/hi-IN", "18 Languages"],
                    ["/scert", "SCERT & ASR"],
                    ["/nipun", "NIPUN & PDFs"],
                    ["/privacy", "Privacy & Audit"],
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
