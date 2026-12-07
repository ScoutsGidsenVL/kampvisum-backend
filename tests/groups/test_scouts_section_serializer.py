from types import SimpleNamespace

import pytest

from apps.groups.models import ScoutsSection
from apps.groups.serializers import ScoutsSectionSerializer


@pytest.fixture
def request_for_group():
    user = SimpleNamespace(
        username="leiding",
        get_scouts_group=lambda group_number, raise_error=False: SimpleNamespace(number=group_number),
    )
    return SimpleNamespace(user=user)


@pytest.mark.django_db
def test_existing_section_can_be_added_again(request_for_group):
    ScoutsSection.objects.create(group="X1234G", name="kapoenen", gender="I", age_group=6)

    serializer = ScoutsSectionSerializer(
        data={"group_group_admin_id": "X1234G", "name": {"name": "kapoenen", "gender": "I", "age_group": 6}},
        context={"request": request_for_group},
    )

    assert serializer.is_valid(), serializer.errors
