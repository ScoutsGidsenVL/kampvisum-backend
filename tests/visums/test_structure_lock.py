import pytest
from django.test import RequestFactory

from apps.camps.services import CampYearService
from apps.visums.admin import ADDABLE_CHECK_TYPES, CheckAdmin
from apps.visums.models import CampVisum, Check, CheckType, SubCategory
from apps.visums.services import TemplateNameService

from scouts_auth.groupadmin.models import ScoutsUser
from scouts_kampvisum_api.admin import content_admin_site, count_visums_showing

from tests.conftest import add_check
from tests.visums.test_visum_count import create_visum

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
    assert template_year.camp_year in CampYearService().get_open_camp_years()


@pytest.mark.django_db
def test_a_real_visum_locks_the_year(template_year, settings):
    settings.KNOWN_TEST_GROUPS = [TEST_GROUP]
    add_visum(template_year, "X1234G")

    assert CampYearService().has_visums(template_year.camp_year)
    assert template_year.camp_year not in CampYearService().get_open_camp_years()


@pytest.mark.django_db
def test_a_past_year_is_not_open(template_year, past_camp_year):
    assert past_camp_year not in CampYearService().get_open_camp_years()


@pytest.mark.django_db
def test_structural_fields_are_read_only_once_the_year_has_visums(template_year, request_as_superuser):
    check_admin = CheckAdmin(Check, content_admin_site)
    structural = {"camp_types", "is_required_for_validation"}

    assert not structural & set(check_admin.get_readonly_fields(request_as_superuser, template_year.check))

    add_visum(template_year, "X1234G")

    assert structural <= set(check_admin.get_readonly_fields(request_as_superuser, template_year.check))


@pytest.mark.django_db
def test_adding_is_refused_once_every_year_has_visums(template_year, request_as_superuser):
    check_admin = CheckAdmin(Check, content_admin_site)
    assert check_admin.has_add_permission(request_as_superuser)

    add_visum(template_year, "X1234G")

    assert not check_admin.has_add_permission(request_as_superuser)


@pytest.mark.django_db
def test_generated_name_is_unique_within_the_camp_year(template_year):
    other_sub_category = SubCategory.objects.create(name="other", category=template_year.category)
    add_check(other_sub_category, "custom_ehbo_koffer_mee", [template_year.camp_type])

    name = TemplateNameService().generate_name(Check, "EHBO-koffer mee?", template_year.camp_year)

    assert name == "custom_ehbo_koffer_mee_2"


@pytest.mark.django_db
def test_generated_name_fits_the_field(template_year):
    label = "Een heel lange vraag " * 10
    add_check(
        template_year.sub_category, TemplateNameService().generate_name(Check, label, template_year.camp_year), []
    )

    name = TemplateNameService().generate_name(Check, label, template_year.camp_year)

    assert len(name) == 64
    assert name.endswith("_2")


@pytest.mark.django_db
@pytest.mark.parametrize("check_type", ADDABLE_CHECK_TYPES)
def test_an_added_check_reaches_a_new_visum(template_year, request_as_superuser, check_type):
    check = Check(
        sub_category=template_year.sub_category,
        check_type=CheckType.objects.get(check_type=check_type),
        label="Nieuwe vraag",
    )
    CheckAdmin(Check, content_admin_site).save_model(request_as_superuser, check, form=None, change=False)
    check.camp_types.set([template_year.camp_type])

    create_visum(template_year, "Basiskamp", "basis")

    assert check.name == "custom_nieuwe_vraag"
    assert count_visums_showing(check) == 1
