"""Owner-session bridge to the IDEA Sites interface.

The popup keeps Google/Trello credentials on the IDEA OS origin. Only the
configured Sites origin may talk to it; it never exposes session cookies.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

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
פעולות מחיקה, שיתוף ושליחת הודעות אינן זמינות בחיבור זה.</small></p>
<button id="disconnect">ניתוק וסגירת החלון</button></main>
<script src="/static/sites-bridge.js" defer></script></html>"""
