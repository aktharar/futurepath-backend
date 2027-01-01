import re
from datetime import datetime
from urllib.parse import urlsplit

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from colleges.models import College


AISHE_DIRECTORY_URL = "https://dashboard.aishe.gov.in/hedirectory/"
FIELD_HEADERS = {
    "aishe_code": ("aishecode",),
    "name": ("name",),
    "state": ("state",),
    "district": ("district",),
    "official_website": ("website", "weburl"),
    "year_of_establishment": ("yearofestablishment",),
    "location": ("location",),
    "college_type": ("collegetype",),
    "management": ("management", "manegement"),
    "affiliated_university_aishe_code": ("universityaishecode",),
    "affiliated_university_name": ("universityname",),
    "affiliated_university_type": ("universitytype",),
}
UPDATE_FIELDS = (
    "name",
    "state",
    "district",
    "college_type",
    "management",
    "location",
    "year_of_establishment",
    "affiliated_university_aishe_code",
    "affiliated_university_name",
    "affiliated_university_type",
    "official_website",
    "information_source",
    "source_as_of",
    "is_published",
)


def _text(value):
    return str(value).strip() if value is not None else ""


def _normalise_header(value):
    return re.sub(r"[^a-z0-9]", "", _text(value).casefold())


def _normalise_website(value):
    website = _text(value)
    if not website:
        return ""
    if not website.casefold().startswith(("http://", "https://")):
        website = f"https://{website.lstrip('/')}"
    parsed = urlsplit(website)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or "." not in parsed.hostname
        or any(char.isspace() for char in parsed.netloc)
    ):
        return ""
    return website


def _year(value):
    try:
        year = int(float(value))
    except (TypeError, ValueError):
        return None
    return year if 1800 <= year <= datetime.now().year else None


def _source_date(value):
    match = re.search(r"(\d{1,2}-\d{1,2}-\d{4})", _text(value))
    if not match:
        return None
    return datetime.strptime(match.group(1), "%d-%m-%Y").date()


class Command(BaseCommand):
    help = "Import the public AISHE college-directory Excel export."

    def add_arguments(self, parser):
        parser.add_argument("workbook", help="Path to the downloaded AISHE Excel workbook.")
        parser.add_argument(
            "--batch-size",
            type=int,
            default=500,
            help="Number of college rows to process per database batch.",
        )

    def handle(self, *args, **options):
        batch_size = options["batch_size"]
        if batch_size < 1:
            raise CommandError("--batch-size must be a positive integer.")
        try:
            workbook = load_workbook(options["workbook"], read_only=True, data_only=True)
        except (OSError, InvalidFileException) as exc:
            raise CommandError(f"Unable to read AISHE workbook: {exc}") from exc

        worksheet = workbook.active
        headers = None
        source_as_of = None
        batch = []
        seen_codes = set()
        created_count = updated_count = skipped_count = 0

        try:
            rows = worksheet.iter_rows(values_only=True)
            for row_number, row in enumerate(rows, start=1):
                if row_number <= 3 and source_as_of is None:
                    source_as_of = _source_date(next((value for value in row if value), ""))
                if headers is None:
                    normalised = [_normalise_header(value) for value in row]
                    if "aishecode" not in normalised or "name" not in normalised:
                        continue
                    positions = {}
                    for field, aliases in FIELD_HEADERS.items():
                        position = next(
                            (index for index, header in enumerate(normalised) if header in aliases),
                            None,
                        )
                        if position is not None:
                            positions[field] = position
                    missing = {
                        "aishe_code",
                        "name",
                        "state",
                        "district",
                    } - positions.keys()
                    if missing:
                        raise CommandError(
                            "AISHE workbook is missing required columns: "
                            + ", ".join(sorted(missing))
                        )
                    headers = positions
                    continue

                values = {
                    field: _text(row[position]) if position < len(row) else ""
                    for field, position in headers.items()
                }
                code = values["aishe_code"]
                name = values["name"]
                if not code or not name or code in seen_codes:
                    skipped_count += 1
                    continue
                seen_codes.add(code)
                established_year = _year(values.get("year_of_establishment"))
                batch.append({
                    "aishe_code": code,
                    "name": name,
                    "state": values["state"] or "Unknown",
                    "district": values["district"],
                    "college_type": values.get("college_type", ""),
                    "management": values.get("management", ""),
                    "location": values.get("location", ""),
                    "year_of_establishment": established_year,
                    "affiliated_university_aishe_code": values.get(
                        "affiliated_university_aishe_code", ""
                    ),
                    "affiliated_university_name": values.get("affiliated_university_name", ""),
                    "affiliated_university_type": values.get("affiliated_university_type", ""),
                    "official_website": _normalise_website(values.get("official_website", "")),
                    "information_source": AISHE_DIRECTORY_URL,
                    "source_as_of": source_as_of,
                    "is_published": True,
                })
                if len(batch) >= batch_size:
                    created, updated = self._save_batch(batch)
                    created_count += created
                    updated_count += updated
                    batch.clear()

            if headers is None:
                raise CommandError("No AISHE college header row was found in the workbook.")
            if batch:
                created, updated = self._save_batch(batch)
                created_count += created
                updated_count += updated
        finally:
            workbook.close()

        self.stdout.write(self.style.SUCCESS(
            f"AISHE import complete: {created_count} created, {updated_count} updated, "
            f"{skipped_count} skipped."
        ))

    @transaction.atomic
    def _save_batch(self, entries):
        codes = [entry["aishe_code"] for entry in entries]
        existing = {
            college.aishe_code: college
            for college in College.objects.filter(aishe_code__in=codes)
        }
        to_create = []
        to_update = []
        for entry in entries:
            college = existing.get(entry["aishe_code"])
            if college is None:
                to_create.append(College(**entry))
                continue
            for field in UPDATE_FIELDS:
                setattr(college, field, entry[field])
            to_update.append(college)

        if to_create:
            College.objects.bulk_create(to_create, batch_size=500)
        if to_update:
            College.objects.bulk_update(to_update, UPDATE_FIELDS, batch_size=500)
        return len(to_create), len(to_update)
