"""Owner-session bridge to the IDEA Sites interface.

The popup keeps Google/Trello credentials on the IDEA OS origin. Only the
configured Sites origin may talk to it; it never exposes session cookies.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from app.core.container import Container, RequestScopedServices
from app.domain.entities import User
from app.interfaces.api.dependencies import get_container, get_current_user, get_request_scope
from app.interfaces.api.v1.trello import _editable_card

router = APIRouter(tags=["sites"])

# Public origin, not a credential. No wildcard, caller-supplied return URL,
# or query-string override is accepted.
SITES_ORIGIN = "https://idea-agency-hub.flowerylemon16.chatgpt.site"


@router.get("/sites/connect", response_class=HTMLResponse, include_in_schema=False)
async def connect_sites(request: Request) -> HTMLResponse:
    """Serve the narrow bridge; data calls still use get_current_user.

    The shell contains no data and may render before sign-in. /auth/google/me
    must succeed before the bridge announces readiness.
    """
    del request
    return HTMLResponse(
        content=_HTML,
        headers={
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": (
                "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; "
                "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
                "form-action 'none'"
            ),
            "X-Content-Type-Options": "nosniff",
        },
    )


_HTML = """<!doctype html>
<html lang="he" dir="rtl"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>IDEA — חיבור סביבת העבודה</title>
<style>
body{font:16px Arial,sans-serif;background:#f7f6f9;color:#302837;margin:0;padding:32px}
main{max-width:460px;background:#fff;border:1px solid #e5dbea;border-radius:16px;
margin:24px auto;padding:30px;line-height:1.8}h1{font-size:26px;color:#754589}
a,button{display:inline-block;background:#754589;color:white;border:0;border-radius:7px;
padding:10px 18px;font:inherit;text-decoration:none;cursor:pointer}[hidden]{display:none}
small{color:#766480}#status{padding:15px;background:#f1e9f5;border-radius:8px}
</style><main><h1>IDEA — סביבת עבודה מחוברת</h1>
<p id="status" role="status">בודקת את ההתחברות שלך…</p>
<p>חלון זה מחבר את האתר החדש לנתוני IDEA OS באמצעות החשבון שלך.
פרטי ההתחברות נשארים במערכת המקור.</p>
<a id="signin" href="/api/v1/auth/google/login" hidden>כניסה עם Google</a>
<button id="retry" hidden>בדיקה מחדש</button>
<p><small>השאר את החלון פתוח בזמן העבודה באתר. סגירתו מנתקת את החיבור.
הסרת פרויקט דורשת אישור מפורש. כרטיסי Trello נארכבים ואינם נמחקים. 
שיתוף ושליחת הודעות אינם זמינים כאן.</small></p>
<button id="disconnect">ניתוק וסגירת החלון</button></main>
<script src="/static/sites-bridge.js" defer></script></html>"""


# These writes require an explicit, named confirmation in addition to the
# existing owner session. The chat orchestrator's approval gate is unchanged.

class RemoveProjectRequest(BaseModel):
    confirmed: Literal[True]
    confirmed_name: str = Field(min_length=1, max_length=500)
    expected_revision: datetime | None = Field(...)


@router.post("/api/v1/sites/projects/trello/{card_id}/remove")
async def archive_site_card(
    card_id: str,
    body: RemoveProjectRequest,
    _user: User = Depends(get_current_user),
    container: Container = Depends(get_container),
) -> dict[str, str]:
    card = await _editable_card(container, card_id)
    if card.name != body.confirmed_name or card.last_activity != body.expected_revision:
        raise HTTPException(status_code=409, detail="Card changed; refresh and confirm again")
    if not await container.trello_client.archive_card(card.id):
        raise HTTPException(status_code=503, detail="Archive did not complete")
    return {"status": "archived"}


@router.post("/api/v1/sites/projects/native/{project_id}/remove")
async def delete_site_project(
    project_id: uuid.UUID,
    body: RemoveProjectRequest,
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> dict[str, str]:
    project = await scope.manage_projects.get_or_raise(project_id)
    if project.user_id != user.id:
        raise HTTPException(status_code=404, detail="Project not found")
    if project.name != body.confirmed_name or project.updated_at != body.expected_revision:
        raise HTTPException(status_code=409, detail="Project changed; refresh and confirm again")
    await scope.manage_projects.delete(project_id)
    return {"status": "deleted"}


@router.get("/api/v1/sites/status")
async def sites_server_status(_user: User = Depends(get_current_user)) -> dict[str, str]:
    return {"status": "connected"}
