from django.utils.text import slugify

from apps.camps.models import CampYear
from apps.visums.models import SubCategory, Check


class TemplateNameService:
    """
    Names a sub-category or check that staff add in the admin. The name is unique within the
    camp year, not only within its parent: a check finds the check it is linked to by name
    (Check.linked_to, LinkedCheckManager).
    """

    CAMP_YEAR_LOOKUPS = {
        SubCategory: "category__camp_year",
        Check: "sub_category__category__camp_year",
    }

    def generate_name(self, model, label: str, camp_year: CampYear) -> str:
        max_length = model._meta.get_field("name").max_length
        base = "custom_" + slugify(label).replace("-", "_")
        taken = set(model.objects.filter(**{self.CAMP_YEAR_LOOKUPS[model]: camp_year}).values_list("name", flat=True))

        name = base[:max_length]
        counter = 1
        while name in taken:
            counter += 1
            suffix = f"_{counter}"
            name = base[: max_length - len(suffix)] + suffix
        return name
