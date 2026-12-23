import django_filters

from .models import FailureType, Wafer


class WaferFilter(django_filters.FilterSet):
    failure_type = django_filters.ChoiceFilter(choices=FailureType.choices)
    lot = django_filters.NumberFilter(field_name="lot_id")
    lot_name = django_filters.CharFilter(field_name="lot__lot_name")
    yield_min = django_filters.NumberFilter(field_name="yield_rate", lookup_expr="gte")
    yield_max = django_filters.NumberFilter(field_name="yield_rate", lookup_expr="lte")
    split = django_filters.CharFilter()

    class Meta:
        model = Wafer
        fields = ["failure_type", "lot", "lot_name", "yield_min", "yield_max", "split"]
