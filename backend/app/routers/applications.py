import asyncio
import json
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.models import ApplicationOut, ApproveApplicationIn, AuthUserOut, StartApplicationIn
from app.services.apply_agent import agent_manager
from app.services.auth import get_current_user

router = APIRouter(prefix="/api/applications", tags=["applications"])


@router.get("", response_model=list[ApplicationOut])
async def list_applications(
    current_user: AuthUserOut = Depends(get_current_user),
) -> list[ApplicationOut]:
    return agent_manager.list_applications(current_user.id)


@router.post("/start", response_model=ApplicationOut, status_code=202)
async def start_application(
    payload: StartApplicationIn,
    current_user: AuthUserOut = Depends(get_current_user),
) -> ApplicationOut:
    return await agent_manager.start_application(
        event_id=payload.event_id,
        user_id=current_user.id,
        force=payload.force,
        simulate_captcha=payload.simulate_captcha,
    )


@router.get("/{app_id}", response_model=ApplicationOut)
async def get_application(
    app_id: str,
    current_user: AuthUserOut = Depends(get_current_user),
) -> ApplicationOut:
    return agent_manager.get_application(app_id, user_id=current_user.id)


@router.get("/{app_id}/stream")
async def stream_application(
    app_id: str,
    current_user: AuthUserOut = Depends(get_current_user),
) -> StreamingResponse:
    initial = agent_manager.get_application(app_id, user_id=current_user.id)
    session = agent_manager.sessions.get(app_id)
    queue: asyncio.Queue = asyncio.Queue()
    if session:
        session.sse_queues.append(queue)

    async def event_generator():
        try:
            sent_seqs: set[int] = set()
            for entry in initial.log:
                sent_seqs.add(entry.seq)
                yield f"event: log\ndata: {json.dumps(entry.model_dump())}\n\n"
            yield f"event: state\ndata: {json.dumps(initial.model_dump())}\n\n"

            if not session or initial.status in (
                "submitted",
                "ready_for_manual_submit",
                "failed",
                "cancelled",
            ):
                yield f"event: done\ndata: {json.dumps({'status': initial.status})}\n\n"
                return

            while True:
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=15.0)
                except asyncio.TimeoutError:
                    current = agent_manager.get_application(app_id)
                    if current.status in (
                        "submitted",
                        "ready_for_manual_submit",
                        "failed",
                        "cancelled",
                    ):
                        yield f"event: state\ndata: {json.dumps(current.model_dump())}\n\n"
                        yield f"event: done\ndata: {json.dumps({'status': current.status})}\n\n"
                        break
                    yield ": keepalive\n\n"
                    continue
                ev_name = msg["event"]
                data = msg["data"]
                if ev_name == "log":
                    seq = data.get("seq")
                    if seq in sent_seqs:
                        continue
                    sent_seqs.add(seq)
                yield f"event: {ev_name}\ndata: {json.dumps(data)}\n\n"
                if ev_name == "done":
                    break
        finally:
            if session and queue in session.sse_queues:
                session.sse_queues.remove(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/{app_id}/resume", response_model=ApplicationOut)
async def resume_application(
    app_id: str,
    current_user: AuthUserOut = Depends(get_current_user),
) -> ApplicationOut:
    return await agent_manager.resume_from_human(app_id, user_id=current_user.id)


@router.post("/{app_id}/approve", response_model=ApplicationOut)
async def approve_application(
    app_id: str,
    payload: ApproveApplicationIn,
    current_user: AuthUserOut = Depends(get_current_user),
) -> ApplicationOut:
    return await agent_manager.approve_application(
        app_id=app_id,
        user_id=current_user.id,
        final_answers=payload.final_answers,
        consent_confirmed=payload.consent_confirmed,
    )


@router.post("/{app_id}/close", response_model=ApplicationOut)
async def close_application_browser(
    app_id: str,
    current_user: AuthUserOut = Depends(get_current_user),
) -> ApplicationOut:
    return await agent_manager.close_handoff_browser(app_id, user_id=current_user.id)


@router.post("/{app_id}/cancel", response_model=ApplicationOut)
async def cancel_application(
    app_id: str,
    current_user: AuthUserOut = Depends(get_current_user),
) -> ApplicationOut:
    return await agent_manager.cancel_application(app_id, user_id=current_user.id)
