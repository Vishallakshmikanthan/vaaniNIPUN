import React, { useCallback, useEffect, useState } from "react";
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
import { TopStudioBar, type StudioTab } from "./components/TopStudioBar";
import { ClassroomBriefView } from "./components/ClassroomBriefView";
import { AssessmentStudioView } from "./components/AssessmentStudioView";
import { RosterAndAnalyticsView } from "./components/RosterAndAnalyticsView";
import { PacksAndGovernanceView } from "./components/PacksAndGovernanceView";
import { PrivacyAndAuditView } from "./components/PrivacyAndAuditView";

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<StudioTab>("brief");
  const [manifests, setManifests] = useState<PackManifest[]>([]);
  const [uiLang, setUiLang] = useState<string>(
    () => localStorage.getItem("vaani_ui_lang") || "en-IN"
  );
  const [readingLang, setReadingLang] = useState<string>(
    () => localStorage.getItem("vaani_reading_lang") || "hi-IN"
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
        // Handled in role view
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
    void refreshRosterData();
  }, [refreshRosterData]);

  // Auto-flush outbox when switching back online
  useEffect(() => {
    if (!simulateOffline) {
      flushOutboxToServer("", false)
        .then(() => refreshRosterData())
        .catch(() => null);
    }
  }, [simulateOffline, refreshRosterData]);

  const handleQuickDemo = (langOverride?: string) => {
    if (langOverride && langOverride !== readingLang) {
      setReadingLang(langOverride);
    }
    setActiveTab("assess");
    setDemoTrigger((n) => n + 1);
  };

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [activeTab]);

  const activeClass = classes.find((c) => c.id === activeClassId) ?? classes[0];
  const uiStrings = uiPack?.ui ?? {};

  return (
    <div className="studio-dot-canvas min-h-screen flex flex-col">
      <TopStudioBar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        manifests={manifests}
        uiLang={uiLang}
        setUiLang={setUiLang}
        readingLang={readingLang}
        setReadingLang={setReadingLang}
        uiStrings={uiStrings}
        role={role}
        setRole={(r) => {
          setRole(r);
          if (r === "crp_brp") setActiveTab("roster");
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
        {activeTab === "brief" && (
          <ClassroomBriefView
            manifests={manifests}
            readingLang={readingLang}
            onSelectReadingLang={(code) => {
              setReadingLang(code);
            }}
            classes={classes}
            activeClassId={activeClassId}
            onSelectClass={setActiveClassId}
            roster={roster}
            onStartStudentAssessment={(stu) => {
              setSelectedStudent(stu);
              setReadingLang(stu.preferred_lang || readingLang);
              setActiveTab("assess");
            }}
            onQuickDemo={handleQuickDemo}
            onOpenRosterTab={() => setActiveTab("roster")}
            uiStrings={uiStrings}
          />
        )}

        {activeTab === "assess" && readingPack && (
          <AssessmentStudioView
            pack={readingPack}
            classId={activeClassId}
            schoolName={activeClass?.school_name || "PM SHRI Govt Primary School, Rampur"}
            udiseCode={activeClass?.udise_code || "09140200102"}
            initialStudent={selectedStudent}
            autoRunDemoTrigger={demoTrigger}
            simulateOffline={simulateOffline}
            onAssessmentSaved={() => {
              void refreshRosterData();
            }}
            uiStrings={uiStrings}
          />
        )}

        {activeTab === "roster" && (
          <RosterAndAnalyticsView
            role={role}
            classes={classes}
            activeClassId={activeClassId}
            onSelectClass={setActiveClassId}
            roster={roster}
            simulateOffline={simulateOffline}
            onRefreshRoster={() => void refreshRosterData()}
            onStartStudent={(stu) => {
              setSelectedStudent(stu);
              setReadingLang(stu.preferred_lang || readingLang);
              setActiveTab("assess");
            }}
          />
        )}

        {activeTab === "packs" && (
          <PacksAndGovernanceView
            manifests={manifests}
            simulateOffline={simulateOffline}
          />
        )}

        {activeTab === "privacy" && (
          <PrivacyAndAuditView
            roster={roster}
            uiLang={uiLang}
            simulateOffline={simulateOffline}
            onRosterChanged={() => void refreshRosterData()}
          />
        )}
      </main>

      <footer className="no-print border-t border-black/[0.07] bg-white/60 py-4 text-center text-xs text-[#5C5952]">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-6">
          <span>
            {uiStrings["ethics.footer"] ||
              "Instructional screening aid — teacher verified. Never used for public ranking."}
          </span>
          <span className="font-mono-tech text-[11px]">
            VaaniNIPUN Engine v1.0.0 · 12 Indic Packs · Register-Ready Export (No Public Write API Claimed)
          </span>
        </div>
      </footer>
    </div>
  );
};
