from django.db import models

from apps.camps.models import CampType

from apps.visums.models import Category
from apps.visums.managers import SubCategoryManager

from scouts_auth.inuits.models import ArchiveableAbstractBaseModel
from scouts_auth.inuits.models.fields import RequiredCharField
from scouts_auth.inuits.models.mixins import (
    Describable,
    Explainable,
    Indexable,
    Linkable,
    Translatable,
)

# LOGGING
import logging
from scouts_auth.inuits.logging import InuitsLogger

logger: InuitsLogger = logging.getLogger(__name__)


class SubCategory(
    Describable,
    Explainable,
    Indexable,
    Linkable,
    Translatable,
    ArchiveableAbstractBaseModel,
):
    objects = SubCategoryManager()

    category = models.ForeignKey(
        Category,
        related_name="sub_categories",
        on_delete=models.CASCADE,
        verbose_name="categorie",
    )
    name = RequiredCharField("naam", max_length=128)
    camp_types = models.ManyToManyField(CampType, verbose_name="kamptypes")

    class Meta:
        verbose_name = "subcategorie"
        verbose_name_plural = "subcategorieën"
        ordering = ["name"]
        unique_together = ("name", "category")

    def natural_key(self):
        logger.trace("NATURAL KEY CALLED SubCategory")
        return (self.name, self.category)

    def __str__(self):
        return self.label if self.has_label() else self.name

    def to_simple_str(self):
        return "{} ({})".format(self.name, self.id)
