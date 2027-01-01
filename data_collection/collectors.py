import hashlib
import io
import ipaddress
import json
import re
import socket
import time
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import pdfplumber
import requests
from bs4 import BeautifulSoup
from pdfminer.pdfparser import PDFSyntaxError
from soupsieve import SelectorSyntaxError
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from courses.models import Course, CourseStream

from .models import CollectedDocument, DataSource, MonitoringJob, UpdateCandidate


MAX_RESPONSE_BYTES = 5 * 1024 * 1024
MAX_EXTRACTED_TEXT = 200_000
REQUEST_TIMEOUT = (5, 20)
USER_AGENT = "FuturePathEducationMonitor/1.0"
COURSE_TITLE_PATTERN = re.compile(
    r"(?i)^(?:"
    r"(?:b|m|ph\.?d|diploma)\.?\s*(?:"
    r"tech|e|sc|com|a|ca|arch|pharm|des|ba|ed|bba|bca|mca|"
    r"hm|sw|pt|voc|lib|vsc|ag|ds|stat|math|bio|nursing"
    r")\b|"
    r"bachelor(?:'s)?\b|master(?:'s)?\b|"
    r"mbbs\b|bds\b|llb\b|llm\b|iti\b|polytechnic\b|"
    r"undergraduate course\b|postgraduate course\b"
    r")"
)
FIELD_LABELS = {
    "duration": re.compile(r"(?im)^\s*duration\s*[:\-]\s*(.{1,160})$"),
    "eligibility": re.compile(r"(?im)^\s*eligibility(?: criteria)?\s*[:\-]\s*(.{1,500})$"),
    "fee_details": re.compile(r"(?im)^\s*(?:course )?fees?\s*[:\-]\s*(.{1,160})$"),
}
SUPPORTED_FIELDS = {
    "name",
    "description",
    "eligibility",
    "duration",
    "approximate_fee_min",
    "approximate_fee_max",
}
STREAM_CODES = {code for code, _label in CourseStream.Code.choices}


class CollectionError(Exception):
    pass


class PolicyBlocked(CollectionError):
    pass


@dataclass
class FetchResult:
    url: str
    status_code: int
    content: bytes
    content_type: str
    etag: str
    last_modified: str


def _check_url(url, allowed_host):
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError as exc:
        raise PolicyBlocked("The URL contains an invalid network port.") from exc
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.hostname.casefold() != allowed_host.casefold()
        or parsed.username
        or parsed.password
        or port not in (None, 443)
    ):
        raise PolicyBlocked("The URL is not an HTTPS URL on the configured source host.")
    try:
        address = ipaddress.ip_address(parsed.hostname)
    except ValueError:
        return
    if not address.is_global:
        raise PolicyBlocked("Private and non-public IP addresses cannot be collected.")


def _check_public_dns(hostname):
    try:
        addresses = {
            result[4][0]
            for result in socket.getaddrinfo(hostname, 443, type=socket.SOCK_STREAM)
        }
    except OSError as exc:
        raise CollectionError(f"Unable to resolve the configured source host: {exc}") from exc
    if not addresses:
        raise CollectionError("The configured source host did not resolve to an address.")
    for address in addresses:
        if not ipaddress.ip_address(address).is_global:
            raise PolicyBlocked("The source host resolves to a non-public IP address.")


def _read_response(response):
    chunks = []
    total = 0
    for chunk in response.iter_content(chunk_size=64 * 1024):
        if not chunk:
            continue
        total += len(chunk)
        if total > MAX_RESPONSE_BYTES:
            raise CollectionError("The source document exceeds the 5 MB collection limit.")
        chunks.append(chunk)
    return b"".join(chunks)


def _request_with_same_host_redirects(
    url,
    allowed_host,
    source,
    headers=None,
    request_delay_seconds=None,
):
    current_url = url
    for _redirect in range(4):
        _check_url(current_url, allowed_host)
        _check_public_dns(allowed_host)
        delay = (
            source.request_delay_seconds
            if request_delay_seconds is None
            else max(source.request_delay_seconds, request_delay_seconds)
        )
        if delay:
            time.sleep(delay)
        try:
            response = requests.get(
                current_url,
                headers={"User-Agent": USER_AGENT, **(headers or {})},
                timeout=REQUEST_TIMEOUT,
                stream=True,
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            raise CollectionError(f"Request failed for {current_url}: {exc}") from exc

        if response.status_code in {301, 302, 303, 307, 308}:
            location = response.headers.get("Location")
            response.close()
            if not location:
                raise CollectionError("The source returned a redirect without a destination.")
            current_url = urljoin(current_url, location)
            _check_url(current_url, allowed_host)
            continue
        return response, current_url
    raise PolicyBlocked("The source redirected too many times.")


def _robots_allowed(url, source, allowed_host, cache):
    if allowed_host in cache:
        parser = cache[allowed_host]
        if parser is False:
            return False
        return parser is None or parser.can_fetch(USER_AGENT, url)

    robots_url = f"https://{allowed_host}/robots.txt"
    response, _final_url = _request_with_same_host_redirects(
        robots_url,
        allowed_host,
        source,
    )
    try:
        if response.status_code in {404, 410}:
            cache[allowed_host] = None
            return True
        if response.status_code < 200 or response.status_code >= 300:
            cache[allowed_host] = False
            return False
        body = _read_response(response)
        parser = RobotFileParser(robots_url)
        parser.parse(body.decode("utf-8", errors="replace").splitlines())
        cache[allowed_host] = parser
        return parser.can_fetch(USER_AGENT, url)
    finally:
        response.close()


def _fetch_document(url, source, allowed_host, robots_cache, previous=None):
    _check_url(url, allowed_host)
    if not _robots_allowed(url, source, allowed_host, robots_cache):
        raise PolicyBlocked(f"robots.txt does not permit collection of {url}")
    parser = robots_cache.get(allowed_host)
    crawl_delay = parser.crawl_delay(USER_AGENT) if parser else None
    conditional_headers = {}
    if previous and previous.etag:
        conditional_headers["If-None-Match"] = previous.etag
    if previous and previous.last_modified:
        conditional_headers["If-Modified-Since"] = previous.last_modified
    response, final_url = _request_with_same_host_redirects(
        url,
        allowed_host,
        source,
        headers=conditional_headers,
        request_delay_seconds=crawl_delay,
    )
    try:
        if response.status_code == 304:
            if previous is None:
                raise CollectionError("The source returned 304 without a stored document.")
            return FetchResult(final_url, 304, b"", "", previous.etag, previous.last_modified)
        if response.status_code < 200 or response.status_code >= 300:
            raise CollectionError(
                f"Source returned HTTP {response.status_code} for {final_url}."
            )
        content = _read_response(response)
        return FetchResult(
            url=final_url,
            status_code=response.status_code,
            content=content,
            content_type=response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower(),
            etag=response.headers.get("ETag", ""),
            last_modified=response.headers.get("Last-Modified", ""),
        )
    finally:
        response.close()


def _extract_html_text(content):
    soup = BeautifulSoup(content, "html.parser")
    for element in soup.select("script, style, noscript, svg"):
        element.decompose()
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    text = soup.get_text("\n", strip=True)
    return soup, title[:500], text[:MAX_EXTRACTED_TEXT]


def _extract_pdf_text(content):
    try:
        with pdfplumber.open(io.BytesIO(content)) as document:
            text = "\n".join(page.extract_text() or "" for page in document.pages)
    except (PDFSyntaxError, OSError, ValueError) as exc:
        raise CollectionError(f"Unable to extract text from the PDF: {exc}") from exc
    normalised_text = "\n".join(
        re.sub(r"[ \t]+", " ", line).strip()
        for line in text.splitlines()
        if line.strip()
    )
    return "", normalised_text[:MAX_EXTRACTED_TEXT]


def _selected_text(container, selector):
    if not selector:
        return ""
    try:
        element = container.select_one(selector)
    except SelectorSyntaxError as exc:
        raise CollectionError(f"Invalid CSS selector {selector!r}: {exc}") from exc
    return element.get_text(" ", strip=True) if element else ""


def _labelled_value(text, field):
    match = FIELD_LABELS[field].search(text)
    return match.group(1).strip() if match else ""


def _normalise_course_name(name):
    return re.sub(r"[^a-z0-9]+", "", name.casefold())


def _course_fields(container, config):
    data = {}
    scoped_text = container.get_text("\n", strip=True)
    field_map = {
        "description": "description_selector",
        "duration": "duration_selector",
        "eligibility": "eligibility_selector",
        "fee_details": "fee_selector",
    }
    for field, selector_key in field_map.items():
        value = _selected_text(container, config.get(selector_key, ""))
        if not value and field in FIELD_LABELS:
            value = _labelled_value(scoped_text, field)
        if value:
            data[field] = value[:1000]

    stream_value = _selected_text(container, config.get("stream_selector", ""))
    if stream_value:
        streams = [
            code
            for code in STREAM_CODES
            if re.search(rf"\b{re.escape(code)}\b", stream_value, re.IGNORECASE)
        ]
        if streams:
            data["streams"] = sorted(streams)
    return data


def _html_course_records(soup, source, document_text):
    config = source.extractor_config
    container_selector = config.get("container_selector", "")
    name_selector = config.get("course_name_selector", "")
    if container_selector:
        try:
            containers = soup.select(container_selector)
        except SelectorSyntaxError as exc:
            raise CollectionError(
                f"Invalid course container selector {container_selector!r}: {exc}"
            ) from exc
        records = []
        for container in containers:
            name = _selected_text(container, name_selector) if name_selector else ""
            if not name:
                name = _selected_text(container, "h1, h2, h3, h4")
            if name:
                records.append((name, container))
        return records
    if name_selector:
        try:
            name_nodes = soup.select(name_selector)
        except SelectorSyntaxError as exc:
            raise CollectionError(
                f"Invalid course name selector {name_selector!r}: {exc}"
            ) from exc
        return [
            (node.get_text(" ", strip=True), node.parent or node)
            for node in name_nodes
            if node.get_text(" ", strip=True)
        ]
    return [
        (node.get_text(" ", strip=True), node.parent or node)
        for node in soup.select("h1, h2, h3")
        if COURSE_TITLE_PATTERN.match(node.get_text(" ", strip=True))
    ]


def extract_course_candidates(source, soup, document_text, source_url):
    if soup is not None:
        records = _html_course_records(soup, source, document_text)
    else:
        records = [
            (line.strip(), None)
            for line in document_text.splitlines()
            if COURSE_TITLE_PATTERN.match(line.strip())
        ]

    academic_year_match = re.search(r"\b(20\d{2})\s*[-/]\s*(20\d{2})\b", document_text)
    academic_year = (
        f"{academic_year_match.group(1)}-{academic_year_match.group(2)}"
        if academic_year_match
        else ""
    )
    extracted = []
    seen = set()
    for title, container in records:
        name = re.sub(r"\s+", " ", title).strip(" \t\r\n:-")
        if len(name) < 3 or len(name) > 200:
            continue
        normalized_name = _normalise_course_name(name)
        if not normalized_name or normalized_name in seen:
            continue
        seen.add(normalized_name)
        data = {"name": name}
        if container is not None:
            data.update(_course_fields(container, source.extractor_config))
        extracted.append((data, academic_year, source_url))
    return extracted


def _candidate_fingerprint(source_id, document_url, kind, payload, course_id=None):
    serialised = json.dumps(payload, sort_keys=True, ensure_ascii=True, default=str)
    raw = f"{source_id}|{document_url}|{kind}|{course_id or ''}|{serialised}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _create_candidates(source, document, extracted):
    existing_courses = list(Course.objects.all().prefetch_related("streams"))
    normalised_courses = {
        _normalise_course_name(course.name): course
        for course in existing_courses
    }
    created = 0
    for proposed_data, academic_year, source_url in extracted:
        course = normalised_courses.get(_normalise_course_name(proposed_data["name"]))
        old_values = {}
        if course:
            old_values = {
                key: str(getattr(course, key))
                for key in proposed_data
                if key in SUPPORTED_FIELDS and getattr(course, key) != proposed_data[key]
            }
            if "streams" in proposed_data:
                existing_streams = sorted(course.streams.values_list("code", flat=True))
                if existing_streams != proposed_data["streams"]:
                    old_values["streams"] = existing_streams
            if "fee_details" in proposed_data:
                old_values["fee_details"] = "Not represented in the course catalogue."
            if not old_values:
                continue
            kind = UpdateCandidate.Kind.COURSE_CHANGE
        else:
            kind = UpdateCandidate.Kind.NEW_COURSE

        fingerprint = _candidate_fingerprint(
            source.pk,
            document.url,
            kind,
            proposed_data,
            course.pk if course else None,
        )
        _candidate, was_created = UpdateCandidate.objects.get_or_create(
            fingerprint=fingerprint,
            defaults={
                "source": source,
                "document": document,
                "course": course,
                "kind": kind,
                "title": proposed_data["name"],
                "source_url": source_url,
                "academic_year": academic_year,
                "proposed_data": proposed_data,
                "old_values": old_values,
            },
        )
        created += int(was_created)
    return created


def _discover_links(soup, source, current_url, allowed_host):
    if not source.follow_links:
        return []
    selector = source.link_selector or "a[href]"
    try:
        anchors = soup.select(selector)
    except SelectorSyntaxError as exc:
        raise CollectionError(f"Invalid link selector {selector!r}: {exc}") from exc
    links = []
    seen = set()
    for anchor in anchors:
        href = anchor.get("href", "").strip()
        if not href:
            continue
        absolute_url = urljoin(current_url, href).split("#", 1)[0]
        try:
            parsed = urlsplit(absolute_url)
            port = parsed.port
        except ValueError:
            continue
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.hostname.casefold() != allowed_host.casefold()
            or parsed.username
            or parsed.password
            or port not in (None, 443)
        ):
            continue
        if absolute_url not in seen:
            seen.add(absolute_url)
            links.append(absolute_url)
    return links


def collect_source(job):
    source = job.source
    host = urlsplit(source.base_url).hostname
    if not host:
        raise PolicyBlocked("The source has no configured hostname.")
    _check_public_dns(host)
    urls = source.start_urls or [source.base_url]
    queue = list(dict.fromkeys(urls))[:source.max_pages_per_run]
    visited = set()
    robots_cache = {}
    pages_visited = documents_collected = candidates_created = 0

    while queue and pages_visited < source.max_pages_per_run:
        currently_permitted = DataSource.objects.filter(
            pk=source.pk,
            is_active=True,
            permitted=True,
            permission_confirmed_at__isnull=False,
        ).exists()
        if not currently_permitted:
            raise PolicyBlocked("The source was disabled or its permission was revoked.")
        url = queue.pop(0)
        if url in visited:
            continue
        visited.add(url)
        previous = CollectedDocument.objects.filter(source=source, url=url).first()
        result = _fetch_document(url, source, host, robots_cache, previous)
        pages_visited += 1
        if result.status_code == 304:
            if previous:
                previous.checked_at = timezone.now()
                previous.save(update_fields=("checked_at",))
            job.pages_visited = pages_visited
            job.save(update_fields=("pages_visited",))
            continue

        is_pdf = (
            result.content_type == "application/pdf"
            or urlsplit(result.url).path.casefold().endswith(".pdf")
        )
        if is_pdf:
            title, text = _extract_pdf_text(result.content)
            soup = None
        elif result.content_type in {"text/html", "application/xhtml+xml"}:
            soup, title, text = _extract_html_text(result.content)
        else:
            job.pages_visited = pages_visited
            job.save(update_fields=("pages_visited",))
            continue

        digest = hashlib.sha256(result.content).hexdigest()
        if previous and previous.content_sha256 == digest:
            previous.checked_at = timezone.now()
            previous.etag = result.etag
            previous.last_modified = result.last_modified
            previous.save(update_fields=("checked_at", "etag", "last_modified"))
        else:
            with transaction.atomic():
                document, _created = CollectedDocument.objects.update_or_create(
                    source=source,
                    url=result.url,
                    defaults={
                        "title": title,
                        "content_type": result.content_type,
                        "content_sha256": digest,
                        "etag": result.etag,
                        "last_modified": result.last_modified,
                        "checked_at": timezone.now(),
                    },
                )
                documents_collected += 1
                candidates = extract_course_candidates(source, soup, text, result.url)
                candidates_created += _create_candidates(source, document, candidates)

        if soup is not None:
            for discovered_url in _discover_links(soup, source, result.url, host):
                if len(visited) + len(queue) >= source.max_pages_per_run:
                    break
                if discovered_url not in visited and discovered_url not in queue:
                    queue.append(discovered_url)
        job.pages_visited = pages_visited
        job.documents_collected = documents_collected
        job.candidates_created = candidates_created
        job.save(update_fields=(
            "pages_visited",
            "documents_collected",
            "candidates_created",
        ))

    return {
        "pages_visited": pages_visited,
        "documents_collected": documents_collected,
        "candidates_created": candidates_created,
    }


def validate_candidate_payload(payload):
    if not isinstance(payload, dict):
        raise ValidationError("Candidate data must be a JSON object.")
    unknown_fields = set(payload) - SUPPORTED_FIELDS - {"streams", "fee_details"}
    if unknown_fields:
        raise ValidationError(
            "Unsupported proposed fields: " + ", ".join(sorted(unknown_fields))
        )
    if "fee_details" in payload:
        raise ValidationError(
            "Review fee_details and enter verified numeric fee bounds before approval, "
            "or remove the unstructured fee text."
        )
    name = payload.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValidationError("A course name is required before approval.")
    cleaned = {"name": name.strip()}
    for field in ("description", "eligibility", "duration"):
        value = payload.get(field)
        if value is not None:
            if not isinstance(value, str):
                raise ValidationError(f"{field} must be text.")
            cleaned[field] = value.strip()
    fee_values = {}
    for field in ("approximate_fee_min", "approximate_fee_max"):
        value = payload.get(field)
        if value is None:
            continue
        try:
            amount = Decimal(str(value))
        except (InvalidOperation, ValueError):
            raise ValidationError(f"{field} must be a valid amount.") from None
        if not amount.is_finite() or amount < 0:
            raise ValidationError(f"{field} cannot be negative or non-finite.")
        fee_values[field] = amount
    if (
        fee_values.get("approximate_fee_min") is not None
        and fee_values.get("approximate_fee_max") is not None
        and fee_values["approximate_fee_max"] < fee_values["approximate_fee_min"]
    ):
        raise ValidationError("Maximum course fee must not be below the minimum fee.")
    cleaned.update(fee_values)
    if "streams" in payload:
        streams = payload["streams"]
        if (
            not isinstance(streams, list)
            or any(code not in STREAM_CODES for code in streams)
            or len(set(streams)) != len(streams)
        ):
            raise ValidationError("Streams must be a unique list of supported stream codes.")
        cleaned["streams"] = streams
    return cleaned
