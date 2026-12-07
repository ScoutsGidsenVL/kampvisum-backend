import pytest

from apps.participants.models import InuitsParticipant
from apps.participants.serializers import VisumParticipantSerializer


MEMBER = {
    "first_name": "Rene",
    "last_name": "Keppens",
    "birth_date": "2004-01-30",
    "email": "rene@example.org",
    "group_admin_id": "GA123",
    "group_group_admin_id": "X1234G",
    "is_member": True,
}


@pytest.mark.django_db
def test_stored_member_can_be_added_again():
    InuitsParticipant.objects.create(
        first_name="Rene",
        last_name="Keppens",
        birth_date="2004-01-30",
        email="rene@example.org",
        group_admin_id="GA123",
        group_number="X1234G",
        is_member=True,
    )

    serializer = VisumParticipantSerializer(data={"participant": MEMBER})

    assert serializer.is_valid(), serializer.errors
