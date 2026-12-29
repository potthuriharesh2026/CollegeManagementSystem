from __future__ import annotations

import msgspec
import redis
from asgiref.sync import sync_to_async
from django.conf import settings
from django_bolt import BoltAPI, Router
from django_bolt.auth import AllowAny
from django_bolt.health import add_health_check, register_health_checks
from django_bolt.openapi import OpenAPIConfig

from apps.academic.api import academic_router
from apps.accreditation.api import accred_router
from apps.admission.api import admission_router
from apps.alumni.api import alumni_router
from apps.campus_ops.api import campus_ops_router
from apps.communication.api import comm_router
from apps.core.errors import api_error_formatter
from apps.core.logging import RequestContextMiddleware
from apps.core.openapi_enrich import install_openapi_enrichment
from apps.examination.api import exam_router
from apps.finance.api import finance_router
from apps.graduation.api import grad_router
from apps.hr.api import hr_router
from apps.placement.api import placement_router
from apps.portal.api import portal_router
from apps.research.api import research_router
from apps.student_dev.api import sdev_router
from apps.system.api import system_routers
from apps.teaching.api import tl_router


class ApiMetaOut(msgspec.Struct):
    """Metadata payload for the versioned API root."""

    service: str
    version: str
    status: str


class ApiRootOut(msgspec.Struct):
    """Service discovery payload for the root endpoint."""

    service: str
    version: str
    status: str
    docs_url: str
    health_url: str
    meta_url: str


def _ping_redis_sync() -> tuple[bool, str]:
    client = redis.Redis.from_url(
        settings.REDIS_URL, socket_connect_timeout=1.5, socket_timeout=1.5
    )
    try:
        pong = client.ping()
        return (True, "Redis connection OK") if pong else (False, "Redis ping returned falsy")
    except Exception as exc:
        return False, f"Redis error: {exc!s}"
    finally:
        client.close()


async def check_redis() -> tuple[bool, str]:
    """Verify Redis connectivity for readiness checks."""
    return await sync_to_async(_ping_redis_sync)()


add_health_check(check_redis)

install_openapi_enrichment()

api = BoltAPI(
    openapi_config=OpenAPIConfig(
        title="College Management System Administration API",
        version="1.0.0",
        description=(
            "End-to-end Administration Backend (Modules A-O) built with Django and django-bolt."
        ),
        path="/docs",
    ),
    error_formatter=api_error_formatter,
    middleware=[RequestContextMiddleware],
)

register_health_checks(api)


@api.get("/api/status", guards=[AllowAny()], tags=["platform"])
async def api_root() -> ApiRootOut:
    """Return service status and discovery URLs."""
    return ApiRootOut(
        service="cmbackend",
        version="1.0.0",
        status="ok",
        docs_url="/docs",
        health_url="/health",
        meta_url="/api/v1/meta",
    )


v1_router = Router(prefix="/api/v1", tags=["platform"])


@v1_router.get("/meta", guards=[AllowAny()])
async def api_meta() -> ApiMetaOut:
    """Return platform service metadata."""
    return ApiMetaOut(
        service="cmbackend",
        version="1.0.0",
        status="ok",
    )


# Load Phase 1-4 Administration extension routes onto domain routers BEFORE include_router().
import apps.academic.extensions  # noqa: E402, F401
import apps.accreditation.extensions  # noqa: E402, F401
import apps.admission.extensions  # noqa: E402, F401
import apps.alumni.extensions  # noqa: E402, F401
import apps.campus_ops.extensions  # noqa: E402, F401
import apps.examination.extensions  # noqa: E402, F401
import apps.finance.extensions  # noqa: E402, F401
import apps.graduation.extensions  # noqa: E402, F401
import apps.hr.extensions  # noqa: E402, F401
import apps.placement.extensions  # noqa: E402, F401
import apps.research.extensions  # noqa: E402, F401
import apps.teaching.extensions  # noqa: E402, F401
from apps.system.extensions import system_ext_router  # noqa: E402

api.include_router(v1_router)
for router in system_routers:
    api.include_router(router)
api.include_router(system_ext_router)
api.include_router(comm_router)
api.include_router(academic_router)
api.include_router(hr_router)
api.include_router(finance_router)
api.include_router(admission_router)
api.include_router(tl_router)
api.include_router(exam_router)
api.include_router(campus_ops_router)
api.include_router(sdev_router)
api.include_router(placement_router)
api.include_router(research_router)
api.include_router(grad_router)
api.include_router(alumni_router)
api.include_router(accred_router)
api.include_router(portal_router)

# Server-rendered Django template web UI routers (middleware scoped ONLY to web routes).
from apps.web.pages.auth import auth_web_router  # noqa: E402
from apps.web.pages.faculty_hod import faculty_web_router, hod_web_router  # noqa: E402
from apps.web.pages.roles import other_roles_web_router  # noqa: E402
from apps.web.pages.student import student_web_router  # noqa: E402

api.include_router(auth_web_router)
api.include_router(student_web_router)
api.include_router(faculty_web_router)
api.include_router(hod_web_router)
api.include_router(other_roles_web_router)
