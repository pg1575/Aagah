"""Aagah API and web server.

Run:  uvicorn aagah_api.main:app --port 8000      (from the api/ folder)
The built web app (web/dist) is served from the same origin, with a fallback to index.html for app routes.
"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import admin, auth, facilities, images, live, reports, security, public, push, safety, shop, trips, ai
from .config import settings
from .db import init_db

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s %(message)s')
log = logging.getLogger('aagah')


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    auth.prune_sessions()
    stop = asyncio.Event()
    from . import fuzzy
    tasks = [asyncio.create_task(asyncio.to_thread(fuzzy._index))]      # warm the forgiving-search index
    if settings.background_jobs:
        if settings.live_enabled:
            tasks.append(asyncio.create_task(live.alerts_loop(stop)))
            tasks.append(asyncio.create_task(push.alerts_push_loop(stop)))
        tasks.append(asyncio.create_task(safety.overdue_loop(stop)))
        tasks.append(asyncio.create_task(security.retention_loop(stop)))
    yield
    stop.set()
    for t in tasks:
        t.cancel()
    for st in shop.SHOP.values():
        if st.get('conn'):
            await st['conn'].close()
    if live._http is not None:
        await live._http.aclose()


app = FastAPI(title='Aagah', version='0.1.0', lifespan=lifespan, docs_url='/api/docs', openapi_url='/api/openapi.json')
app.add_middleware(GZipMiddleware, minimum_size=800)
for r in (public.router, auth.router, trips.router, safety.router, push.router, shop.router, ai.router, images.router, admin.router, facilities.router, reports.router):
    app.include_router(r)


@app.middleware('http')
async def security_headers(request: Request, call_next):
    limited = security.check(request)
    if limited is not None:
        return limited
    resp = await call_next(request)
    security.headers(request, resp)
    resp.headers.setdefault('X-Content-Type-Options', 'nosniff')
    resp.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
    resp.headers.setdefault('Permissions-Policy', 'geolocation=(self), camera=(), microphone=()')
    if request.url.path.startswith('/api/'):
        resp.headers.setdefault('Cache-Control', 'no-store')
    elif request.url.path.startswith(('/assets/', '/data/', '/fonts/')):
        resp.headers.setdefault('Cache-Control', 'public, max-age=604800')
    return resp


@app.get('/.well-known/assetlinks.json', include_in_schema=False)
def assetlinks():
    """Tells Android that the Play Store app may open this site full screen (Digital Asset Links)."""
    prints = []
    for raw in settings.android_cert_sha256.split(','):
        hexs = raw.replace(':', '').strip().upper()
        if len(hexs) == 64:
            prints.append(':'.join(hexs[i:i + 2] for i in range(0, 64, 2)))
    body = [{'relation': ['delegate_permission/common.handle_all_urls'],
             'target': {'namespace': 'android_app', 'package_name': settings.android_package,
                        'sha256_cert_fingerprints': prints}}] if prints else []
    return JSONResponse(body, headers={'Cache-Control': 'public, max-age=3600'})


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    if request.url.path.startswith('/api/') or exc.status_code != 404:
        detail = exc.detail
        body = detail if isinstance(detail, dict) else {'message': detail}
        return JSONResponse(body, status_code=exc.status_code)
    index = settings.web_dist / 'index.html'
    if index.exists():            # app routes such as /trips/3 are handled by the web app
        return FileResponse(index, headers={'Cache-Control': 'no-cache'})
    return JSONResponse({'message': 'Not found'}, status_code=404)


if settings.web_dist.exists():
    app.mount('/', StaticFiles(directory=settings.web_dist, html=True), name='web')
