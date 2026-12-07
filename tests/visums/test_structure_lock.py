import pytest
from django.test import RequestFactory

from apps.camps.services import CampYearService
from apps.visums.admin import CheckAdmin
from apps.visums.models import CampVisum, Check

from scouts_auth.groupadmin.models import ScoutsUser
from scouts_kampvisum_api.admin import content_admin_site

TEST_GROUP = "X9002G"


@pytest.fixture
def request_as_superuser(db):
    request = RequestFactory().get("/")
    request.user = ScoutsUser.objects.create_superuser(
        username="beheerder", email="beheerder@example.invalid", password=None
    )
    return request


def add_visum(template_year, group: str) -> CampVisum:
    return CampVisum.objects.create(year=template_year.camp_year, name="Kamp", group=group, group_name="Groep")


@pytest.mark.django_db
def test_a_test_visum_does_not_lock_the_year(template_year, settings):
    settings.KNOWN_TEST_GROUPS = [TEST_GROUP]
    add_visum(template_year, TEST_GROUP)

    assert not CampYearService().has_visums(template_year.camp_year)


@pytest.mark.django_db
def test_a_real_visum_locks_the_year(template_year, settings):
    settings.KNOWN_TEST_GROUPS = [TEST_GROUP]
    add_visum(template_year, "X1234G")

    assert CampYearService().has_visums(template_year.camp_year)


@pytest.mark.django_db
def test_structural_fields_are_read_only_once_the_year_has_visums(template_year, request_as_superuser):
    check_admin = CheckAdmin(Check, content_admin_site)
    structural = {"camp_types", "is_required_for_validation"}

    assert not structural & set(check_admin.get_readonly_fields(request_as_superuser, template_year.check))

    add_visum(template_year, "X1234G")

    assert structural <= set(check_admin.get_readonly_fields(request_as_superuser, template_year.check))
