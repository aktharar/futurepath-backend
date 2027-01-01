# FuturePath backend

Django REST API foundation for the FuturePath career guidance application.

## Requirements

- Python 3.11 or newer
- PostgreSQL for production
- SQLite can be selected for local development and tests

## Local setup (PowerShell)

```powershell
cd futurepath-backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT` in `.env` to
the values for your PostgreSQL database. PostgreSQL uses the `psycopg` driver.
For a local SQLite database, set `DB_ENGINE=django.db.backends.sqlite3` and
`DB_NAME` to a local file path. Replace the sample `DJANGO_SECRET_KEY` with a
private random value and never commit `.env`. For local development, set
`DJANGO_DEBUG=True`; production must use a strong secret key and
`DJANGO_DEBUG=False`.

## Create schema and run

```powershell
python manage.py makemigrations accounts
python manage.py migrate
python manage.py createsuperuser
python manage.py check
python manage.py runserver
```

`makemigrations accounts` records the account-role additions made in this
stage. Existing application migrations are kept as-is.

The Django admin is at `/admin/`. API schema and interactive documentation are
at `/api/schema/`, `/api/docs/`, and `/api/redoc/`.

## Administrator portal

The branded administrator sign-in is at `/admin-portal/login/`; after login,
the dashboard is at `/admin-portal/`. Portal access requires a Django
superuser. Create a separate administrator account with the interactive
management command so the password is entered locally and is never placed in
source control or chat:

```powershell
python manage.py createsuperuser
```

The account email already provided for the student account should not be
reused if that account needs to retain student permissions. The standard
Django Admin remains available at `/admin/`. The dashboard links to management
pages for student-facing catalogs, assessments, profiles, bookings, counsellors,
notifications, and education-data reviews. Payment records, chat histories, and
student assessment responses are available read-only for audit; verified course
and admission details must still be reviewed before publication.

## Stage 1: accounts and JWT

The account app provides an email-based custom user model, student registration,
and JWT login/refresh endpoints. Registration always creates a student account;
privileged roles cannot be assigned through the public registration API.
Passwords are checked against Django's configured validators and stored using
Django's password hashing. Access tokens expire after 15 minutes and refresh
tokens after one day.

Relevant files:

```text
accounts/
  migrations/
  models.py
  serializers.py
  tests.py
  urls.py
  views.py
config/
  settings.py
```

Register a student (PowerShell):

```powershell
$body = @{
    email = "student@example.com"
    first_name = "Asha"
    last_name = "Nair"
    password = "StrongPassphrase!2040"
} | ConvertTo-Json
Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8000/api/v1/auth/register/ `
  -ContentType "application/json" -Body $body
```

Login with the registered email:

```powershell
$body = @{
    email = "student@example.com"
    password = "StrongPassphrase!2040"
} | ConvertTo-Json
Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8000/api/v1/auth/token/ `
  -ContentType "application/json" -Body $body
```

Refresh an access token with `POST /api/v1/auth/token/refresh/` and a JSON
`refresh` token. Authenticated endpoints accept the access token as
`Authorization: Bearer <access-token>`. Run the focused tests with:

```powershell
python manage.py test accounts
```

## Stage 2: student academic profile

The student API stores academic-year and board information, stream, subjects,
normalized subject marks, interests with priorities, and career preferences.
Profiles are restricted to the authenticated student; counsellors and other
roles cannot read or edit them through this endpoint. When updating
`subject_marks` or `interests`, include the complete replacement list for that
collection.

Apply the student schema migration and run its tests:

```powershell
python manage.py makemigrations students
python manage.py migrate
python manage.py test students
```

Use `GET /api/v1/students/me/` to retrieve the signed-in student's profile and
`PATCH /api/v1/students/me/` to update it. Include the JWT access token in the
`Authorization: Bearer <access-token>` header. Example request body:

```json
{
  "academic_year": "2026-2027",
  "board": "Kerala DHSE",
  "stream": "science",
  "subject_marks": [
    {
      "subject": "Physics",
      "marks_obtained": "92.50",
      "max_marks": "100.00"
    }
  ],
  "interests": [
    {
      "interest": "Robotics",
      "priority": 5
    }
  ],
  "career_preferences": ["Engineering", "Research"]
}
```

## Stage 3: course and college catalogs

Read-only catalog APIs return published colleges and courses. Course endpoints
additionally require `verification_status=verified`; records marked Needs review
or Unverified are not included in public search, comparison, or the website's
study-path finder. Entrance exams and college course offerings are included
only when those related records are published.

Endpoints:

- `GET /api/v1/courses/` supports `q`, `stream`, `duration`, `min_fee`, and
  `max_fee` filters, plus `page` and `page_size` pagination.
- `GET /api/v1/courses/compare/?ids=1,2` compares at least two published,
  verified courses in the requested order.
- `GET /api/v1/colleges/` supports `q`, `district`, `state`, `college_type`,
  `university`, and `course_id` filters, plus pagination.
- `GET /api/v1/colleges/compare/?ids=1,2` compares at least two published
  colleges in the requested order.

These are read-only public endpoints; manage and verify catalog records through
Django Admin. The OpenAPI schema and Swagger UI document the query parameters.

## Stage 4: admissions and eligibility

Admission rounds and structured course-eligibility criteria are stored with
their source URLs and verification dates. Admission and entrance-exam search
exposes only published records with verification information. Eligibility
checks require a student JWT and use only human-verified criteria; rules with
additional text-only conditions return `needs_manual_review` rather than an
automatic eligibility claim.

Apply the new schema and run the focused tests:

```powershell
python manage.py makemigrations courses admissions
python manage.py migrate
python manage.py test admissions
```

Endpoints:

- `GET /api/v1/admissions/` supports `q`, `academic_year`, `course_id`,
  `college_id`, and `entrance_exam_id`.
- `GET /api/v1/admissions/exams/` lists published entrance exams with
  verification dates and sources.
- `GET /api/v1/admissions/eligibility/<course-id>/` checks the authenticated
  student's stream, recorded marks, required subjects, and verified academic
  year criteria. Results can be `eligible`, `not_eligible`,
  `insufficient_data`, `needs_manual_review`, or `not_assessed`.

Create or update eligibility/admission records through Django Admin and set
them verified and published only after checking their official sources. The
eligibility endpoint does not use AI to assert requirements.

The browser interface is at `/`. Register a student account at `/register/`,
then sign in at `/login/` to access the dashboard and profile. Public navigation
includes career and counsellor catalogs. Course, college, and assessment pages
are available only inside the signed-in My Space dashboard. Student account
sections for recommendations, saved items, bookings, notifications, payments,
and guidance chats are available from the dashboard. Catalog pages show only published, verified courses and published colleges;
review and verify course records before publishing them in the Django admin.
The career assessment includes an interest-based study path finder that uses
published courses to show eligibility, career scope, and further-study options.
Salary ranges are broad planning estimates and require verification; the finder
does not guarantee admissions, employment, or income. Assessment attempt
tracking, booking creation, payments, and AI chat workflows are not implemented.

To load the India-wide course catalog (including Science, Commerce, and
Humanities streams and indicative job progressions), run
`python manage.py seed_indian_courses`. The command is idempotent, adds missing
routes, and assigns stream categories without overwriting existing course
details. Seeded entries are unpublished and marked “Needs review”; verify
course recognition, admissions, and career details with the linked regulator
or institution before marking them verified and publishing them. Unverified
courses are excluded from the public course API and career pathway finder.

## Automatic education data monitoring

The education data collector uses Celery with Redis, same-host HTTPS requests,
`robots.txt` checks, configurable request delays, and bounded HTML/PDF parsing.
Collected course details are saved as pending candidates. Collection never
creates or publishes a course directly; a staff administrator or data reviewer
must inspect and approve a candidate in Django Admin first.
Fetched page/PDF text is processed in memory and not retained; the database
stores source metadata, content hashes, proposed field values, and review history.

Install dependencies and apply the schema:

```powershell
pip install -r requirements.txt
python manage.py migrate
```

Run Redis, then start the worker and scheduler in separate PowerShell terminals:

```powershell
celery -A config worker --loglevel=INFO --pool=solo
celery -A config beat --loglevel=INFO
```

The `--pool=solo` worker option is suitable for local Windows development.
Production should run Redis and Celery under supervised services. Configure
`REDIS_URL` in `.env` to point to the Redis service.

The initial official-source records are intentionally disabled and unapproved.
In `/admin/`, review each source's terms and robots policy, record the permission
decision, configure allowed start URLs and optional CSS selectors, and only then
enable it. Sources without permission confirmation are excluded from both
scheduled and manual checks. By default, link following is disabled; if enabled,
only HTTPS links on the configured source hostname can be fetched.

For a source with course listing pages, configure `start_urls`, optionally
enable `follow_links` with a restrictive `link_selector`, and use
`extractor_config` keys such as `container_selector`, `course_name_selector`,
`description_selector`, `duration_selector`, `eligibility_selector`,
`fee_selector`, and `stream_selector`. Unconfigured extraction only recognizes
conventional course headings; all extracted fields remain reviewable and may be
incomplete. Fee text is not converted into numeric fee claims automatically.
Use the “Queue an immediate check” Admin action for a one-off run. Celery Beat
checks hourly for sources due for collection; each source's interval defaults
to 24 hours.

The college directory can be imported from the Excel export on the official
[AISHE Higher Education Institution Directory](https://dashboard.aishe.gov.in/hedirectory/):

```powershell
python manage.py import_aishe_colleges "C:\path\to\College-ALL COLLEGE.xlsx"
```

The importer updates records by AISHE code, preserves locally entered admission
notes and contact details, and records the export's “as on” date. College
results are paginated and searchable by name, AISHE code, district, university,
and state.

## Current implementation boundary

This project includes a Django web interface, account registration/JWT
authentication, student profile APIs, and searchable/comparable course and
college APIs, plus verified admissions/exam search and rule-based eligibility
checks. The education data collector stages course candidates for human review.
Course categories, counselling APIs, recommendations, payment provider
verification, notification APIs, and Gemini integration remain to be implemented.

## Data integrity and safety

- Password storage and password validation use Django's authentication system.
- The custom user model uses email as the login identifier and stores a role.
- The model layer includes student profiles, guardian consent records,
  assessments, recommendations, course/career/college data, bookings, payments,
  notifications, and AI chat history.
- Course, college, and entrance exam records carry source and verification
  metadata where applicable; catalog publishing and review workflows will be
  implemented in the catalog API module.
- Payment records contain provider references and status only. Do not store
  card numbers, CVV, or payment credentials.
- Guardian consent data structures are present; age-aware consent enforcement
  and applicable legal review are required before launch.
- Keep AI credentials server-side. AI responses must not be used as verified
  admissions or eligibility facts.
