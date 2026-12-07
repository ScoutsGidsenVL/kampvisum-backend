from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError

from apps.deadlines.models import Deadline, DeadlineDate, DeadlineItem
from apps.deadlines.models.enums import DeadlineItemType
from apps.visums.models import Check, SubCategory

from scouts_kampvisum_api.admin import (
    content_admin_site,
    CampYearLockMixin,
    CampYearScopedAdminMixin,
    HelpTextsMixin,
    NOT_SHOWN,
    SingleLineTextFieldsMixin,
)


class DeadlineDateInline(HelpTextsMixin, CampYearLockMixin, admin.TabularInline):
    # TabularInline rather than StackedInline: a stacked inline shows a
    # "{verbose_name}: {str(instance)}" header per form, and DeadlineDate has no
    # meaningful __str__, giving a raw "DeadlineDate object (<uuid>)" label. A tabular
    # inline has no such header.
    model = DeadlineDate
    can_delete = False
    max_num = 1
    fields = ("date_day", "date_month", "date_year", "calculated_date")
    readonly_fields = ("calculated_date",)
    help_texts = {
        "date_year": "Leeg: de datum hoort bij het kampjaar. Ingevuld: een vaste datum, die bij klonen meeschuift.",
    }


class DeadlineItemForm(forms.ModelForm):
    def clean(self):
        """
        Derives the type from the chosen item. Validates the unique constraints here: Django skips a
        constraint whose condition reads a field that is not on the form, and item_flag is read-only.
        """
        cleaned_data = super().clean()
        item = self.instance
        item.deadline = cleaned_data.get("deadline")
        item.item_sub_category = cleaned_data.get("item_sub_category")
        item.item_check = cleaned_data.get("item_check")

        if item.item_flag_id:
            if item.item_sub_category or item.item_check:
                raise ValidationError("Een item met een vlag verwijst niet naar een subcategorie of vraag.")
        elif bool(item.item_sub_category) == bool(item.item_check):
            raise ValidationError("Kies een subcategorie of een vraag, niet allebei.")
        elif item.item_sub_category:
            item.deadline_item_type = DeadlineItemType.LINKED_SUB_CATEGORY
        else:
            item.deadline_item_type = DeadlineItemType.LINKED_CHECK

        item.validate_constraints()
        return cleaned_data


class DeadlineItemInline(CampYearLockMixin, admin.TabularInline):
    """What a group must have filled in by the deadline. Editable only while the year has no visums."""

    model = DeadlineItem
    form = DeadlineItemForm
    extra = 0
    fields = ("item_sub_category", "item_check", "item_flag", "index")
    readonly_fields = ("item_flag",)

    def is_editable(self, request, obj) -> bool:
        return obj is None or not (self.is_year_locked(request, obj) or self.is_structure_locked(obj))

    def has_add_permission(self, request, obj=None) -> bool:
        return self.is_editable(request, obj) and super().has_add_permission(request, obj)

    def has_change_permission(self, request, obj=None) -> bool:
        return self.is_editable(request, obj) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None) -> bool:
        return self.is_editable(request, obj) and super().has_delete_permission(request, obj)

    def get_formset(self, request, obj=None, **kwargs):
        formset = super().get_formset(request, obj, **kwargs)
        fields = formset.form.base_fields
        if obj is not None and "item_check" in fields:
            fields["item_sub_category"].queryset = SubCategory.objects.filter(
                category__camp_year=obj.camp_year, is_archived=False
            )
            fields["item_check"].queryset = Check.objects.filter(
                sub_category__category__camp_year=obj.camp_year, is_archived=False
            )
        return formset


@admin.register(Deadline, site=content_admin_site)
class DeadlineAdmin(
    HelpTextsMixin, SingleLineTextFieldsMixin, CampYearScopedAdminMixin, CampYearLockMixin, admin.ModelAdmin
):
    single_line_fields = ("label", "description")
    help_texts = {
        "label": "Titel van de deadline in het overzicht.",
        "description": "Tekst in het detailpaneel van de deadline.",
        "explanation": NOT_SHOWN,
    }

    list_display = ("label", "name", "camp_year")
    search_fields = ("label", "name")
    fields = ("name", "camp_year", "label", "description", "explanation")
    readonly_fields = ("name", "camp_year")
    inlines = [DeadlineDateInline, DeadlineItemInline]

    def has_add_permission(self, request) -> bool:
        # Deadlines are created by cloning a camp year (CampYearCloneService), not by
        # hand.
        return False

    def save_formset(self, request, form, formset, change):
        # Imported here: a module-level import of apps.deadlines.services creates an
        # import cycle via apps.visums.services back into apps.deadlines.services.
        from apps.deadlines.services import DeadlineService

        instances = formset.save(commit=False)

        for instance in instances:
            if isinstance(instance, DeadlineDate):
                instance.calculated_date = DeadlineService().get_calculated_date(
                    day=instance.date_day,
                    month=instance.date_month,
                    year=instance.date_year,
                )
            instance.save()

        for instance in formset.deleted_objects:
            instance.delete()

        formset.save_m2m()
