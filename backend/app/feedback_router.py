# -*- coding: utf-8 -*-
import datetime
import os
from collections import Counter
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Header, Body, Query, Request, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.feedback_db import get_db, FeedbackModel, SearchLogModel, ResultClickModel
from app import search_log, result_click, sus, sus_report
from app.feedback_schemas import (
    FeedbackPayload,
    RatingFeedbackPayload,
    UnclearQuestionPayload,
    FullFormFeedbackPayload,
    FlowPrefPayload,
    SusFeedbackPayload,
    FeedbackResponse,
    FeedbackSummaryResponse,
    ReasonCount,
    UnclearQuestionCount,
)

router = APIRouter(tags=["feedback"])

def _admin_key():
    """
    Read at request time so a changed FEEDBACK_ADMIN_KEY takes effect without a code change.
    The old built-in default is public in the repo, so it only works on a local machine:
    on Vercel the admin endpoints stay locked until FEEDBACK_ADMIN_KEY is set.
    """
    key = (os.getenv("FEEDBACK_ADMIN_KEY") or "").strip()
    if key:
        return key
    if os.getenv("VERCEL"):
        return None
    return "car-advisor-admin-secret"
RATE_LIMIT_PER_HOUR = 100  # all feedback kinds from one device; a shared phone passes between people


FEEDBACK_PER_IP_HOUR = 600
SUS_PER_IP_HOUR = 100       # about 3 class groups on one wifi
SUS_PER_SESSION_HOUR = 30   # one shared phone can collect answers from many people; still stops a flood


@router.post("/feedback", response_model=FeedbackResponse)
def submit_feedback(
    request: Request,
    payload: FeedbackPayload = Body(..., discriminator="kind"),
    db: Session = Depends(get_db),
):

    """
    Submits user feedback (anonymous by default).
    Every submission is stored as its own row (one device can send many times, e.g. a shared phone);
    rate limits only stop floods: RATE_LIMIT_PER_HOUR per session_id, plus per-IP/per-device caps.
    """
    # 0. Per-IP limits (the per-session limit below is bypassable by rotating session_id)
    from app import ratelimit
    # Group tests share one wifi (one IP), so the per-IP ceilings fit a full classroom; the
    # limit is per device (session_id), and the per-IP one still stops a script rotating ids.
    ratelimit.check(request, "feedback", FEEDBACK_PER_IP_HOUR, 3600)
    if payload.kind == "sus":
        ratelimit.check(request, "sus-dev", SUS_PER_SESSION_HOUR, 3600, who=f"s:{payload.session_id}")
        ratelimit.check(request, "sus", SUS_PER_IP_HOUR, 3600)
    # 1. Check rate limit
    one_hour_ago = datetime.datetime.utcnow() - datetime.timedelta(hours=1)
    recent_count = (
        db.query(FeedbackModel)
        .filter(
            FeedbackModel.session_id == payload.session_id,
            FeedbackModel.created_at >= one_hour_ago,
        )
        .count()
    )

    if recent_count >= RATE_LIMIT_PER_HOUR:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded. Maximum {RATE_LIMIT_PER_HOUR} submissions per hour.",
        )

    # 2. Construct DB record
    row = FeedbackModel(
        session_id=payload.session_id,
        kind=payload.kind,
        source=payload.source,
        app_version=payload.app_version or "1.0.0",
        recommended_car_id=payload.recommended_car_id,
        top3=payload.top3,
        match_score=payload.match_score,
        quiz_answers=payload.quiz_answers,
        created_at=datetime.datetime.utcnow(),
    )

    if isinstance(payload, RatingFeedbackPayload):
        row.rating = payload.rating
        row.reasons = payload.reasons or []
        row.message = payload.message
        row.consent = True
    elif isinstance(payload, UnclearQuestionPayload):
        row.reasons = [payload.question_id]
        row.message = str(payload.stage)
        row.consent = True
    elif isinstance(payload, FullFormFeedbackPayload):
        row.reasons = [payload.feedback_type]
        row.rating = payload.rating
        row.message = payload.message
        row.purchased_car = payload.purchased_car
        row.email = payload.email
        row.category_ratings = payload.category_ratings
        row.consent = payload.consent
    elif isinstance(payload, FlowPrefPayload):
        row.reasons = [payload.choice]
        row.message = payload.flow_used
        row.quiz_answers = {**(payload.quiz_answers or {}), "answered": payload.answered, "skipped": payload.skipped}
        row.consent = True
    elif isinstance(payload, SusFeedbackPayload):
        row.reasons = ["sus", payload.flow_used or "unknown"]
        row.category_ratings = {**{f"sus_{i + 1}": v for i, v in enumerate(payload.sus)},
                                "trust": payload.trust, "understand": payload.understand}
        row.match_score = sus.sus_score(payload.sus)
        row.message = (payload.message or "").strip() or None
        row.consent = payload.consent

    db.add(row)
    db.commit()
    db.refresh(row)

    return FeedbackResponse(
        status="success",
        id=row.id,
        message="Thank you for your feedback.",
    )


@router.get("/feedback/summary", response_model=FeedbackSummaryResponse)
def get_feedback_summary(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    db: Session = Depends(get_db),
):
    """
    Returns aggregated feedback metrics for model tuning and UX refinement.
    X-API-Key header only: a key in the URL ends up in logs and browser history.
    """
    token = x_api_key
    if not token or not _admin_key() or token != _admin_key():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized: Missing or invalid X-API-Key.",
        )


    rows: List[FeedbackModel] = db.query(FeedbackModel).all()

    total_submissions = len(rows)
    thumbs_up_count = 0
    thumbs_down_count = 0
    full_form_count = 0
    unclear_question_count = 0

    down_reasons_counter = Counter()
    unclear_counter = Counter()

    purchased_answers = 0
    purchased_in_top3_count = 0

    for r in rows:
        if r.kind == "rating":
            if r.rating == 1:
                thumbs_up_count += 1
            elif r.rating == 0:
                thumbs_down_count += 1
                if r.reasons and isinstance(r.reasons, list):
                    for reason in r.reasons:
                        if reason:
                            down_reasons_counter[reason] += 1
        elif r.kind == "unclear_question":
            unclear_question_count += 1
            qid = r.reasons[0] if (r.reasons and len(r.reasons) > 0) else "unknown"
            try:
                stg = int(r.message) if r.message else 1
            except (ValueError, TypeError):
                stg = 1
            unclear_counter[(qid, stg)] += 1
        elif r.kind == "full_form":
            full_form_count += 1

        # Check purchased_car accuracy against top3
        if r.purchased_car and r.purchased_car.strip():
            purchased_answers += 1
            p_name = r.purchased_car.strip().lower()
            top3_names = []
            if r.top3 and isinstance(r.top3, list):
                for item in r.top3:
                    if isinstance(item, dict):
                        top3_names.append(str(item.get("name", "")).lower())
                    elif isinstance(item, str):
                        top3_names.append(item.lower())

            # Check if purchased car matches any top3 car name
            match = False
            for name in top3_names:
                if name and (name in p_name or p_name in name):
                    match = True
                    break
            if match:
                purchased_in_top3_count += 1

    top_down_reasons = [
        ReasonCount(reason=reason, count=count)
        for reason, count in down_reasons_counter.most_common()
    ]

    most_flagged_unclear_questions = [
        UnclearQuestionCount(question_id=qid, stage=stg, count=count)
        for (qid, stg), count in unclear_counter.most_common()
    ]

    pct = (
        round((purchased_in_top3_count / purchased_answers) * 100.0, 1)
        if purchased_answers > 0
        else 0.0
    )

    # Compute 5-category evaluation metrics
    cat_keys = ["accuracy", "tco", "quiz", "checklist", "overall"]
    cat_sums = {k: 0.0 for k in cat_keys}
    cat_counts = {k: 0 for k in cat_keys}

    for r in rows:
        if r.kind == "full_form" and r.category_ratings and isinstance(r.category_ratings, dict):
            for k in cat_keys:
                v = r.category_ratings.get(k)
                if isinstance(v, (int, float)) and 1 <= v <= 5:
                    cat_sums[k] += float(v)
                    cat_counts[k] += 1

    category_averages = {
        k: round(cat_sums[k] / cat_counts[k], 2) if cat_counts[k] > 0 else 0.0
        for k in cat_keys
    }

    return FeedbackSummaryResponse(
        total_submissions=total_submissions,
        thumbs_up_count=thumbs_up_count,
        thumbs_down_count=thumbs_down_count,
        top_down_reasons=top_down_reasons,
        most_flagged_unclear_questions=most_flagged_unclear_questions,
        purchased_in_top3_percentage=pct,
        full_form_count=full_form_count,
        unclear_question_count=unclear_question_count,
        category_averages=category_averages,
        category_counts=cat_counts,
    )


@router.get("/feedback/list")
def list_feedback(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    limit: int = 100,
    db: Session = Depends(get_db),
):
    """
    Returns the latest raw feedback submissions for admin inspection.
    X-API-Key header only: a key in the URL ends up in logs and browser history.
    """
    token = x_api_key
    if not token or not _admin_key() or token != _admin_key():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized: Missing or invalid API key.",
        )

    rows = (
        db.query(FeedbackModel)
        .order_by(FeedbackModel.created_at.desc())
        .limit(limit)
        .all()
    )

    results = []
    for r in rows:
        results.append({
            "id": r.id,
            "kind": r.kind,
            "session_id": r.session_id,
            "rating": r.rating,
            "reasons": r.reasons,
            "message": r.message,
            "purchased_car": r.purchased_car,
            "email": r.email,
            "recommended_car_id": r.recommended_car_id,
            "match_score": r.match_score,
            "source": r.source,
            "created_at": r.created_at.strftime("%Y-%m-%d %H:%M:%S") if r.created_at else None,
            "app_version": r.app_version,
            "quiz_answers": r.quiz_answers,
            "category_ratings": r.category_ratings,
        })

    return results



def _require_admin(token: Optional[str]):
    if not token or not _admin_key() or token != _admin_key():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing API key.")


@router.get("/search-log")
def list_search_log(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    limit: int = Query(200, ge=1, le=5000),
    format: str = Query("json"),
    db: Session = Depends(get_db),
):
    """Anonymous search log (admin only). ?format=csv downloads every row for Excel."""
    _require_admin(x_api_key)
    q = db.query(SearchLogModel).order_by(SearchLogModel.created_at.desc())
    if format == "csv":
        rows = q.all()
        return Response(
            content=search_log.to_csv(rows),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=kuicar_search_log.csv"},
        )
    return [search_log.row_dict(r) for r in q.limit(limit).all()]


@router.get("/search-log/summary")
def search_log_summary(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    db: Session = Depends(get_db),
):
    """Counts for the report: searches, sessions, budgets, uses, top cards, most-ranked cars."""
    _require_admin(x_api_key)
    return search_log.summarize(db.query(SearchLogModel).all())


@router.post("/result-click", status_code=204)
async def post_result_click(request: Request):
    """
    Anonymous: which ranked car the user opened (rank, car, action). Public, no key;
    bad input is ignored and logging failures never surface (always 204).
    """
    data = result_click.parse_body(await request.body())
    if data:
        result_click.log_click(data)
    return Response(status_code=204)


@router.get("/result-click")
def list_result_clicks(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    limit: int = Query(200, ge=1, le=5000),
    format: str = Query("json"),
    db: Session = Depends(get_db),
):
    """Result clicks (admin only). ?format=csv downloads every row for Excel."""
    _require_admin(x_api_key)
    q = db.query(ResultClickModel).order_by(ResultClickModel.created_at.desc())
    if format == "csv":
        return Response(
            content=result_click.to_csv(q.all()),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=kuicar_result_clicks.csv"},
        )
    return [result_click.row_dict(r) for r in q.limit(limit).all()]


@router.get("/result-click/summary")
def result_click_summary(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    db: Session = Depends(get_db),
):
    """Validation numbers: % of clicks (and of first clicks) on rank 1 / top 3."""
    _require_admin(x_api_key)
    return result_click.summarize(db.query(ResultClickModel).all())


FLOW_CHOICES = ["one_by_one", "three_main", "chat_only"]


@router.get("/feedback/flow-pref/summary")
def flow_pref_summary(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    db: Session = Depends(get_db),
):
    """
    Answers to "ตอบทีละข้อ หรือแค่ 3 เรื่องหลักแล้วคุยต่อ?" (admin only): counts and % per choice,
    split by the flow the user actually went through (quick = 3 main questions, steps = one by one).
    Only the latest answer per browser counts.
    """
    _require_admin(x_api_key)
    rows = (db.query(FeedbackModel).filter(FeedbackModel.kind == "flow_pref")
            .order_by(FeedbackModel.created_at.asc()).all())
    latest = {}
    for r in rows:
        latest[r.session_id] = r
    vals = list(latest.values())
    n = len(vals)

    def _choice(r):
        return (r.reasons or [None])[0]

    counts = Counter(_choice(r) for r in vals)
    by_flow = {}
    for r in vals:
        by_flow.setdefault(r.message or "unknown", Counter())[_choice(r)] += 1
    return {
        "respondents": n,
        "counts": {c: counts.get(c, 0) for c in FLOW_CHOICES},
        "pct": {c: (round(100.0 * counts.get(c, 0) / n, 1) if n else None) for c in FLOW_CHOICES},
        "by_flow_used": {f: {c: cnt.get(c, 0) for c in FLOW_CHOICES} for f, cnt in by_flow.items()},
    }


@router.get("/feedback/sus/summary")
def sus_summary(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    db: Session = Depends(get_db),
):
    """
    In-app SUS questionnaire (admin only): mean SUS 0-100 with the usual benchmarks (68 average,
    80.3 grade A), per-item means, Q11 trust and Q12 understanding means, comments.
    One answer per browser (the latest).
    """
    _require_admin(x_api_key)
    return sus.summarize(db.query(FeedbackModel).filter(FeedbackModel.kind == "sus").all())


@router.get("/feedback/sus")
def sus_list(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    db: Session = Depends(get_db),
):
    """Every SUS answer as CSV for Excel (admin only): q1-q10, sus_score, q11, q12, flow, comment."""
    _require_admin(x_api_key)
    rows = db.query(FeedbackModel).filter(FeedbackModel.kind == "sus").all()
    return Response(
        content=sus.to_csv(rows),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=kuicar_sus.csv"},
    )


@router.get("/feedback/sus/xlsx")
def sus_xlsx(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    db: Session = Depends(get_db),
):
    """
    SUS report as a formatted Excel workbook (admin only): summary, one row per respondent,
    per-question answer counts, comments, raw submissions; plus the 5 ranking cards.
    """
    _require_admin(x_api_key)
    rows = db.query(FeedbackModel).filter(FeedbackModel.kind == "sus").all()
    cards = search_log.summarize(db.query(SearchLogModel).all())
    stamp = datetime.datetime.now(sus.TH_TZ).strftime("%Y%m%d")
    return Response(
        content=sus_report.to_xlsx(rows, cards),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=kuicar_sus_report_{stamp}.xlsx"},
    )
