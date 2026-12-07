import pytest
from django.forms import modelform_factory

from apps.deadlines.admin import DeadlineItemForm
from apps.deadlines.models import Deadline, DeadlineItem
from apps.deadlines.models.enums import DeadlineItemType

FormClass = modelform_factory(
    DeadlineItem, form=DeadlineItemForm, fields=("deadline", "item_sub_category", "item_check")
)


@pytest.fixture
def deadline(template_year):
    return Deadline.objects.create(name="deadline", camp_year=template_year.camp_year)


def bound_form(deadline, sub_category=None, check=None) -> DeadlineItemForm:
    return FormClass(
        data={
            "deadline": deadline.id,
            "item_sub_category": sub_category.id if sub_category else "",
            "item_check": check.id if check else "",
        }
    )


@pytest.mark.django_db
def test_type_follows_the_chosen_item(template_year, deadline):
    form = bound_form(deadline, check=template_year.check)

    assert form.is_valid(), form.errors
    assert form.save().deadline_item_type == DeadlineItemType.LINKED_CHECK


@pytest.mark.django_db
def test_both_items_are_refused(template_year, deadline):
    form = bound_form(deadline, sub_category=template_year.sub_category, check=template_year.check)

    assert not form.is_valid()


@pytest.mark.django_db
def test_a_duplicate_item_gets_the_dutch_message(template_year, deadline):
    bound_form(deadline, sub_category=template_year.sub_category).save()

    form = bound_form(deadline, sub_category=template_year.sub_category)

    assert not form.is_valid()
    assert "Deze deadline bevat deze subcategorie al." in form.non_field_errors()
