from functools import reduce

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db import models

from apps.camps.services import CampYearService
from apps.visums.models import Category, CheckType, SubCategory, Check
from apps.visums.services import TemplateArchiveService, TemplateNameService

from scouts_kampvisum_api.admin import (
    content_admin_site,
    CampYearLockMixin,
    CampYearScopedAdminMixin,
    DefaultFalseBooleanFilter,
    HelpTextsMixin,
    NOT_SHOWN,
    SingleLineTextFieldsMixin,
)

LOCKED_YEAR_MESSAGE = "Niets gewijzigd: een geselecteerd item hoort bij een afgesloten kampjaar."

# The check types staff may add: the others depend on validators, change handlers or other checks.
ADDABLE_CHECK_TYPES = ("SimpleCheck", "CommentCheck", "NumberCheck", "FileUploadCheck")

CAMP_TYPES_HELP_TEXT = "Enkel visums van deze kamptypes tonen dit. Zonder kamptype verschijnt het nergens."
INDEX_HELP_TEXT = "Volgorde op de pagina: een lager getal komt eerst."
CHECKBOXES = {models.ManyToManyField: {"widget": forms.CheckboxSelectMultiple}}


class ArchivedFilter(DefaultFalseBooleanFilter):
    title = "archief"
    parameter_name = "is_archived"
    default_label = "Niet gearchiveerd"
    true_label = "Enkel gearchiveerd"


class ArchiveActionsMixin:
    actions = ["archive_selected", "restore_selected"]

    @admin.action(description="Archiveer")
    def archive_selected(self, request, queryset):
        if self.includes_locked_year(request, queryset):
            self.message_user(request, LOCKED_YEAR_MESSAGE, level=messages.ERROR)
            return
        try:
            TemplateArchiveService().archive(queryset, request.user)
        except ValidationError as error:
            self.message_user(request, " ".join(error.messages), level=messages.ERROR)

    @admin.action(description="Herstel")
    def restore_selected(self, request, queryset):
        if self.includes_locked_year(request, queryset):
            self.message_user(request, LOCKED_YEAR_MESSAGE, level=messages.ERROR)
            return
        TemplateArchiveService().restore(queryset)


class AddToOpenYearMixin:
    """
    Lets staff add an item to a camp year that has no visums yet; the parent choices hold only
    those years. The technical name is generated from the label.
    """

    add_fields = ()
    formfield_overrides = CHECKBOXES

    def has_add_permission(self, request) -> bool:
        return super().has_add_permission(request) and CampYearService().get_open_camp_years().exists()

    def get_fields(self, request, obj=None):
        return self.add_fields if obj is None else super().get_fields(request, obj)

    def get_readonly_fields(self, request, obj=None):
        return () if obj is None else super().get_readonly_fields(request, obj)

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        if obj is None:
            form.base_fields["label"].required = True
            form.base_fields["camp_types"].required = True
        return form

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        parent_field, parent_camp_year_lookup = self.camp_year_lookup.split("__", 1)
        if db_field.name == parent_field:
            kwargs["queryset"] = db_field.related_model.objects.filter(
                is_archived=False, **{f"{parent_camp_year_lookup}__in": CampYearService().get_open_camp_years()}
            ).select_related(parent_camp_year_lookup)
            formfield = super().formfield_for_foreignkey(db_field, request, **kwargs)
            formfield.label_from_instance = lambda parent: (
                f"{parent} ({reduce(getattr, parent_camp_year_lookup.split('__'), parent).year})"
            )
            return formfield
        elif db_field.name == "check_type":
            kwargs["queryset"] = CheckType.objects.filter(check_type__in=ADDABLE_CHECK_TYPES)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.name = TemplateNameService().generate_name(type(obj), obj.label, self.get_camp_year(obj))
        super().save_model(request, obj, form, change)


@admin.register(Category, site=content_admin_site)
class CategoryAdmin(
    HelpTextsMixin,
    SingleLineTextFieldsMixin,
    CampYearScopedAdminMixin,
    CampYearLockMixin,
    ArchiveActionsMixin,
    admin.ModelAdmin,
):
    camp_year_lookup = "camp_year"
    single_line_fields = ("label", "description")
    structural_fields = ("camp_types",)
    formfield_overrides = CHECKBOXES
    help_texts = {
        "label": "Titel van de categorie, in het menu en bovenaan de pagina.",
        "description": "Tekst in de infobalk van de categoriepagina.",
        "explanation": NOT_SHOWN,
        "camp_types": CAMP_TYPES_HELP_TEXT,
    }

    list_display = ("label", "name", "camp_year", "is_archived")
    extra_list_filter = (ArchivedFilter,)
    search_fields = ("label", "name")
    fields = ("name", "camp_year", "label", "description", "explanation", "camp_types")
    readonly_fields = ("name", "camp_year")

    def has_add_permission(self, request) -> bool:
        # Categories are created by cloning a camp year (CampYearCloneService), not by
        # hand.
        return False


@admin.register(SubCategory, site=content_admin_site)
class SubCategoryAdmin(
    HelpTextsMixin,
    SingleLineTextFieldsMixin,
    CampYearScopedAdminMixin,
    AddToOpenYearMixin,
    CampYearLockMixin,
    ArchiveActionsMixin,
    admin.ModelAdmin,
):
    camp_year_lookup = "category__camp_year"
    single_line_fields = ("label", "description")
    structural_fields = ("camp_types",)
    help_texts = {
        "label": "Titel van de subcategorie op de categoriepagina.",
        "description": NOT_SHOWN,
        "explanation": "Uitleg achter het info-icoon naast de titel.",
        "link": NOT_SHOWN,
        "camp_types": CAMP_TYPES_HELP_TEXT,
        "index": INDEX_HELP_TEXT,
    }

    list_display = ("label", "name", "category", "is_archived")
    extra_list_filter = (ArchivedFilter,)
    search_fields = ("label", "name")
    add_fields = ("category", "label", "explanation", "camp_types", "index")
    fields = ("name", "category", "label", "description", "explanation", "link", "camp_types", "index")
    readonly_fields = ("name", "category")


@admin.register(Check, site=content_admin_site)
class CheckAdmin(
    HelpTextsMixin,
    SingleLineTextFieldsMixin,
    CampYearScopedAdminMixin,
    AddToOpenYearMixin,
    CampYearLockMixin,
    ArchiveActionsMixin,
    admin.ModelAdmin,
):
    camp_year_lookup = "sub_category__category__camp_year"
    single_line_fields = ("label",)
    structural_fields = ("camp_types", "is_required_for_validation")
    help_texts = {
        "label": "De vraag zoals de groep ze ziet.",
        "explanation": "Uitleg achter het info-icoon bij de vraag.",
        "link": NOT_SHOWN,
        "is_required_for_validation": "Het visum is pas volledig als deze vraag beantwoord is.",
        "camp_types": CAMP_TYPES_HELP_TEXT,
        "index": INDEX_HELP_TEXT,
    }

    list_display = ("label", "name", "sub_category", "check_type", "is_archived")
    extra_list_filter = (ArchivedFilter,)
    search_fields = ("label", "name")
    add_fields = (
        "sub_category",
        "check_type",
        "label",
        "explanation",
        "is_required_for_validation",
        "camp_types",
        "index",
    )
    fields = (
        "name",
        "sub_category",
        "check_type",
        "label",
        "explanation",
        "link",
        "is_required_for_validation",
        "camp_types",
        "index",
    )
    readonly_fields = ("name", "sub_category", "check_type")
