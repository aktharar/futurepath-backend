from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination


class CatalogPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


def parse_comparison_ids(request):
    values = [
        value.strip()
        for group in request.query_params.getlist("ids")
        for value in group.split(",")
        if value.strip()
    ]
    try:
        ids = [int(value) for value in values]
    except ValueError as exc:
        raise ValidationError({"ids": "Provide comma-separated integer IDs."}) from exc
    if len(ids) < 2:
        raise ValidationError({"ids": "Select at least two records to compare."})
    if any(value < 1 for value in ids):
        raise ValidationError({"ids": "IDs must be positive integers."})
    if len(ids) != len(set(ids)):
        raise ValidationError({"ids": "Do not include duplicate IDs."})
    return ids
