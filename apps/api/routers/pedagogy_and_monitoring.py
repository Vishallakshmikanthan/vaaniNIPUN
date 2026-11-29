"""
School Platform Pedagogy, Content Library, Reading Ladder, 4-Dimension Rubrics,
Cycle Coverage, Classroom Monitoring, Guardian Reports & Bulk Exports Router (SP-05..SP-11).
"""

from __future__ import annotations

import json
import uuid
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from apps.api.auth import (
    CallerContext,
    can_caller_access_class,
    evaluate_student_ladder_and_recommendations,
    get_caller,
    get_db,
    is_direct_teacher_of_class,
    require_head_teacher,
    resolve_active_cycle,
    resolve_school_org,
)
from apps.api.db import (
    AssessmentModel,
    ClassModel,
    ClassRubricAssignmentModel,
    ConsentModel,
    ContentItemModel,
    ContentSourceModel,
    CycleModel,
    CycleStudentStatusModel,
    DEFAULT_SUPPORT_ACTIVITIES,
    GuardianReportModel,
    LevelRecommendationModel,
    OrgModel,
    ReadingLevelModel,
    RubricModel,
    RubricRatingModel,
    SYSTEM_RUBRIC_ID,
    StudentLevelStateModel,
    StudentModel,
    SupportPlanModel,
    append_audit_log,
    apply_rls_scope,
    is_within_org_scope,
    now_iso,
)
from apps.api.routers.school_admin_and_roster import purge_single_student_cascade
from apps.api.services.content_parser import (
    ContentUploadError,
    compute_content_metrics,
    detect_script_and_lang,
    extract_units_from_upload,
)
from apps.api.services.reports import (
    build_guardian_report_payload,
    render_class_csv,
    render_guardian_report_html,
    render_report_card_html,
    try_render_pdf_bytes,
)
from vaani_engine import load_pack

router = APIRouter()

FIXED_RUBRIC_DIMENSIONS = ("accuracy", "speed", "expression", "comprehension")


def content_item_to_passage_dict(item: ContentItemModel) -> dict[str, Any]:
    """Convert an approved school `ContentItemModel` into a `PassageItem`-compatible dict for Observe & Engine."""
    sentences = json.loads(item.sentences_json or "[]")
    metrics = json.loads(item.metrics_json or "{}")
    questions = json.loads(item.questions_json or "[]")
    ecl_codes = json.loads(item.ecl_codes_json or "[]")
    words_raw = item.text.split()
    sim_words = [
        {"text": w, "start_ms": i * 480, "end_ms": (i + 1) * 440, "gop_score": 0.92}
        for i, w in enumerate(words_raw)
    ]
    dur_ms = max(2000, len(words_raw) * 480)
    is_unknown = item.kind == "unknown_text"
    stage_kind = (
        "balvatika"
        if item.grade_min == 0
        else ("class1_sentences" if item.grade_min == 1 else "passage")
    )
    return {
        "id": item.id,
        "lang": item.lang,
        "grade": item.grade_min,
        "level": int(metrics.get("suggested_tier", 1)),
        "stage_kind": stage_kind,
        "title": item.title,
        "title_en": item.title,
        "text": item.text,
        "sentences": sentences,
        "sentence_count": int(metrics.get("sentence_count", len(sentences))),
        "word_count": int(metrics.get("word_count", len(words_raw))),
        "akshara_count": int(metrics.get("akshara_count", len(words_raw))),
        "conjunct_ratio": float(metrics.get("conjunct_ratio", 0.0)),
        "phrase_break_indices": [],
        "line_break_indices": [],
        "unknown_text_eligible": is_unknown,
        "content_kind": item.kind,
        "is_school_content": True,
        "review_status": item.review_status,
        "visibility": item.visibility,
        "version": item.version,
        "warnings": json.loads(item.warnings_json or "[]"),
        "ecl_codes": ecl_codes,
        "questions": questions,
        "author_note": "School-uploaded private reading text (rights attested by uploader).",
        "simulator": {
            "label": "School Passage Demo",
            "description": "Deterministic reading preview for school library text",
            "duration_ms": dur_ms,
            "transcript": item.text,
            "words": sim_words,
            "segments": [{"start_ms": 0, "end_ms": dur_ms}],
        },
    }


# ==============================================================================
# SP-05: CONTENT LIBRARY (SYLLABUS UPLOAD & ASSESSMENT PASSAGES)
# ==============================================================================


class ContentQuestionIn(BaseModel):
    id: str | None = None
    type: Literal["literal", "vocabulary", "inference"] = "literal"
    prompt: str = Field(min_length=2, max_length=300)
    prompt_en: str | None = None
    expected_answers: list[str] = Field(default_factory=list)


class ContentItemPatchPayload(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    text: str | None = None
    lang: str | None = None
    lang_confirmed: bool | None = None
    kind: Literal["known_text", "unknown_text"] | None = None
    grade_min: int | None = Field(default=None, ge=0, le=5)
    grade_max: int | None = Field(default=None, ge=0, le=5)
    visibility: Literal["school", "class"] | None = None
    class_id: str | None = None
    questions: list[ContentQuestionIn] | None = None
    ecl_codes: list[str] | None = None


class ContentApprovePayload(BaseModel):
    target_status: Literal["teacher_reviewed", "educator_signed_off"] = "educator_signed_off"
    lang_confirmed: bool = True


@router.post("/v1/content/upload", status_code=201)
async def api_upload_content(
    title: str = Form("Uploaded Reading Material"),
    source_kind: Literal["curriculum", "assessment_bank"] = Form("curriculum"),
    default_item_kind: Literal["known_text", "unknown_text"] = Form("known_text"),
    lang: str | None = Form(default=None),
    lang_confirmed: bool = Form(False),
    grade_min: int = Form(2),
    grade_max: int = Form(3),
    visibility: Literal["school", "class"] = Form("school"),
    class_id: str | None = Form(default=None),
    rights_attested: bool = Form(False),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("head_teacher", "teacher", "content_curator"):
        raise HTTPException(status_code=403, detail="Only school educators can upload reading content")
    if not rights_attested:
        raise HTTPException(
            status_code=422,
            detail="Uploader must confirm 'My school may use this text' (rights_attested=true) before uploading.",
        )

    sch = resolve_school_org(db, caller)
    raw_bytes = await file.read()
    try:
        raw_units = extract_units_from_upload(file.filename or "upload.txt", raw_bytes)
    except ContentUploadError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    src_id = f"csrc-{uuid.uuid4().hex[:8]}"
    db.add(
        ContentSourceModel(
            id=src_id,
            school_id=sch.id,
            org_path=sch.org_path,
            kind=source_kind,
            title=title.strip()[:200],
            filename=(file.filename or "upload")[:200],
            rights_attested=True,
            uploaded_by=caller.user_id,
            created_at=now_iso(),
            is_demo=False,
        )
    )

    created_items: list[dict[str, Any]] = []
    for u in raw_units:
        detected_script, suggested_lang = detect_script_and_lang(u["text"])
        eff_lang = lang or suggested_lang
        item_kind = u.get("kind") or ("known_text" if source_kind == "curriculum" and default_item_kind == "known_text" else default_item_kind)
        u_grade_min = int(u["grade"]) if u.get("grade") is not None else grade_min
        u_grade_max = int(u["grade"]) if u.get("grade") is not None else max(grade_min, grade_max)
        qs = u.get("questions") or []

        sentences, metrics, warnings = compute_content_metrics(
            text=u["text"],
            lang=eff_lang,
            kind=item_kind,
            grade_min=u_grade_min,
            grade_max=u_grade_max,
            questions=qs,
        )
        cid = f"cnt-{uuid.uuid4().hex[:10]}"
        clean_src_title = title.strip()
        raw_utitle = str(u["title"])
        eff_title = (
            (clean_src_title if len(raw_units) == 1 else f"{clean_src_title} — {raw_utitle}")
            if raw_utitle.startswith("Unit ") and clean_src_title
            else raw_utitle
        )
        item = ContentItemModel(
            id=cid,
            source_id=src_id,
            school_id=sch.id,
            org_path=sch.org_path,
            lang=eff_lang,
            script=detected_script,
            lang_confirmed=bool(lang_confirmed and lang),
            grade_min=u_grade_min,
            grade_max=u_grade_max,
            kind=item_kind,
            title=eff_title[:200],
            text=u["text"],
            sentences_json=json.dumps(sentences, ensure_ascii=False),
            metrics_json=json.dumps(metrics),
            questions_json=json.dumps(qs, ensure_ascii=False),
            warnings_json=json.dumps(warnings, ensure_ascii=False),
            ecl_codes_json=json.dumps([]),
            review_status="draft",
            visibility=visibility,
            class_id=class_id,
            version=1,
            supersedes_id=None,
            created_by=caller.user_id,
            created_at=now_iso(),
            is_demo=False,
        )
        db.add(item)
        created_items.append({
            "id": cid,
            "title": item.title,
            "kind": item.kind,
            "suggested_lang": suggested_lang,
            "lang": item.lang,
            "script": detected_script,
            "lang_confirmed": item.lang_confirmed,
            "grade_min": item.grade_min,
            "grade_max": item.grade_max,
            "metrics": metrics,
            "warnings": warnings,
            "questions": qs,
            "review_status": item.review_status,
            "version": 1,
        })

    append_audit_log(
        db,
        caller.user_id,
        "CONTENT_SOURCE_UPLOADED",
        "content_source",
        src_id,
        {"filename": file.filename, "units_detected": len(created_items), "source_kind": source_kind},
    )
    db.commit()
    return {
        "source_id": src_id,
        "units_count": len(created_items),
        "items": created_items,
    }


@router.get("/v1/content")
def api_list_content(
    lang: str | None = Query(default=None),
    grade: int | None = Query(default=None),
    kind: Literal["known_text", "unknown_text"] | None = Query(default=None),
    review_status: str | None = Query(default=None),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    apply_rls_scope(db, caller.org_path)
    all_rows = db.scalars(
        select(ContentItemModel).order_by(ContentItemModel.created_at.desc())
    ).all()
    superseded_ids = {r.supersedes_id for r in all_rows if r.supersedes_id}

    items = []
    for r in all_rows:
        if not is_within_org_scope(r.org_path, caller.org_path):
            continue
        if r.id in superseded_ids:
            continue
        if lang and r.lang != lang:
            continue
        if grade is not None and not (r.grade_min <= grade <= r.grade_max):
            continue
        if kind and r.kind != kind:
            continue
        if review_status and r.review_status != review_status:
            continue
        items.append({
            "id": r.id,
            "source_id": r.source_id,
            "school_id": r.school_id,
            "title": r.title,
            "text": r.text,
            "lang": r.lang,
            "script": r.script,
            "lang_confirmed": r.lang_confirmed,
            "kind": r.kind,
            "nipun_label": (
                "Known syllabus text — practice & classroom observation only (not NIPUN reference) [S1:p200]"
                if r.kind == "known_text"
                else "Unknown assessment passage [S1:p200, S1:p201]"
            ),
            "grade_min": r.grade_min,
            "grade_max": r.grade_max,
            "sentences": json.loads(r.sentences_json or "[]"),
            "metrics": json.loads(r.metrics_json or "{}"),
            "questions": json.loads(r.questions_json or "[]"),
            "warnings": json.loads(r.warnings_json or "[]"),
            "review_status": r.review_status,
            "visibility": r.visibility,
            "class_id": r.class_id,
            "version": r.version,
            "supersedes_id": r.supersedes_id,
            "created_at": r.created_at,
        })
    return {"items": items, "count": len(items)}


@router.patch("/v1/content/{content_id}")
def api_patch_content_item(
    content_id: str,
    payload: ContentItemPatchPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("head_teacher", "teacher", "content_curator"):
        raise HTTPException(status_code=403, detail="Only school educators can edit content")
    row = db.get(ContentItemModel, content_id)
    if not row or not is_within_org_scope(row.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Content item not found in your school")

    new_title = payload.title.strip() if payload.title is not None else row.title
    new_text = payload.text if payload.text is not None else row.text
    new_lang = payload.lang if payload.lang is not None else row.lang
    new_confirmed = payload.lang_confirmed if payload.lang_confirmed is not None else row.lang_confirmed
    new_kind = payload.kind if payload.kind is not None else row.kind
    new_gmin = payload.grade_min if payload.grade_min is not None else row.grade_min
    new_gmax = payload.grade_max if payload.grade_max is not None else row.grade_max
    new_vis = payload.visibility if payload.visibility is not None else row.visibility
    new_cid = payload.class_id if payload.class_id is not None else row.class_id
    new_ecl = payload.ecl_codes if payload.ecl_codes is not None else json.loads(row.ecl_codes_json or "[]")

    if payload.questions is not None:
        qs_list = [
            {
                "id": q.id or f"q{i + 1}",
                "type": q.type,
                "prompt": q.prompt,
                "prompt_en": q.prompt_en or q.prompt,
                "expected_answers": q.expected_answers,
            }
            for i, q in enumerate(payload.questions)
        ]
    else:
        qs_list = json.loads(row.questions_json or "[]")

    sentences, metrics, warnings = compute_content_metrics(
        text=new_text,
        lang=new_lang,
        kind=new_kind,
        grade_min=new_gmin,
        grade_max=new_gmax,
        questions=qs_list,
    )

    # SP-05.4: Version with supersedes_id if editing an already signed-off item
    if row.review_status == "educator_signed_off":
        new_id = f"cnt-{uuid.uuid4().hex[:10]}"
        target = ContentItemModel(
            id=new_id,
            source_id=row.source_id,
            school_id=row.school_id,
            org_path=row.org_path,
            lang=new_lang,
            script=row.script,
            lang_confirmed=new_confirmed,
            grade_min=new_gmin,
            grade_max=new_gmax,
            kind=new_kind,
            title=new_title,
            text=new_text,
            sentences_json=json.dumps(sentences, ensure_ascii=False),
            metrics_json=json.dumps(metrics),
            questions_json=json.dumps(qs_list, ensure_ascii=False),
            warnings_json=json.dumps(warnings, ensure_ascii=False),
            ecl_codes_json=json.dumps(new_ecl),
            review_status="teacher_reviewed",
            visibility=new_vis,
            class_id=new_cid,
            version=(row.version or 1) + 1,
            supersedes_id=row.id,
            created_by=caller.user_id,
            created_at=now_iso(),
            is_demo=False,
        )
        db.add(target)
    else:
        target = row
        target.title = new_title
        target.text = new_text
        target.lang = new_lang
        target.lang_confirmed = new_confirmed
        target.kind = new_kind
        target.grade_min = new_gmin
        target.grade_max = new_gmax
        target.visibility = new_vis
        target.class_id = new_cid
        target.sentences_json = json.dumps(sentences, ensure_ascii=False)
        target.metrics_json = json.dumps(metrics)
        target.questions_json = json.dumps(qs_list, ensure_ascii=False)
        target.warnings_json = json.dumps(warnings, ensure_ascii=False)
        target.ecl_codes_json = json.dumps(new_ecl)

    append_audit_log(
        db,
        caller.user_id,
        "CONTENT_ITEM_UPDATED",
        "content_item",
        target.id,
        {"kind": target.kind, "version": target.version, "supersedes_id": target.supersedes_id},
    )
    db.commit()
    return {
        "id": target.id,
        "title": target.title,
        "kind": target.kind,
        "lang": target.lang,
        "lang_confirmed": target.lang_confirmed,
        "grade_min": target.grade_min,
        "grade_max": target.grade_max,
        "metrics": metrics,
        "questions": qs_list,
        "warnings": warnings,
        "review_status": target.review_status,
        "version": target.version,
        "supersedes_id": target.supersedes_id,
    }


@router.post("/v1/content/{content_id}/approve")
def api_approve_content_item(
    content_id: str,
    payload: ContentApprovePayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("head_teacher", "teacher", "content_curator"):
        raise HTTPException(status_code=403, detail="Only educators can review/sign off content")
    row = db.get(ContentItemModel, content_id)
    if not row or not is_within_org_scope(row.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Content item not found in your school")

    if payload.lang_confirmed:
        row.lang_confirmed = True
    if not row.lang_confirmed:
        raise HTTPException(
            status_code=422,
            detail="Language must be confirmed by the teacher before approving content.",
        )

    row.review_status = payload.target_status
    append_audit_log(
        db,
        caller.user_id,
        "CONTENT_ITEM_APPROVED",
        "content_item",
        row.id,
        {"review_status": row.review_status, "kind": row.kind},
    )
    db.commit()
    return {
        "id": row.id,
        "review_status": row.review_status,
        "kind": row.kind,
        "warnings": json.loads(row.warnings_json or "[]"),
    }


# ==============================================================================
# SP-06: READING LADDER, RECOMMENDATIONS & SUPPORT PLANS
# ==============================================================================


class RecommendationDecisionPayload(BaseModel):
    decision: Literal["accept", "decline"]
    reason: str | None = Field(default=None, max_length=300)


class SupportPlanCreatePayload(BaseModel):
    student_id: str
    focus: str = Field(min_length=3, max_length=200)
    activities: list[str] = Field(min_length=1, max_length=5)
    review_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")


class SupportPlanPatchPayload(BaseModel):
    focus: str | None = Field(default=None, max_length=200)
    activities: list[str] | None = None
    review_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    status: Literal["active", "completed", "archived"] | None = None


@router.get("/v1/students/{student_id}/level")
def api_get_student_level(
    student_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    stu = db.get(StudentModel, student_id)
    if not stu or not is_within_org_scope(stu.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Student not found")
    cls = db.get(ClassModel, stu.class_id)
    if cls and not can_caller_access_class(db, caller, cls):
        raise HTTPException(status_code=403, detail="Unauthorized class access")

    state_row, _ = evaluate_student_ladder_and_recommendations(db, stu)
    lvl_def = db.get(ReadingLevelModel, state_row.level_id)
    ladder = db.scalars(select(ReadingLevelModel).order_by(ReadingLevelModel.ordinal.asc())).all()
    db.commit()
    return {
        "student_id": stu.id,
        "current_level": {
            "level_id": state_row.level_id,
            "stage_mode": state_row.stage_mode,
            "tier": state_row.tier,
            "descriptor": lvl_def.descriptor if lvl_def else state_row.level_id,
            "since": state_row.since,
            "evidence_ids": json.loads(state_row.evidence_ids_json or "[]"),
        },
        "ladder": [
            {
                "id": l.id,
                "grade": l.grade,
                "tier": l.tier,
                "ordinal": l.ordinal,
                "stage_mode": l.stage_mode,
                "descriptor": l.descriptor,
            }
            for l in ladder
        ],
    }


@router.get("/v1/students/{student_id}/recommendations")
def api_get_student_recommendations(
    student_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    stu = db.get(StudentModel, student_id)
    if not stu or not is_within_org_scope(stu.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Student not found")
    cls = db.get(ClassModel, stu.class_id)
    if cls and not can_caller_access_class(db, caller, cls):
        raise HTTPException(status_code=403, detail="Unauthorized class access")

    _, recs = evaluate_student_ladder_and_recommendations(db, stu)
    sch = resolve_school_org(db, caller)
    settings = json.loads(sch.settings_json or "{}")
    db.commit()
    return {
        "student_id": stu.id,
        "design_assumption_note": "Suggestion rule (2 consecutive Level III/IV -> next tier; Level I -> support plan) is a VaaniNIPUN design assumption; the teacher always decides [S1:p136].",
        "available_support_activities": settings.get("support_activities", DEFAULT_SUPPORT_ACTIVITIES),
        "recommendations": [
            {
                "id": r.id,
                "from_level": r.from_level,
                "to_level": r.to_level,
                "rec_type": r.rec_type,
                "reason": r.reason,
                "evidence": json.loads(r.evidence_json or "[]"),
                "status": r.status,
                "decision_reason": r.decision_reason,
                "decided_by": r.decided_by,
                "decided_at": r.decided_at,
                "created_at": r.created_at,
            }
            for r in recs
        ],
    }


@router.post("/v1/recommendations/{rec_id}/decision")
def api_decide_recommendation(
    rec_id: str,
    payload: RecommendationDecisionPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("teacher", "head_teacher"):
        raise HTTPException(status_code=403, detail="Only teachers can confirm level recommendations")
    rec = db.get(LevelRecommendationModel, rec_id)
    if not rec or not is_within_org_scope(rec.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Recommendation not found")

    rec.status = "accepted" if payload.decision == "accept" else "declined"
    rec.decision_reason = payload.reason
    rec.decided_by = caller.user_id
    rec.decided_at = now_iso()

    if payload.decision == "accept" and rec.rec_type == "advance_tier":
        state_row = db.scalar(
            select(StudentLevelStateModel).where(StudentLevelStateModel.student_id == rec.student_id)
        )
        target_lvl = db.get(ReadingLevelModel, rec.to_level)
        if state_row and target_lvl:
            state_row.level_id = target_lvl.id
            state_row.stage_mode = target_lvl.stage_mode
            state_row.tier = target_lvl.tier
            state_row.since = now_iso()

    append_audit_log(
        db,
        caller.user_id,
        f"RECOMMENDATION_{rec.status.upper()}",
        "recommendation",
        rec.id,
        {
            "student_id": rec.student_id,
            "from_level": rec.from_level,
            "to_level": rec.to_level,
            "reason": payload.reason,
        },
    )
    db.commit()
    return {
        "id": rec.id,
        "status": rec.status,
        "to_level": rec.to_level,
        "decided_by": rec.decided_by,
        "decided_at": rec.decided_at,
    }


@router.post("/v1/support-plans", status_code=201)
def api_create_support_plan(
    payload: SupportPlanCreatePayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("teacher", "head_teacher"):
        raise HTTPException(status_code=403, detail="Only teachers can create support plans")
    stu = db.get(StudentModel, payload.student_id)
    if not stu or not is_within_org_scope(stu.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Student not found")

    pid = f"sp-{uuid.uuid4().hex[:8]}"
    now_s = now_iso()
    plan = SupportPlanModel(
        id=pid,
        student_id=stu.id,
        org_path=stu.org_path,
        focus=payload.focus.strip(),
        activities_json=json.dumps(payload.activities, ensure_ascii=False),
        review_date=payload.review_date,
        status="active",
        created_by=caller.user_id,
        created_at=now_s,
        updated_at=now_s,
    )
    db.add(plan)
    append_audit_log(
        db,
        caller.user_id,
        "SUPPORT_PLAN_CREATED",
        "support_plan",
        pid,
        {"student_ref": stu.student_ref, "focus": plan.focus, "review_date": plan.review_date},
    )
    db.commit()
    return {
        "id": pid,
        "student_id": stu.id,
        "focus": plan.focus,
        "activities": payload.activities,
        "review_date": plan.review_date,
        "status": plan.status,
    }


@router.patch("/v1/support-plans/{plan_id}")
def api_patch_support_plan(
    plan_id: str,
    payload: SupportPlanPatchPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("teacher", "head_teacher"):
        raise HTTPException(status_code=403, detail="Restricted to school staff")
    plan = db.get(SupportPlanModel, plan_id)
    if not plan or not is_within_org_scope(plan.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Support plan not found")

    if payload.focus is not None:
        plan.focus = payload.focus.strip()
    if payload.activities is not None:
        plan.activities_json = json.dumps(payload.activities, ensure_ascii=False)
    if payload.review_date is not None:
        plan.review_date = payload.review_date
    if payload.status is not None:
        plan.status = payload.status
    plan.updated_at = now_iso()

    append_audit_log(
        db,
        caller.user_id,
        "SUPPORT_PLAN_UPDATED",
        "support_plan",
        plan.id,
        {"status": plan.status, "review_date": plan.review_date},
    )
    db.commit()
    return {
        "id": plan.id,
        "student_id": plan.student_id,
        "focus": plan.focus,
        "activities": json.loads(plan.activities_json or "[]"),
        "review_date": plan.review_date,
        "status": plan.status,
    }


# ==============================================================================
# SP-07: FOUR-LEVEL READING RUBRICS & CLASS RUBRICS
# ==============================================================================


class RubricDimensionPayload(BaseModel):
    key: Literal["accuracy", "speed", "expression", "comprehension"]
    levels: dict[str, dict[str, str]]


class RubricCreatePayload(BaseModel):
    name: str = Field(min_length=3, max_length=160)
    dimensions: list[RubricDimensionPayload]


class ClassRubricAssignPayload(BaseModel):
    rubric_id: str
    from_cycle: str | None = None


class RubricRatingPayload(BaseModel):
    rubric_id: str | None = None
    accuracy: int = Field(ge=1, le=4)
    speed: int = Field(ge=1, le=4)
    expression: int = Field(ge=1, le=4)
    comprehension: int = Field(ge=1, le=4)
    overall_sba_level: Literal["level_1", "level_2", "level_3", "level_4"] | None = None


def _validate_rubric_dimensions(dims: list[RubricDimensionPayload]) -> list[dict[str, Any]]:
    keys = [d.key for d in dims]
    if set(keys) != set(FIXED_RUBRIC_DIMENSIONS) or len(dims) != 4:
        raise HTTPException(
            status_code=422,
            detail="Rubric must define exactly the four NIPUN fluency dimensions: accuracy, speed, expression, comprehension [S1:p75].",
        )
    out = []
    for d in dims:
        if set(d.levels.keys()) != {"1", "2", "3", "4"}:
            raise HTTPException(
                status_code=422,
                detail=f"Dimension '{d.key}' must define descriptors for levels '1', '2', '3', and '4' [S1:p138].",
            )
        out.append({
            "key": d.key,
            "system_suggestion_allowed": d.key in ("speed", "comprehension"),
            "levels": d.levels,
        })
    return out


def compute_rubric_evidence_and_suggestions(asm: AssessmentModel) -> dict[str, Any]:
    """
    SP-07 Design Rule:
    - System MAY suggest a level ONLY for `speed` (within band -> 3, above -> 4, below -> 2/1 [S1:p200, S1:p201])
      and `comprehension` (3 of 4 -> 3, 4 of 4 -> 4, 1-2 -> 2, 0 -> 1 [S1:p201]).
    - `accuracy` and `expression` MUST NEVER receive a system level suggestion (no accuracy cut-off in NIPUN sources; prosody is approximate).
    """
    res = json.loads(asm.result_json)
    m = res["metrics"]
    bench = res["benchmark"]
    comp = res.get("comprehension")

    speed_sug = None
    if asm.content_kind == "unknown_text" and asm.stage_mode in ("orf_band", "orf_min_plus_comprehension"):
        if asm.stage_mode == "orf_band" and bench.get("wcpm_band"):
            lo = float(bench["wcpm_band"]["lower"])
            hi = float(bench["wcpm_band"]["upper"])
            if asm.wcpm > hi:
                speed_sug = {"level": 4, "source": "[S1:p200] (> 60 WCPM band)"}
            elif asm.wcpm >= lo:
                speed_sug = {"level": 3, "source": "[S1:p200] (within ~45–60 WCPM band)"}
            elif asm.wcpm >= lo * 0.65:
                speed_sug = {"level": 2, "source": "[S1:p200] (approaching ~45–60 WCPM band)"}
            else:
                speed_sug = {"level": 1, "source": "[S1:p200] (needs decoding automaticity support)"}
        elif asm.stage_mode == "orf_min_plus_comprehension" and bench.get("wcpm_min") is not None:
            floor = float(bench["wcpm_min"])
            if asm.wcpm >= floor * 1.25:
                speed_sug = {"level": 4, "source": "[S1:p201] (comfortably above 60 WCPM floor)"}
            elif asm.wcpm >= floor:
                speed_sug = {"level": 3, "source": "[S1:p201] (>= 60 WCPM national reference)"}
            elif asm.wcpm >= floor * 0.65:
                speed_sug = {"level": 2, "source": "[S1:p201] (approaching 60 WCPM reference)"}
            else:
                speed_sug = {"level": 1, "source": "[S1:p201] (needs automaticity support)"}

    comp_sug = None
    if comp and comp.get("asked"):
        asked = int(comp["asked"])
        corr = int(comp["correct"])
        if asked >= 4:
            if corr >= 4:
                comp_sug = {"level": 4, "source": "[S1:p201] (4 of 4 understood)"}
            elif corr == 3:
                comp_sug = {"level": 3, "source": "[S1:p201] (3 of 4 understood — age-appropriate)"}
            elif corr >= 1:
                comp_sug = {"level": 2, "source": "[S1:p201] (1–2 understood with prompts)"}
            else:
                comp_sug = {"level": 1, "source": "[S1:p201] (0 of 4 — needs retelling support)"}

    return {
        "evidence": {
            "accuracy": {
                "words_correct": m["words_correct"],
                "words_attempted": m["words_attempted"],
                "omissions": m["omissions"],
                "substitutions": m["substitutions"],
                "self_corrections": m["self_corrections"],
            },
            "speed": {
                "wcpm": m["wcpm"],
                "aksharas_per_min": m["aksharas_per_min"],
                "stage_mode": asm.stage_mode,
            },
            "expression": {
                "cadence": m["prosody"]["cadence"],
                "pause_count": m["prosody"]["pause_count"],
                "long_hesitation_count": m["prosody"]["long_hesitation_count"],
            },
            "comprehension": (
                {"correct": comp["correct"], "asked": comp["asked"]} if comp else None
            ),
        },
        "suggestions": {
            "accuracy": None,       # Strictly teacher-only (AC-05 / SP-07)
            "speed": speed_sug,
            "expression": None,     # Strictly teacher-only (approximate prosody / SP-07)
            "comprehension": comp_sug,
        },
    }


@router.get("/v1/rubrics")
def api_list_rubrics(
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    all_rows = db.scalars(select(RubricModel).order_by(RubricModel.version.desc())).all()
    out = []
    for r in all_rows:
        if r.status == "superseded":
            continue
        if r.school_id is not None and not is_within_org_scope(r.org_path, caller.org_path):
            continue
        out.append({
            "id": r.id,
            "school_id": r.school_id,
            "name": r.name,
            "version": r.version,
            "status": r.status,
            "parent_id": r.parent_id,
            "definition": json.loads(r.dimensions_json),
        })
    return {"rubrics": out}


@router.post("/v1/rubrics", status_code=201)
def api_create_rubric(
    payload: RubricCreatePayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("head_teacher", "teacher"):
        raise HTTPException(status_code=403, detail="Only head teachers or class teachers may create rubrics")
    sch = resolve_school_org(db, caller)
    validated_dims = _validate_rubric_dimensions(payload.dimensions)
    rid = f"rub-{uuid.uuid4().hex[:8]}"
    defn = {
        "source_refs": [{"source": "S1", "pdf_page": 75}, {"source": "S1", "pdf_page": 138}],
        "dimensions": validated_dims,
    }
    row = RubricModel(
        id=rid,
        school_id=sch.id,
        org_path=sch.org_path,
        name=payload.name.strip(),
        version=1,
        dimensions_json=json.dumps(defn, ensure_ascii=False),
        status="active",
        parent_id=SYSTEM_RUBRIC_ID,
        created_by=caller.user_id,
        created_at=now_iso(),
    )
    db.add(row)
    append_audit_log(db, caller.user_id, "RUBRIC_CREATED", "rubric", rid, {"name": row.name, "version": 1})
    db.commit()
    return {"id": rid, "name": row.name, "version": 1, "definition": defn}


@router.post("/v1/rubrics/{rubric_id}/clone", status_code=201)
def api_clone_rubric(
    rubric_id: str,
    name: str | None = Query(default=None),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("head_teacher", "teacher"):
        raise HTTPException(status_code=403, detail="Restricted to school educators")
    base = db.get(RubricModel, rubric_id)
    if not base or (base.school_id and not is_within_org_scope(base.org_path, caller.org_path)):
        raise HTTPException(status_code=404, detail="Source rubric not found")
    sch = resolve_school_org(db, caller)
    new_id = f"rub-{uuid.uuid4().hex[:8]}"
    cloned_name = (name or f"{sch.name[:40]} Class Rubric").strip()
    clone = RubricModel(
        id=new_id,
        school_id=sch.id,
        org_path=sch.org_path,
        name=cloned_name,
        version=1,
        dimensions_json=base.dimensions_json,
        status="active",
        parent_id=base.id,
        created_by=caller.user_id,
        created_at=now_iso(),
    )
    db.add(clone)
    append_audit_log(db, caller.user_id, "RUBRIC_CLONED", "rubric", new_id, {"parent_id": base.id})
    db.commit()
    return {
        "id": new_id,
        "name": clone.name,
        "version": 1,
        "parent_id": base.id,
        "definition": json.loads(clone.dimensions_json),
    }


@router.patch("/v1/rubrics/{rubric_id}")
def api_edit_rubric_versioned(
    rubric_id: str,
    payload: RubricCreatePayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    """SP-07: Editing a class rubric increments `version` on a new row so historical ratings keep their exact version!"""
    if caller.role not in ("head_teacher", "teacher"):
        raise HTTPException(status_code=403, detail="Restricted to school educators")
    curr = db.get(RubricModel, rubric_id)
    if not curr or curr.status == "system" or not is_within_org_scope(curr.org_path, caller.org_path):
        raise HTTPException(status_code=403, detail="System rubric cannot be overwritten; clone it first")

    validated_dims = _validate_rubric_dimensions(payload.dimensions)
    curr.status = "superseded"
    next_ver = (curr.version or 1) + 1
    new_id = f"rub-{uuid.uuid4().hex[:8]}"
    defn = {
        "source_refs": [{"source": "S1", "pdf_page": 75}, {"source": "S1", "pdf_page": 138}],
        "dimensions": validated_dims,
    }
    updated = RubricModel(
        id=new_id,
        school_id=curr.school_id,
        org_path=curr.org_path,
        name=payload.name.strip(),
        version=next_ver,
        dimensions_json=json.dumps(defn, ensure_ascii=False),
        status="active",
        parent_id=curr.id,
        created_by=caller.user_id,
        created_at=now_iso(),
    )
    db.add(updated)

    # Update class pointers referencing old rubric to point to new version for future ratings
    for cls in db.scalars(select(ClassModel).where(ClassModel.rubric_id == curr.id)).all():
        cls.rubric_id = new_id

    append_audit_log(
        db,
        caller.user_id,
        "RUBRIC_VERSION_BUMPED",
        "rubric",
        new_id,
        {"previous_id": curr.id, "new_version": next_ver},
    )
    db.commit()
    return {"id": new_id, "name": updated.name, "version": next_ver, "previous_id": curr.id, "definition": defn}


@router.put("/v1/classes/{class_id}/rubric")
def api_assign_class_rubric(
    class_id: str,
    payload: ClassRubricAssignPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("head_teacher", "teacher"):
        raise HTTPException(status_code=403, detail="Restricted to school educators")
    cls = db.get(ClassModel, class_id)
    if not cls or not can_caller_access_class(db, caller, cls):
        raise HTTPException(status_code=403, detail="Unauthorized class access")
    rub = db.get(RubricModel, payload.rubric_id)
    if not rub or (rub.school_id and not is_within_org_scope(rub.org_path, caller.org_path)):
        raise HTTPException(status_code=404, detail="Rubric not found")

    cls.rubric_id = rub.id
    db.add(
        ClassRubricAssignmentModel(
            id=f"cra-{uuid.uuid4().hex[:8]}",
            class_id=cls.id,
            org_path=cls.org_path,
            rubric_id=rub.id,
            rubric_version=rub.version,
            from_cycle=payload.from_cycle,
            assigned_by=caller.user_id,
            assigned_at=now_iso(),
        )
    )
    append_audit_log(
        db,
        caller.user_id,
        "CLASS_RUBRIC_ASSIGNED",
        "class",
        cls.id,
        {"rubric_id": rub.id, "rubric_version": rub.version},
    )
    db.commit()
    return {"class_id": cls.id, "rubric_id": rub.id, "rubric_version": rub.version}


@router.get("/v1/assessments/{assessment_id}/rubric-suggestion")
def api_get_rubric_suggestion(
    assessment_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    asm = db.get(AssessmentModel, assessment_id)
    if not asm or not is_within_org_scope(asm.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Observation not found")
    cls = db.get(ClassModel, asm.class_id)
    rub_id = (cls.rubric_id if cls and cls.rubric_id else None) or SYSTEM_RUBRIC_ID
    rub = db.get(RubricModel, rub_id) or db.get(RubricModel, SYSTEM_RUBRIC_ID)
    ev_sug = compute_rubric_evidence_and_suggestions(asm)
    existing = db.scalar(
        select(RubricRatingModel).where(RubricRatingModel.assessment_id == assessment_id)
    )
    return {
        "assessment_id": assessment_id,
        "rubric": {
            "id": rub.id if rub else SYSTEM_RUBRIC_ID,
            "name": rub.name if rub else "System Rubric",
            "version": rub.version if rub else 1,
            "definition": json.loads(rub.dimensions_json) if rub else {},
        },
        **ev_sug,
        "existing_rating": (
            {
                "rubric_id": existing.rubric_id,
                "rubric_version": existing.rubric_version,
                "ratings": json.loads(existing.ratings_json),
            }
            if existing
            else None
        ),
    }


@router.post("/v1/assessments/{assessment_id}/rubric-rating")
def api_save_rubric_rating(
    assessment_id: str,
    payload: RubricRatingPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("teacher", "head_teacher"):
        raise HTTPException(status_code=403, detail="Only teachers can record rubric ratings")
    asm = db.get(AssessmentModel, assessment_id)
    if not asm or not is_within_org_scope(asm.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Observation not found")

    cls = db.get(ClassModel, asm.class_id)
    rub_id = payload.rubric_id or (cls.rubric_id if cls and cls.rubric_id else SYSTEM_RUBRIC_ID)
    rub = db.get(RubricModel, rub_id) or db.get(RubricModel, SYSTEM_RUBRIC_ID)
    if not rub:
        raise HTTPException(status_code=404, detail="Rubric not found")

    ratings_dict = {
        "accuracy": payload.accuracy,
        "speed": payload.speed,
        "expression": payload.expression,
        "comprehension": payload.comprehension,
    }
    ev_sug = compute_rubric_evidence_and_suggestions(asm)

    existing = db.scalar(
        select(RubricRatingModel).where(RubricRatingModel.assessment_id == assessment_id)
    )
    if existing:
        existing.rubric_id = rub.id
        existing.rubric_version = rub.version
        existing.ratings_json = json.dumps(ratings_dict)
        existing.suggestions_json = json.dumps(ev_sug["suggestions"])
        existing.rated_by = caller.user_id
        existing.rated_at = now_iso()
        rating_id = existing.id
    else:
        rating_id = f"rrat-{uuid.uuid4().hex[:8]}"
        db.add(
            RubricRatingModel(
                id=rating_id,
                assessment_id=asm.id,
                student_id=asm.student_id,
                org_path=asm.org_path,
                rubric_id=rub.id,
                rubric_version=rub.version,
                ratings_json=json.dumps(ratings_dict),
                suggestions_json=json.dumps(ev_sug["suggestions"]),
                rated_by=caller.user_id,
                rated_at=now_iso(),
                source="teacher_confirmed",
            )
        )

    # Keep overall teacher SBA level synchronized
    overall = payload.overall_sba_level
    if not overall:
        avg_lvl = round(sum(ratings_dict.values()) / 4)
        overall = f"level_{min(4, max(1, avg_lvl))}"  # type: ignore[assignment]
    asm.sba_level = overall
    res_obj = json.loads(asm.result_json)
    res_obj.setdefault("notes", {})["sba_level"] = overall
    asm.result_json = json.dumps(res_obj, ensure_ascii=False)

    stu = db.get(StudentModel, asm.student_id)
    if stu:
        evaluate_student_ladder_and_recommendations(db, stu)

    append_audit_log(
        db,
        caller.user_id,
        "RUBRIC_RATING_RECORDED",
        "assessment",
        asm.id,
        {"rubric_id": rub.id, "rubric_version": rub.version, "ratings": ratings_dict, "sba_level": overall},
    )
    db.commit()
    return {
        "id": rating_id,
        "assessment_id": asm.id,
        "rubric_id": rub.id,
        "rubric_version": rub.version,
        "ratings": ratings_dict,
        "overall_sba_level": overall,
    }


# ==============================================================================
# SP-08: OBSERVATION CYCLES, COVERAGE & "NEXT CHILD" QUEUE
# ==============================================================================


class CycleStudentStatusPayload(BaseModel):
    status: Literal["absent", "pending"]
    cycle_id: str | None = None


@router.get("/v1/classes/{class_id}/coverage")
def api_get_class_cycle_coverage(
    class_id: str,
    cycle: str | None = Query(default=None),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("teacher", "head_teacher"):
        raise HTTPException(status_code=403, detail="Coverage queue restricted to school staff")
    cls = db.get(ClassModel, class_id)
    if not cls or not can_caller_access_class(db, caller, cls):
        raise HTTPException(status_code=403, detail="Unauthorized class access")

    cyc_obj = db.get(CycleModel, cycle) if cycle else resolve_active_cycle(db, cls.school_id)
    eff_cycle_id = cyc_obj.id if cyc_obj else cycle

    students = db.scalars(
        select(StudentModel)
        .where(StudentModel.class_id == cls.id, StudentModel.status == "active")
        .order_by(StudentModel.roll_no.asc())
    ).all()

    asms = db.scalars(select(AssessmentModel).where(AssessmentModel.class_id == cls.id)).all()
    observed_ids = {
        a.student_id
        for a in asms
        if (eff_cycle_id is None or a.cycle_id == eff_cycle_id or a.cycle_label == (cyc_obj.label if cyc_obj else cycle))
    }

    status_overrides = {}
    if eff_cycle_id:
        for st_row in db.scalars(
            select(CycleStudentStatusModel).where(
                CycleStudentStatusModel.class_id == cls.id,
                CycleStudentStatusModel.cycle_id == eff_cycle_id,
            )
        ).all():
            status_overrides[st_row.student_id] = st_row

    today_str = datetime.now(timezone.utc).date().isoformat()
    items = []
    observed_cnt = 0
    pending_cnt = 0
    absent_cnt = 0

    for s in students:
        if s.id in observed_ids:
            st = "observed"
            observed_cnt += 1
        else:
            ov = status_overrides.get(s.id)
            # SP-08: Absent children marked on an earlier day automatically return to pending!
            if ov and ov.status == "absent" and (ov.marked_absent_at or "")[:10] == today_str:
                st = "absent"
                absent_cnt += 1
            else:
                st = "pending"
                pending_cnt += 1
        items.append({
            "student_id": s.id,
            "roll_no": s.roll_no,
            "student_ref": s.student_ref,
            "display_name": s.display_name,
            "grade": s.grade,
            "preferred_lang": s.preferred_lang,
            "status": st,
        })

    # Next child picks first `pending`, falling back to `absent` so absent children always come back into the queue!
    next_child = next((x for x in items if x["status"] == "pending"), None) or next(
        (x for x in items if x["status"] == "absent"), None
    )

    reminder = None
    if cyc_obj and (pending_cnt + absent_cnt) > 0:
        reminder = f"{pending_cnt + absent_cnt} of {len(students)} children still need a stress-free reading observation in {cyc_obj.label}."

    return {
        "class_id": cls.id,
        "cycle_id": eff_cycle_id,
        "cycle_label": cyc_obj.label if cyc_obj else (cycle or "Current Cycle"),
        "counts": {
            "total": len(students),
            "observed": observed_cnt,
            "pending": pending_cnt,
            "absent": absent_cnt,
        },
        "next_child": next_child,
        "soft_reminder": reminder,
        "students": items,
    }


@router.post("/v1/classes/{class_id}/students/{student_id}/cycle-status")
def api_mark_student_cycle_status(
    class_id: str,
    student_id: str,
    payload: CycleStudentStatusPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("teacher", "head_teacher"):
        raise HTTPException(status_code=403, detail="Restricted to school staff")
    cls = db.get(ClassModel, class_id)
    if not cls or not can_caller_access_class(db, caller, cls):
        raise HTTPException(status_code=403, detail="Unauthorized class access")

    cyc_obj = db.get(CycleModel, payload.cycle_id) if payload.cycle_id else resolve_active_cycle(db, cls.school_id)
    cid = cyc_obj.id if cyc_obj else "cyc-default"

    row = db.scalar(
        select(CycleStudentStatusModel).where(
            CycleStudentStatusModel.class_id == cls.id,
            CycleStudentStatusModel.cycle_id == cid,
            CycleStudentStatusModel.student_id == student_id,
        )
    )
    now_s = now_iso()
    if row:
        row.status = payload.status
        row.marked_absent_at = now_s if payload.status == "absent" else None
        row.updated_at = now_s
    else:
        db.add(
            CycleStudentStatusModel(
                id=f"css-{uuid.uuid4().hex[:8]}",
                cycle_id=cid,
                class_id=cls.id,
                student_id=student_id,
                org_path=cls.org_path,
                status=payload.status,
                marked_absent_at=now_s if payload.status == "absent" else None,
                updated_at=now_s,
            )
        )
    append_audit_log(
        db,
        caller.user_id,
        "CYCLE_STUDENT_STATUS_SET",
        "student",
        student_id,
        {"cycle_id": cid, "status": payload.status},
    )
    db.commit()
    return {"student_id": student_id, "cycle_id": cid, "status": payload.status}


# ==============================================================================
# SP-09: CLASSROOM MONITORING (TEACHER, HEAD TEACHER & SUPPORT LIST ISOLATION)
# ==============================================================================

SUPPORT_CONTEXT_NOTE = (
    "Context from NIPUN Bharat Guidelines [S1:p137]: around 5–15% of children in a classroom may need additional "
    "reading support and teacher-planned activities. Shown for pedagogical context only — never a quota or ranking."
)


@router.get("/v1/monitor/class/{class_id}")
def api_monitor_class(
    class_id: str,
    cycle: str | None = Query(default=None),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("teacher", "head_teacher"):
        raise HTTPException(status_code=403, detail="Class monitoring restricted to school staff")
    cls = db.get(ClassModel, class_id)
    if not cls or not can_caller_access_class(db, caller, cls):
        raise HTTPException(status_code=403, detail="Unauthorized class access")

    cyc_obj = db.get(CycleModel, cycle) if cycle else resolve_active_cycle(db, cls.school_id)
    eff_cycle_id = cyc_obj.id if cyc_obj else cycle

    active_students = db.scalars(
        select(StudentModel).where(StudentModel.class_id == cls.id, StudentModel.status == "active")
    ).all()
    all_asms = db.scalars(
        select(AssessmentModel)
        .where(AssessmentModel.class_id == cls.id)
        .order_by(AssessmentModel.created_at.asc())
    ).all()

    cycle_asms = [
        a for a in all_asms
        if eff_cycle_id is None or a.cycle_id == eff_cycle_id or a.cycle_label == (cyc_obj.label if cyc_obj else cycle)
    ]
    latest_by_stu: dict[str, AssessmentModel] = {}
    for a in cycle_asms:
        latest_by_stu[a.student_id] = a

    sba_dist = {"level_1": 0, "level_2": 0, "level_3": 0, "level_4": 0}
    dim_dist: dict[str, dict[str, int]] = {
        dim: {"1": 0, "2": 0, "3": 0, "4": 0} for dim in FIXED_RUBRIC_DIMENSIONS
    }
    ratings_by_asm = {
        r.assessment_id: json.loads(r.ratings_json)
        for r in db.scalars(select(RubricRatingModel).where(RubricRatingModel.org_path == cls.org_path)).all()
    }

    akshara_counter: Counter[str] = Counter()
    word_counter: Counter[str] = Counter()
    passage_counter: Counter[str] = Counter()

    for a in latest_by_stu.values():
        if a.sba_level in sba_dist:
            sba_dist[a.sba_level] += 1
        r_map = ratings_by_asm.get(a.id)
        if r_map:
            for dim in FIXED_RUBRIC_DIMENSIONS:
                lv = str(r_map.get(dim, ""))
                if lv in ("1", "2", "3", "4"):
                    dim_dist[dim][lv] += 1
        passage_counter[a.passage_id] += 1
        res = json.loads(a.result_json)
        for w in res.get("words", []):
            if w["status_final"] in ("omitted", "substituted", "uncertain"):
                word_counter[w["expected"]] += 1
                for ak in w.get("aksharas", []):
                    if len(ak) >= 2:
                        akshara_counter[ak] += 1

    # Trend across cycles (anonymized class distribution per cycle)
    cycles_all = db.scalars(
        select(CycleModel).where(CycleModel.school_id == cls.school_id).order_by(CycleModel.start_date.asc())
    ).all()
    cycle_trends = []
    for c_item in cycles_all:
        c_lat: dict[str, AssessmentModel] = {}
        for a in all_asms:
            if a.cycle_id == c_item.id or a.cycle_label == c_item.label:
                c_lat[a.student_id] = a
        cycle_trends.append({
            "cycle_id": c_item.id,
            "label": c_item.label,
            "observed_count": len(c_lat),
            "level_3_or_4_count": sum(1 for x in c_lat.values() if x.sba_level in ("level_3", "level_4")),
            "support_needed_count": sum(1 for x in c_lat.values() if x.sba_level in ("level_1", "level_2")),
        })

    return {
        "class_id": cls.id,
        "class_label": cls.label,
        "cycle_id": eff_cycle_id,
        "total_students": len(active_students),
        "observed_students": len(latest_by_stu),
        "pending_students": max(0, len(active_students) - len(latest_by_stu)),
        "sba_distribution": sba_dist,
        "rubric_dimension_distribution": dim_dist,
        "cycle_trends": cycle_trends,
        "missed_words": [{"word": k, "error_count": v} for k, v in word_counter.most_common(6)],
        "akshara_bottlenecks": [{"akshara": k, "error_count": v} for k, v in akshara_counter.most_common(6)],
        "content_coverage": [{"passage_id": k, "uses": v} for k, v in passage_counter.most_common(10)],
        "support_context_note": SUPPORT_CONTEXT_NOTE,
    }


@router.get("/v1/monitor/school")
def api_monitor_school(
    cycle: str | None = Query(default=None),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    """SP-09.3: Head teacher school-wide class summaries — NEVER exposes child names across classes."""
    require_head_teacher(caller)
    sch = resolve_school_org(db, caller)
    cyc_obj = db.get(CycleModel, cycle) if cycle else resolve_active_cycle(db, sch.id)
    eff_cycle_id = cyc_obj.id if cyc_obj else cycle

    classes = db.scalars(
        select(ClassModel).where(ClassModel.school_id == sch.id, ClassModel.status == "active")
    ).all()
    class_summaries = []
    for c in classes:
        stus = db.scalars(
            select(StudentModel.id).where(StudentModel.class_id == c.id, StudentModel.status == "active")
        ).all()
        asms = db.scalars(
            select(AssessmentModel)
            .where(AssessmentModel.class_id == c.id)
            .order_by(AssessmentModel.created_at.asc())
        ).all()
        lat: dict[str, AssessmentModel] = {}
        for a in asms:
            if eff_cycle_id is None or a.cycle_id == eff_cycle_id or a.cycle_label == (cyc_obj.label if cyc_obj else cycle):
                lat[a.student_id] = a
        dist = {"level_1": 0, "level_2": 0, "level_3": 0, "level_4": 0}
        for a in lat.values():
            if a.sba_level in dist:
                dist[a.sba_level] += 1
        class_summaries.append({
            "class_id": c.id,
            "label": c.label,
            "grade": c.grade,
            "section": c.section,
            "is_multigrade": c.is_multigrade,
            "total_students": len(stus),
            "observed_students": len(lat),
            "coverage_pct": round((len(lat) / max(1, len(stus))) * 100, 1) if stus else 0.0,
            "sba_distribution": dist,
        })

    return {
        "school_id": sch.id,
        "school_name": sch.name,
        "cycle_id": eff_cycle_id,
        "cycle_label": cyc_obj.label if cyc_obj else "All Cycles",
        "named_students_exposed": False,
        "support_context_note": SUPPORT_CONTEXT_NOTE,
        "classes": class_summaries,
    }


@router.get("/v1/monitor/support-list")
def api_monitor_support_list(
    class_id: str = Query(..., alias="class"),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    """SP-09 Privacy Rule: Named support lists are restricted strictly to the child's own assigned teacher."""
    cls = db.get(ClassModel, class_id)
    if not cls or not is_direct_teacher_of_class(db, caller, cls):
        raise HTTPException(
            status_code=403,
            detail="Named child support lists are visible only to the class's assigned teacher [SP-09 privacy rule].",
        )

    students = db.scalars(
        select(StudentModel).where(StudentModel.class_id == cls.id, StudentModel.status == "active")
    ).all()
    asms = db.scalars(
        select(AssessmentModel).where(AssessmentModel.class_id == cls.id).order_by(AssessmentModel.created_at.asc())
    ).all()
    lat: dict[str, AssessmentModel] = {}
    for a in asms:
        lat[a.student_id] = a

    plans_by_stu = {
        p.student_id: p
        for p in db.scalars(
            select(SupportPlanModel).where(SupportPlanModel.org_path == cls.org_path, SupportPlanModel.status == "active")
        ).all()
    }

    support_children = []
    for s in students:
        a = lat.get(s.id)
        if (a and a.sba_level in ("level_1", "level_2")) or s.id in plans_by_stu:
            pl = plans_by_stu.get(s.id)
            support_children.append({
                "student_id": s.id,
                "roll_no": s.roll_no,
                "student_ref": s.student_ref,
                "display_name": s.display_name,
                "grade": s.grade,
                "sba_level": a.sba_level if a else None,
                "active_support_plan_focus": pl.focus if pl else None,
            })

    return {
        "class_id": cls.id,
        "support_context_note": SUPPORT_CONTEXT_NOTE,
        "students": support_children,
    }


# ==============================================================================
# SP-10: PARENT REPORTS (ZERO PHONE STORAGE) & CONSENT WITHDRAWAL
# ==============================================================================


class GuardianReportsGeneratePayload(BaseModel):
    class_id: str
    cycle_id: str | None = None


class GuardianReportSharePayload(BaseModel):
    shared_via: Literal["pdf", "print", "whatsapp_link"] = "whatsapp_link"


class ConsentWithdrawPayload(BaseModel):
    delete_existing_data: bool = False
    reason: str | None = Field(default=None, max_length=240)


@router.post("/v1/guardian-reports/generate", status_code=201)
def api_generate_guardian_reports(
    payload: GuardianReportsGeneratePayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("teacher", "head_teacher"):
        raise HTTPException(status_code=403, detail="Restricted to school staff")
    cls = db.get(ClassModel, payload.class_id)
    if not cls or not can_caller_access_class(db, caller, cls):
        raise HTTPException(status_code=403, detail="Unauthorized class access")

    sch = db.get(OrgModel, cls.school_id)
    cyc = db.get(CycleModel, payload.cycle_id) if payload.cycle_id else resolve_active_cycle(db, cls.school_id)
    cyc_lbl = cyc.label if cyc else "Current Observation Cycle"
    eff_cycle_id = cyc.id if cyc else None

    students = db.scalars(
        select(StudentModel)
        .where(StudentModel.class_id == cls.id, StudentModel.status == "active")
        .order_by(StudentModel.roll_no.asc())
    ).all()

    generated = []
    skipped_withdrawn = 0
    for s in students:
        # Skip students whose consent has been withdrawn!
        if s.active_consent_id is None:
            skipped_withdrawn += 1
            continue
        con = db.get(ConsentModel, s.active_consent_id)
        if con and con.revoked_at is not None:
            skipped_withdrawn += 1
            continue

        asms = db.scalars(
            select(AssessmentModel)
            .where(AssessmentModel.student_id == s.id)
            .order_by(AssessmentModel.created_at.desc())
        ).all()
        latest = asms[0] if asms else None
        if not latest:
            continue

        fam_lang = s.home_lang or s.preferred_lang or "hi-IN"
        try:
            pack = load_pack(fam_lang)
        except FileNotFoundError:
            pack = load_pack("hi-IN")

        passage_title = latest.passage_id
        for p in pack["passages"]:
            if p["id"] == latest.passage_id:
                passage_title = p["title"]
                break
        cnt_item = db.get(ContentItemModel, latest.passage_id)
        if cnt_item:
            passage_title = cnt_item.title

        rep_data = build_guardian_report_payload(
            student_name_or_ref=s.display_name or s.student_ref,
            school_name=sch.name if sch else "School",
            cycle_label=cyc_lbl,
            passage_title=passage_title,
            sba_level=latest.sba_level or "level_3",
            pack=pack,
        )
        gid = f"grep-{uuid.uuid4().hex[:10]}"
        db.add(
            GuardianReportModel(
                id=gid,
                student_id=s.id,
                class_id=cls.id,
                cycle_id=eff_cycle_id,
                org_path=cls.org_path,
                language=pack["manifest"]["code"],
                report_json=json.dumps(rep_data, ensure_ascii=False),
                generated_at=now_iso(),
            )
        )
        generated.append({"id": gid, "student_id": s.id, "student_label": s.display_name or s.student_ref, **rep_data})

    append_audit_log(
        db,
        caller.user_id,
        "GUARDIAN_REPORTS_GENERATED",
        "class",
        cls.id,
        {"generated_count": len(generated), "skipped_withdrawn": skipped_withdrawn, "phone_numbers_stored": 0},
    )
    db.commit()
    return {
        "class_id": cls.id,
        "cycle_id": eff_cycle_id,
        "generated_count": len(generated),
        "skipped_consent_withdrawn": skipped_withdrawn,
        "reports": generated,
    }


@router.get("/v1/guardian-reports")
def api_list_guardian_reports(
    class_id: str = Query(...),
    cycle_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    cls = db.get(ClassModel, class_id)
    if not cls or not can_caller_access_class(db, caller, cls):
        raise HTTPException(status_code=403, detail="Unauthorized class access")
    rows = db.scalars(
        select(GuardianReportModel)
        .where(GuardianReportModel.class_id == cls.id)
        .order_by(GuardianReportModel.generated_at.desc())
    ).all()
    if cycle_id:
        rows = [r for r in rows if r.cycle_id == cycle_id]
    return {
        "reports": [
            {
                "id": r.id,
                "student_id": r.student_id,
                "cycle_id": r.cycle_id,
                "language": r.language,
                "shared_via": r.shared_via,
                "shared_at": r.shared_at,
                **json.loads(r.report_json),
            }
            for r in rows
        ]
    }


@router.get("/v1/guardian-reports/{report_id}.pdf")
def api_get_guardian_report_pdf(
    report_id: str,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    rep = db.get(GuardianReportModel, report_id)
    if not rep or not is_within_org_scope(rep.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Guardian report not found")
    html_doc = render_guardian_report_html(json.loads(rep.report_json))
    body, media_type = try_render_pdf_bytes(html_doc)
    headers = {}
    if media_type == "application/pdf":
        headers["Content-Disposition"] = f'inline; filename="guardian_report_{report_id}.pdf"'
    return Response(content=body, media_type=media_type, headers=headers)


@router.post("/v1/guardian-reports/{report_id}/share")
def api_mark_guardian_report_shared(
    report_id: str,
    payload: GuardianReportSharePayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    rep = db.get(GuardianReportModel, report_id)
    if not rep or not is_within_org_scope(rep.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Guardian report not found")
    rep.shared_via = payload.shared_via
    rep.shared_at = now_iso()
    data = json.loads(rep.report_json)
    append_audit_log(
        db,
        caller.user_id,
        "GUARDIAN_REPORT_SHARED",
        "guardian_report",
        rep.id,
        {"shared_via": payload.shared_via, "phone_stored": False},
    )
    db.commit()
    return {
        "id": rep.id,
        "shared_via": rep.shared_via,
        "shared_at": rep.shared_at,
        "whatsapp_share_url": data.get("whatsapp_share_url"),
    }


@router.post("/v1/consents/{student_id}/withdraw")
def api_withdraw_consent(
    student_id: str,
    payload: ConsentWithdrawPayload,
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    if caller.role not in ("teacher", "head_teacher"):
        raise HTTPException(status_code=403, detail="Restricted to school staff")
    stu = db.get(StudentModel, student_id)
    if not stu or not is_within_org_scope(stu.org_path, caller.org_path):
        raise HTTPException(status_code=404, detail="Student not found")

    consents = db.scalars(select(ConsentModel).where(ConsentModel.student_id == stu.id)).all()
    now_s = now_iso()
    for c in consents:
        c.revoked_at = now_s
    stu.active_consent_id = None

    # Remove unshared guardian reports so withdrawn families receive no further reports
    for gr in db.scalars(select(GuardianReportModel).where(GuardianReportModel.student_id == stu.id)).all():
        db.delete(gr)

    purged_info = None
    if payload.delete_existing_data:
        purged_info = purge_single_student_cascade(db, stu, caller.user_id, reason="consent_withdrawal")
    else:
        append_audit_log(
            db,
            caller.user_id,
            "CONSENT_WITHDRAWN",
            "student",
            stu.student_ref,
            {"reason": payload.reason},
        )
    db.commit()
    return {
        "withdrawn": True,
        "student_id": student_id,
        "purged": bool(purged_info),
        "purge_details": purged_info,
    }


# ==============================================================================
# SP-11 (PART 2): HPC-READY DRAFT CSV & BULK CLASS PDF REPORTS
# ==============================================================================


@router.get("/v1/classes/{class_id}/export/hpc-draft.csv")
def api_export_hpc_draft_csv(
    class_id: str,
    cycle: str | None = Query(default=None),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    cls = db.get(ClassModel, class_id)
    if not cls or not can_caller_access_class(db, caller, cls):
        raise HTTPException(status_code=403, detail="Unauthorized class export")
    sch = db.get(OrgModel, cls.school_id)
    students = {
        s.id: s
        for s in db.scalars(select(StudentModel).where(StudentModel.class_id == cls.id)).all()
    }
    ratings_by_asm = {
        r.assessment_id: r
        for r in db.scalars(select(RubricRatingModel).where(RubricRatingModel.org_path == cls.org_path)).all()
    }
    levels_by_stu = {
        l.student_id: l.level_id
        for l in db.scalars(select(StudentLevelStateModel).where(StudentLevelStateModel.org_path == cls.org_path)).all()
    }
    asms = db.scalars(
        select(AssessmentModel)
        .where(AssessmentModel.class_id == cls.id)
        .order_by(AssessmentModel.created_at.desc())
    ).all()
    if cycle:
        asms = [a for a in asms if a.cycle_id == cycle or a.cycle_label == cycle]

    rows_ctx = []
    for a in asms:
        stu = students.get(a.student_id)
        res = json.loads(a.result_json)
        bench = res.get("benchmark", {})
        rr = ratings_by_asm.get(a.id)
        rmap = json.loads(rr.ratings_json) if rr else {}
        rows_ctx.append({
            "school_code": sch.udise_code if sch and sch.udise_code else "",
            "academic_year": cls.academic_year,
            "hpc_term": a.cycle_label,
            "grade": a.grade,
            "section": cls.section,
            "roll_no": stu.roll_no if stu else 0,
            "student_ref": stu.student_ref if stu else a.student_id,
            "lang": a.lang,
            "ecl_codes": ";".join(bench.get("ecl_codes", [])),
            "sba_level": a.sba_level or "",
            "rubric_accuracy": rmap.get("accuracy", ""),
            "rubric_speed": rmap.get("speed", ""),
            "rubric_expression": rmap.get("expression", ""),
            "rubric_comprehension": rmap.get("comprehension", ""),
            "rubric_version": rr.rubric_version if rr else "",
            "reading_level": levels_by_stu.get(a.student_id, ""),
            "assessment_date": a.created_at[:10],
            "version_stamp": f"{a.engine_ver}/{a.pack_ver}/{a.benchmark_ver}",
        })

    csv_text, fname = render_class_csv(rows_ctx, "hpc_draft_v1")
    append_audit_log(db, caller.user_id, "HPC_DRAFT_CSV_EXPORTED", "class", cls.id, {"rows": len(rows_ctx)})
    db.commit()
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/v1/classes/{class_id}/reports/bulk.pdf")
def api_export_bulk_class_reports(
    class_id: str,
    cycle: str | None = Query(default=None),
    db: Session = Depends(get_db),
    caller: CallerContext = Depends(get_caller),
):
    cls = db.get(ClassModel, class_id)
    if not cls or not can_caller_access_class(db, caller, cls):
        raise HTTPException(status_code=403, detail="Unauthorized bulk report export")
    sch = db.get(OrgModel, cls.school_id)
    students = {
        s.id: s
        for s in db.scalars(select(StudentModel).where(StudentModel.class_id == cls.id)).all()
    }
    asms = db.scalars(
        select(AssessmentModel)
        .where(AssessmentModel.class_id == cls.id)
        .order_by(AssessmentModel.created_at.asc())
    ).all()
    latest_by_stu: dict[str, AssessmentModel] = {}
    for a in asms:
        if cycle is None or a.cycle_id == cycle or a.cycle_label == cycle:
            latest_by_stu[a.student_id] = a

    ratings_by_asm = {
        r.assessment_id: {"rubric_id": r.rubric_id, "rubric_version": r.rubric_version, "ratings": json.loads(r.ratings_json)}
        for r in db.scalars(select(RubricRatingModel).where(RubricRatingModel.org_path == cls.org_path)).all()
    }

    sheets = []
    for sid, a in latest_by_stu.items():
        stu = students.get(sid)
        pack = load_pack(a.lang)
        pas_title = a.passage_id
        for p in pack["passages"]:
            if p["id"] == a.passage_id:
                pas_title = p["title"]
                break
        sheets.append(
            render_report_card_html(
                assessment=json.loads(a.result_json),
                student_ref=stu.student_ref if stu else sid,
                student_name=stu.display_name if stu else None,
                school_name=sch.name if sch else "School",
                udise_code=sch.udise_code if sch and sch.udise_code else "",
                class_label=cls.label or f"Class {cls.grade}-{cls.section}",
                pack_manifest=pack["manifest"],
                passage_title=pas_title,
                created_at=a.created_at,
                rubric_rating=ratings_by_asm.get(a.id),
            )
        )

    combined_html = "\n".join(sheets) if sheets else "<html><body><p>No observations recorded in this cycle yet.</p></body></html>"
    body, media_type = try_render_pdf_bytes(combined_html)
    headers = {}
    if media_type == "application/pdf":
        headers["Content-Disposition"] = f'attachment; filename="vaaninipun_bulk_{cls.id}.pdf"'
    return Response(content=body, media_type=media_type, headers=headers)
