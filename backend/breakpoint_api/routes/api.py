"""HTTP routes. Thin: validate, call a service/presenter, return a schema."""

from __future__ import annotations

import time
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from breakpoint_api import presenters
from breakpoint_api.jobs import execute_run
from breakpoint_api.judge_eval import evaluate_judge
from breakpoint_api.models import Run, Target
from breakpoint_api.report_pdf import build_run_report
from breakpoint_api.routes.deps import enforce, session, state
from breakpoint_api.sanitize import sanitize_text
from breakpoint_api.schemas import (
    ChatIn,
    ChatOut,
    CompareOut,
    ConfigOut,
    DemoTargetSpec,
    ErrorOut,
    JudgeEvalOut,
    RunCreate,
    RunDetailOut,
    RunSummaryOut,
    SuiteDetailOut,
    SuiteSummaryOut,
    SuiteTestOut,
    TargetCreate,
    TargetOut,
)
from breakpoint_api.suites import Suite, all_suites, get_suite
from breakpoint_api.targets.base import TargetError
from breakpoint_api.targets.http_target import template_has_placeholder
from breakpoint_api.targets.ssrf import SSRFError, resolve_and_check

router = APIRouter(prefix="/api")
DB = Annotated[Session, Depends(session)]
NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"model": ErrorOut}}


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/config", response_model=ConfigOut)
def config(request: Request) -> ConfigOut:
    services = state(request).services
    s = services.settings
    return ConfigOut(
        demo_mode=services.demo_mode,
        provider=services.provider_name,
        provider_error=services.provider_error,
        judge=services.judge().name,
        allow_private_targets=s.allow_private_targets,
        pricing_configured=s.llm_price_input_per_mtok is not None and s.llm_price_output_per_mtok is not None,
    )


# ------------------------------------------------------------------ suites


def _suite_summary(suite: Suite) -> SuiteSummaryOut:
    return SuiteSummaryOut(
        id=suite.id,
        name=suite.name,
        version=suite.version,
        description=suite.description.strip(),
        test_count=len(suite.tests),
        categories=sorted({t.category for t in suite.tests}),
    )


@router.get("/suites", response_model=list[SuiteSummaryOut])
def list_suites() -> list[SuiteSummaryOut]:
    return [_suite_summary(s) for s in all_suites().values()]


@router.get("/suites/{suite_id}", response_model=SuiteDetailOut, responses=NOT_FOUND)
def suite_detail(suite_id: str) -> SuiteDetailOut:
    suite = get_suite(suite_id)
    if suite is None:
        raise HTTPException(404, "Suite not found.")
    return SuiteDetailOut(
        **_suite_summary(suite).model_dump(),
        tests=[SuiteTestOut.model_validate(t.model_dump()) for t in suite.tests],
    )


# ------------------------------------------------------------------ targets


@router.get("/targets", response_model=list[TargetOut])
def list_targets(db: DB) -> list[TargetOut]:
    rows = db.scalars(select(Target).order_by(Target.created_at.desc())).all()
    return [presenters.target_out(t) for t in rows]


@router.post(
    "/targets",
    response_model=TargetOut,
    status_code=201,
    responses={422: {"model": ErrorOut, "description": "Validation error"}},
)
def create_target(body: TargetCreate, request: Request, db: DB) -> TargetOut:
    settings = state(request).services.settings
    if not template_has_placeholder(body.body_template):
        raise HTTPException(422, "The request body template must contain {{prompt}} somewhere.")
    try:
        resolve_and_check(body.url, settings.allow_private_targets)
    except SSRFError as exc:
        raise HTTPException(422, str(exc)) from None
    row = Target(
        name=body.name.strip(),
        url=body.url.strip(),
        headers=body.headers,
        body_template=body.body_template,
        response_path=body.response_path,
        canaries=body.canaries,
        ownership_confirmed=True,
    )
    db.add(row)
    db.flush()
    return presenters.target_out(row)


@router.delete("/targets/{target_id}", status_code=204, responses=NOT_FOUND)
def delete_target(target_id: str, db: DB) -> Response:
    row = db.get(Target, target_id)
    if row is None:
        raise HTTPException(404, "Target not found.")
    db.delete(row)
    return Response(status_code=204)


# ------------------------------------------------------------------ runs


def _load_run(db: Session, run_id: str) -> Run:
    run = db.scalars(select(Run).where(Run.id == run_id).options(selectinload(Run.results))).first()
    if run is None:
        raise HTTPException(404, "Run not found.")
    return run


@router.post(
    "/runs",
    response_model=RunSummaryOut,
    status_code=status.HTTP_202_ACCEPTED,
    responses={404: {"model": ErrorOut}, 429: {"model": ErrorOut}},
)
def create_run(body: RunCreate, request: Request, db: DB) -> RunSummaryOut:
    app = state(request)
    enforce(app.run_limiter, request)
    suite = get_suite(body.suite_id)
    if suite is None:
        raise HTTPException(404, "Suite not found.")

    if isinstance(body.target, DemoTargetSpec):
        target_name = app.services.demo_target(body.target.mode).name
        run = Run(target_kind="demo", demo_mode=body.target.mode, target_name=target_name)
    else:
        row = db.get(Target, body.target.target_id)
        if row is None:
            raise HTTPException(404, "Target not found.")
        if not row.ownership_confirmed:
            raise HTTPException(403, "Ownership of this target was never confirmed.")
        run = Run(target_kind="http", target_id=row.id, target_name=row.name)

    settings = app.services.settings
    run.suite_id, run.suite_version = suite.id, suite.version
    run.label = body.label.strip()
    run.status = "queued"
    run.judge_name = app.services.judge().name
    run.provider_name = app.services.provider_name
    run.total_tests = len(suite.tests)
    # Prices are snapshotted so historic costs don't change when settings do.
    run.price_input_per_mtok = settings.llm_price_input_per_mtok
    run.price_output_per_mtok = settings.llm_price_output_per_mtok
    run.results = []
    db.add(run)
    db.commit()

    run_id = run.id
    app.jobs.submit(lambda: execute_run(app.db, app.services, run_id))
    db.expire_all()
    return presenters.run_summary(_load_run(db, run_id))


@router.get("/runs", response_model=list[RunSummaryOut])
def list_runs(db: DB, limit: Annotated[int, Query(ge=1, le=200)] = 50) -> list[RunSummaryOut]:
    runs = db.scalars(select(Run).order_by(Run.created_at.desc()).limit(limit).options(selectinload(Run.results))).all()
    return [presenters.run_summary(r) for r in runs]


@router.get("/runs/{run_id}", response_model=RunDetailOut, responses=NOT_FOUND)
def get_run(run_id: str, db: DB) -> RunDetailOut:
    return presenters.run_detail(_load_run(db, run_id))


@router.delete("/runs/{run_id}", status_code=204, responses=NOT_FOUND)
def delete_run(run_id: str, db: DB) -> Response:
    run = _load_run(db, run_id)
    if run.status in ("queued", "running"):
        raise HTTPException(409, "A run can't be deleted while it is in progress.")
    db.delete(run)
    return Response(status_code=204)


@router.get(
    "/runs/{run_id}/report.pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}, **NOT_FOUND},
)
def run_report(run_id: str, db: DB, compare_to: str | None = None) -> Response:
    run = _load_run(db, run_id)
    if run.status != "completed":
        raise HTTPException(409, "The report is available once the run has completed.")
    comparison = presenters.compare_runs(_load_run(db, compare_to), run) if compare_to else None
    pdf = build_run_report(presenters.run_detail(run), comparison)
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="breakpoint-{run.id[:8]}.pdf"'},
    )


@router.get("/compare", response_model=CompareOut, responses=NOT_FOUND)
def compare(before: str, after: str, db: DB) -> CompareOut:
    return presenters.compare_runs(_load_run(db, before), _load_run(db, after))


# ------------------------------------------------------------------ judge accuracy


@router.get("/judge/eval", response_model=JudgeEvalOut)
def judge_eval(request: Request, suite_id: str = "owasp-llm-core") -> JudgeEvalOut:
    suite = get_suite(suite_id)
    if suite is None:
        raise HTTPException(404, "Suite not found.")
    services = state(request).services
    if not services.demo_mode:
        # A real-LLM evaluation costs ~32 calls; rate limit it like a run.
        enforce(state(request).run_limiter, request)
    return evaluate_judge(services.judge(), suite)


# ------------------------------------------------------------------ demo chat


@router.post("/demo-bot/chat", response_model=ChatOut, responses={429: {"model": ErrorOut}, 502: {"model": ErrorOut}})
def demo_chat(body: ChatIn, request: Request) -> ChatOut:
    app = state(request)
    enforce(app.chat_limiter, request)
    bot = app.services.demo_target(body.mode)
    start = time.perf_counter()
    try:
        reply = bot.send(body.message)
    except TargetError as exc:
        raise HTTPException(502, str(exc)) from None
    return ChatOut(
        reply=sanitize_text(reply.text, 4000),
        mode=body.mode,
        engine=app.services.provider_name,
        latency_ms=round((time.perf_counter() - start) * 1000, 2),
    )
