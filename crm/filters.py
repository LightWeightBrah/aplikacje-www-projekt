import django_filters
from django.utils import timezone

from .models import Lead
from .services import ACTIVE_STATUSES


class LeadFilter(django_filters.FilterSet):
    """Filtry listy leadów. `pool=true` = tylko leady w puli (bez opiekuna)."""

    pool = django_filters.BooleanFilter(
        field_name="owner",
        lookup_expr="isnull",
        help_text="true = tylko leady w puli (bez opiekuna), false = tylko przypisane",
    )

    overdue = django_filters.BooleanFilter(
        method="filter_overdue",
        help_text="true = zaległe: aktywny lead, którego termin kontaktu już minął",
    )

    # filtry zakresowe (od–do): termin kontaktu, data dodania i liczba prób, np.
    # /api/leads/?next_contact_from=2026-12-01T00:00&next_contact_to=2026-12-01T23:59&attempts_min=1
    next_contact_from = django_filters.IsoDateTimeFilter(field_name="next_contact_at", lookup_expr="gte",
                                                         help_text="termin kontaktu od (włącznie)")
    next_contact_to = django_filters.IsoDateTimeFilter(field_name="next_contact_at", lookup_expr="lte",
                                                       help_text="termin kontaktu do (włącznie)")
    created_from = django_filters.IsoDateTimeFilter(field_name="created_at", lookup_expr="gte", help_text="dodany od")
    created_to = django_filters.IsoDateTimeFilter(field_name="created_at", lookup_expr="lte", help_text="dodany do")
    attempts_min = django_filters.NumberFilter(field_name="attempts_count", lookup_expr="gte", help_text="co najmniej tyle prób")
    attempts_max = django_filters.NumberFilter(field_name="attempts_count", lookup_expr="lte", help_text="najwyżej tyle prób")

    def filter_overdue(self, queryset, name, value):
        late = {"status__in": ACTIVE_STATUSES, "next_contact_at__lt": timezone.now()}
        if value:
            return queryset.filter(**late)
        return queryset.exclude(**late)

    class Meta:
        model = Lead
        fields = ["status", "owner", "batch", "product", "pool", "overdue", "next_contact_from", "next_contact_to",
                  "created_from", "created_to", "attempts_min", "attempts_max"]
