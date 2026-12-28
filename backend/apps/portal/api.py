from __future__ import annotations

from django_bolt import Router

from apps.portal.api_academics_roles import academics_roles_router
from apps.portal.api_admin_ops import admin_ops_router
from apps.portal.api_auth_workflows import auth_workflows_router
from apps.portal.api_student import student_router

portal_router = Router(prefix="/api", tags=["portal"])
portal_router.include_router(auth_workflows_router)
portal_router.include_router(student_router)
portal_router.include_router(academics_roles_router)
portal_router.include_router(admin_ops_router)
