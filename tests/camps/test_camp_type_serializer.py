import pytest
from django.core.management import call_command

from apps.camps.serializers import CampTypeSerializer


@pytest.fixture
def camp_types(db):
    call_command("loaddata", "camp_types", verbosity=0)


def test_existing_camp_type_is_accepted(camp_types):
    serializer = CampTypeSerializer(data=[{"camp_type": "buitenlands_kamp"}], many=True)

    assert serializer.is_valid(), serializer.errors


def test_unknown_camp_type_is_rejected(camp_types):
    serializer = CampTypeSerializer(data=[{"camp_type": "maankamp"}], many=True)

    assert not serializer.is_valid()
