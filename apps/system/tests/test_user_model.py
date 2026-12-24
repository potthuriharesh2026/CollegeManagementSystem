from __future__ import annotations

import pytest
from django.db import IntegrityError

from apps.system.models import Institution, User


@pytest.mark.django_db
def test_custom_user_and_institution_constraints() -> None:
    inst = Institution.objects.create(
        code="MIT01",
        name="Model Institute of Technology",
        slug="mit-01",
        dpdp_dpo_email="dpo@mit01.edu.in",
    )

    user = User.objects.create_user(
        email="Admin@MIT01.edu.in",
        password="VeryStrongPassword!123",
        full_name="Institute Admin",
        institution=inst,
    )
    assert user.email == "admin@mit01.edu.in"
    assert user.username == "admin@mit01.edu.in"
    assert user.institution_id == inst.id
    assert user.check_password("VeryStrongPassword!123")

    admin = User.objects.create_superuser(
        email="root@platform.local",
        password="RootPassword!123",
    )
    assert admin.is_platform_admin is True
    assert admin.is_superuser is True
    assert admin.institution_id is None

    with pytest.raises(ValueError, match="Non-platform users must belong to an institution"):
        User.objects.create_user(email="orphan@test.edu", password="Password!123")

    with pytest.raises(IntegrityError):
        User.objects.create(email="dborphan@test.edu", full_name="Orphan", is_platform_admin=False)
