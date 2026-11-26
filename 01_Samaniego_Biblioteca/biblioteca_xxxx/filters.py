import django_filters

from .models import Libro


class LibroFilter(django_filters.FilterSet):
    anio__gte = django_filters.NumberFilter(field_name="anio", lookup_expr="gte")
    anio__lte = django_filters.NumberFilter(field_name="anio", lookup_expr="lte")
    disponible = django_filters.BooleanFilter(method="filter_disponible")

    class Meta:
        model = Libro
        fields = ["categoria", "anio", "stock"]

    def filter_disponible(self, queryset, name, value):
        return queryset.filter(stock__gt=0) if value else queryset.filter(stock=0)
