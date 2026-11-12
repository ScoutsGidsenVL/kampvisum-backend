import pytest

from apps.camps.models import CampType
from apps.visums.models import CampVisum, LinkedCheck
from apps.visums.services import LinkedCategorySetService

from scouts_kampvisum_api.admin import count_visums_showing

from tests.visums.test_linking import REQUEST


def create_visum(template_year, name: str, camp_type: str) -> CampVisum:
    visum = CampVisum.objects.create(year=template_year.camp_year, name=name, group="X1234G", group_name="Groep")
    visum.camp_types.set([CampType.objects.get(camp_type=camp_type)])
    LinkedCategorySetService().create_linked_category_set(request=REQUEST, visum=visum)
    return visum


@pytest.mark.django_db
def test_count_skips_a_visum_of_another_camp_type(template_year):
    create_visum(template_year, "Basiskamp", "basis")
    create_visum(template_year, "Scoutskamp", "scouts")

    assert count_visums_showing(template_year.check) == 1
    assert count_visums_showing(template_year.sub_category) == 1
    assert count_visums_showing(template_year.category) == 1


@pytest.mark.django_db
def test_count_skips_an_archived_link(template_year):
    create_visum(template_year, "Basiskamp", "basis")
    LinkedCheck.objects.filter(parent=template_year.check).update(is_archived=True)

    assert count_visums_showing(template_year.check) == 0
