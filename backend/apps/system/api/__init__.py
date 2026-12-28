from apps.system.api.auth import auth_router
from apps.system.api.governance import governance_router
from apps.system.api.org import org_router
from apps.system.api.rbac import rbac_router

system_routers = (
    auth_router,
    org_router,
    rbac_router,
    governance_router,
)

__all__ = ["system_routers"]
