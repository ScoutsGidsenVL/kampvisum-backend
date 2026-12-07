from django.contrib import admin, messages
from django.contrib.admin.utils import unquote
from django.contrib.admin.widgets import AdminTextInputWidget
from django.core.exceptions import ValidationError

from apps.camps.services import CampYearService
from apps.deadlines.models import Deadline, LinkedDeadline
from apps.visums.models import Category, Check, LinkedCategory, LinkedCheck, LinkedSubCategory, SubCategory

from scouts_auth.scouts.services import ScoutsPermissionService


class ContentAdminSite(admin.AdminSite):
    """
    Django admin site for managing camp visum content (categories, sub-categories,
    checks, deadlines, ...) and organisational reference data.

    Access is restricted to users in the role_content_admin Django group, which is
    assigned at login to the same groupadmin groups as role_administrator (see
    KNOWN_ADMIN_GROUPS, ScoutsUser.has_role_administrator() and
    ScoutsPermissionService.update_user_authorizations()). It carries its own set of
    change permissions in roles.yaml, which is why it is a distinct Django group from
    role_administrator. is_staff is deliberately not used here, since it is set to True
    for every OIDC user.
    """

    site_header = "Kampvisum beheer"
    site_title = "Kampvisum beheer"
    index_title = "Inhoud beheren"
    login_template = "content_admin/login.html"

    def has_permission(self, request) -> bool:
        user = request.user
        return bool(
            user
            and user.is_active
            and user.groups.filter(name=ScoutsPermissionService.CONTENT_ADMIN).exists()
        )


content_admin_site = ContentAdminSite(name="content_admin")


class DefaultFalseBooleanFilter(admin.SimpleListFilter):
    """
    A boolean field filter that, when unselected, filters to False rather than
    showing everything, with the default choice honestly labelled instead of
    Django's generic "All" ("Alles" is still offered as an explicit choice).

    Subclass and set title, parameter_name (must match the model field name),
    default_label (shown for the unselected/False state) and true_label (shown for
    the True state).
    """

    default_label = "Nee"
    true_label = "Ja"

    def lookups(self, request, model_admin):
        return (
            ("true", self.true_label),
            ("all", "Alles"),
        )

    def queryset(self, request, queryset):
        value = self.value()
        if value == "all":
            return queryset
        if value == "true":
            return queryset.filter(**{self.parameter_name: True})
        return queryset.filter(**{self.parameter_name: False})

    def choices(self, changelist):
        yield {
            "selected": self.value() is None,
            "query_string": changelist.get_query_string(remove=[self.parameter_name]),
            "display": self.default_label,
        }
        for lookup, title in self.lookup_choices:
            yield {
                "selected": self.value() == str(lookup),
                "query_string": changelist.get_query_string({self.parameter_name: lookup}),
                "display": title,
            }


class SingleLineTextFieldsMixin:
    """
    Renders the named TextField-backed fields as a single-line text input instead of
    Django's default multi-line textarea. The fields stay TextField at the model and
    database level (no migration, no length limit added), only the admin widget
    changes.
    """

    single_line_fields = ()

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if db_field.name in self.single_line_fields:
            kwargs["widget"] = AdminTextInputWidget
        return super().formfield_for_dbfield(db_field, request, **kwargs)


NOT_SHOWN = "Wordt momenteel niet getoond in het kampvisum."


class HelpTextsMixin:
    """Help texts in the admin form only, so the models and their migrations stay unchanged."""

    help_texts = {}

    def get_form(self, request, obj=None, **kwargs):
        return super().get_form(request, obj, help_texts=self.help_texts, **kwargs)

    def get_formset(self, request, obj=None, **kwargs):
        return super().get_formset(request, obj, help_texts=self.help_texts, **kwargs)


class CurrentCampYearFilter(admin.RelatedFieldListFilter):
    """
    Behaves exactly like Django's own RelatedFieldListFilter for a camp-year FK (or
    FK-chain, via CampYearScopedAdminMixin.camp_year_lookup), except the default,
    unselected choice is labelled with the actual current camp year instead of
    Django's generic "All". The unselected state does not show every year, only the
    current one (see CampYearScopedAdminMixin.get_queryset), so calling it "All"
    would be misleading.
    """

    def choices(self, changelist):
        current_year = CampYearService().get_current_camp_year()
        label = f"Huidig ({current_year.year})" if current_year else "Huidig"

        yield {
            "selected": self.lookup_val is None and not self.lookup_val_isnull,
            "query_string": changelist.get_query_string(remove=[self.lookup_kwarg, self.lookup_kwarg_isnull]),
            "display": label,
        }
        for pk_val, val in self.lookup_choices:
            yield {
                "selected": self.lookup_val == str(pk_val),
                "query_string": changelist.get_query_string(
                    {self.lookup_kwarg: pk_val}, [self.lookup_kwarg_isnull]
                ),
                "display": val,
            }
        if self.include_empty_choice:
            yield {
                "selected": bool(self.lookup_val_isnull),
                "query_string": changelist.get_query_string(
                    {self.lookup_kwarg_isnull: "True"}, [self.lookup_kwarg]
                ),
                "display": self.empty_value_display,
            }


class CampYearScopedAdminMixin:
    """
    Defaults a changelist to the current camp year, so a content admin does not have
    to scroll through every historical year. Also injects CurrentCampYearFilter for
    camp_year_lookup (a plain field name or FK-chain, e.g. "category__camp_year"), so
    an older year can still be picked explicitly, with the default choice honestly
    labelled instead of "All". A subclass adds its own filters via
    extra_list_filter, not list_filter (see the list_filter property below).
    """

    camp_year_lookup = "camp_year"
    extra_list_filter = ()

    @property
    def list_filter(self):
        # A property, not a plain attribute: ModelAdmin.lookup_allowed() (the check
        # that guards against arbitrary querystring lookups) reads self.list_filter
        # directly, not the overridable get_list_filter(request). Injecting the camp
        # year filter only through get_list_filter() left it "not allowed", causing a
        # 400 on every camp-year filter click for SubCategory and Check (their
        # camp_year_lookup is a multi-level FK chain, so the mismatch showed up
        # there; Category's single-level chain happened not to have been tried yet).
        return [(self.camp_year_lookup, CurrentCampYearFilter), *self.extra_list_filter]

    def get_queryset(self, request):
        queryset = super().get_queryset(request)

        filter_param = f"{self.camp_year_lookup}__id__exact"
        if filter_param in request.GET:
            return queryset

        current_year = CampYearService().get_current_camp_year()
        if current_year is None:
            return queryset

        return queryset.filter(**{self.camp_year_lookup: current_year})

    def get_object(self, request, object_id, from_field=None):
        # The current-year default in get_queryset() must only narrow the
        # changelist, not object lookups: a direct link to a specific object (an
        # older year reached via the sidebar filter, or simply any object while the
        # current year has nothing yet) must still resolve. Bypasses this mixin's
        # get_queryset() by going through ModelAdmin's own directly.
        queryset = admin.ModelAdmin.get_queryset(self, request)
        model = queryset.model
        field = model._meta.pk if from_field is None else model._meta.get_field(from_field)
        try:
            object_id = field.to_python(object_id)
            return queryset.get(**{field.name: object_id})
        except (model.DoesNotExist, ValidationError, ValueError):
            return None


# The visums that show a template item: those with a link to it that is not archived (the serializers
# skip an archived link). Linked deadlines cannot be archived.
VISUMS_SHOWING = {
    Category: lambda obj: LinkedCategory.objects.filter(parent=obj, is_archived=False).values("category_set__visum"),
    SubCategory: lambda obj: LinkedSubCategory.objects.filter(parent=obj, is_archived=False).values(
        "category__category_set__visum"
    ),
    Check: lambda obj: LinkedCheck.objects.filter(parent=obj, is_archived=False).values(
        "sub_category__category__category_set__visum"
    ),
    Deadline: lambda obj: LinkedDeadline.objects.filter(parent=obj).values("visum"),
}


def count_visums_showing(obj) -> int:
    return VISUMS_SHOWING[type(obj)](obj).distinct().count()


class CampYearLockMixin:
    """
    Makes the content of a past camp year read-only, except for a superuser: visums read
    their texts from the template, so an edit shows up at once in every visum of that year.
    The structural_fields are also read-only, for everyone, once the year has visums: an
    existing visum stores its checks and their state, so a change there would leave it
    inconsistent.
    camp_year_lookup leads from the object to its camp year; an inline receives its parent.
    """

    camp_year_lookup = "camp_year"
    structural_fields = ()

    def get_camp_year(self, obj):
        camp_year = obj
        for attribute in self.camp_year_lookup.split("__"):
            camp_year = getattr(camp_year, attribute)
        return camp_year

    def is_year_locked(self, request, obj) -> bool:
        if request.user.is_superuser:
            return False
        return CampYearService().is_past(self.get_camp_year(obj))

    def is_structure_locked(self, obj) -> bool:
        return obj is not None and CampYearService().has_visums(self.get_camp_year(obj))

    def get_readonly_fields(self, request, obj=None):
        readonly_fields = super().get_readonly_fields(request, obj)
        if self.is_structure_locked(obj):
            return (*readonly_fields, *self.structural_fields)
        return readonly_fields

    def includes_locked_year(self, request, queryset) -> bool:
        current_year = CampYearService().get_current_camp_year()
        if request.user.is_superuser or current_year is None:
            return False
        return queryset.filter(**{f"{self.camp_year_lookup}__year__lt": current_year.year}).exists()

    def has_change_permission(self, request, obj=None) -> bool:
        if obj is not None and self.is_year_locked(request, obj):
            return False
        return super().has_change_permission(request, obj)

    def change_view(self, request, object_id, form_url="", extra_context=None):
        obj = self.get_object(request, unquote(object_id))
        if request.method == "GET" and obj is not None and CampYearService().is_past(self.get_camp_year(obj)):
            if request.user.is_superuser:
                message = (
                    "Dit kampjaar is afgesloten. Als superuser kun je het toch wijzigen; een wijziging is meteen"
                    " zichtbaar in de visums van dat jaar."
                )
            else:
                message = "Dit kampjaar is afgesloten en kan niet meer gewijzigd worden."
            self.message_user(request, message, level=messages.WARNING)
        elif request.method == "GET" and self.is_structure_locked(obj):
            self.message_user(
                request,
                "Dit kampjaar heeft al visums, dus de opbouw ligt vast: kamptypes, verplicht en deadline-items."
                " Teksten en volgorde kun je nog aanpassen.",
                level=messages.WARNING,
            )
        return super().change_view(request, object_id, form_url, extra_context)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if not change:
            return
        visum_count = count_visums_showing(obj)
        if visum_count:
            visums = "visum" if visum_count == 1 else "visums"
            self.message_user(
                request,
                f"Deze wijziging is meteen zichtbaar in {visum_count} {visums} van {self.get_camp_year(obj).year}.",
            )
