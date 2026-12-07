from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db import models

from apps.visums.models import Category, SubCategory, Check
from apps.visums.services import TemplateArchiveService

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
    CampYearLockMixin,
    ArchiveActionsMixin,
    admin.ModelAdmin,
):
    camp_year_lookup = "category__camp_year"
    single_line_fields = ("label", "description")
    structural_fields = ("camp_types",)
    formfield_overrides = CHECKBOXES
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
    fields = ("name", "category", "label", "description", "explanation", "link", "camp_types", "index")
    readonly_fields = ("name", "category")

    def has_add_permission(self, request) -> bool:
        return False


@admin.register(Check, site=content_admin_site)
class CheckAdmin(
    HelpTextsMixin,
    SingleLineTextFieldsMixin,
    CampYearScopedAdminMixin,
    CampYearLockMixin,
    ArchiveActionsMixin,
    admin.ModelAdmin,
):
    camp_year_lookup = "sub_category__category__camp_year"
    single_line_fields = ("label",)
    structural_fields = ("camp_types", "is_required_for_validation")
    formfield_overrides = CHECKBOXES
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

    def has_add_permission(self, request) -> bool:
        return False
