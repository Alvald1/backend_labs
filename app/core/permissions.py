from app.models.user import User

ROLE_PERMISSIONS = {
    "user": frozenset(),
    "admin": frozenset({"manage_roles", "access_others", "manage_categories"}),
}


def has_permission(user: User, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(user.role, ())
