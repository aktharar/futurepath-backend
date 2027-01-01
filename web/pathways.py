from courses.models import Course


PATHWAY_GUIDANCE = {
    "technology": {
        "label": "Technology, computing, and engineering",
        "keywords": (
            "computer", "information technology", "data", "engineering",
            "statistics", "analytics", "technology",
        ),
        "scope": (
            "Software, data, IT operations, electronics, and engineering roles. "
            "The best opportunities depend on specialization, practical skills, and location."
        ),
        "higher_study": (
            "Depending on your first qualification, consider M.Tech., MCA, M.Sc. in a "
            "relevant subject, postgraduate diplomas, or research. Check each program's entry rules."
        ),
        "salary": "About ₹3–10 lakh per year",
    },
    "health": {
        "label": "Health and life sciences",
        "keywords": (
            "medicine", "medical", "nursing", "dental", "pharmacy", "ayurvedic",
            "homeopathic", "physiotherapy", "occupational therapy", "public health",
        ),
        "scope": (
            "Clinical and allied-health work in hospitals, clinics, diagnostics, and community "
            "health. Many roles require regulated qualifications, registration, and supervised practice."
        ),
        "higher_study": (
            "Options may include a relevant M.Sc., M.Pharm., public-health degree, or regulated "
            "clinical specialization. Requirements differ substantially by profession."
        ),
        "salary": "About ₹2.5–8 lakh per year",
    },
    "business": {
        "label": "Business, commerce, and finance",
        "keywords": (
            "commerce", "account", "management", "business", "economics", "finance",
            "company secretary", "cma", "mba",
        ),
        "scope": (
            "Accounting, audit, banking, finance, business operations, management, and entrepreneurship. "
            "Professional qualifications and experience can change career options."
        ),
        "higher_study": (
            "Consider MBA, M.Com., or a focused postgraduate program. CA, CS, and CMA are separate "
            "professional routes with their own current eligibility and examination rules."
        ),
        "salary": "About ₹2.5–8 lakh per year",
    },
    "creative": {
        "label": "Design, architecture, and media",
        "keywords": (
            "design", "architecture", "fine arts", "journalism", "mass communication",
            "hotel management", "english",
        ),
        "scope": (
            "Design studios, architecture practices, media, communication, hospitality, and creative "
            "businesses. Portfolios, practical experience, and specialization matter."
        ),
        "higher_study": (
            "Possible routes include M.Des., M.Arch., MFA, or postgraduate study in media and "
            "communication, subject to the relevant degree and portfolio requirements."
        ),
        "salary": "About ₹2.5–7 lakh per year",
    },
    "people": {
        "label": "People, society, law, and education",
        "keywords": (
            "psychology", "sociology", "social work", "political science", "law",
            "education", "english", "public health",
        ),
        "scope": (
            "Education, social services, counselling-related support roles, law, public policy, and "
            "community programs. Some professions require additional accredited study or registration."
        ),
        "higher_study": (
            "Depending on your first degree, consider an M.A./M.Sc., MSW, LL.B./LL.M., B.Ed./M.Ed., "
            "or public-health program. Check professional and university eligibility rules."
        ),
        "salary": "About ₹2.5–7 lakh per year",
    },
    "agriculture": {
        "label": "Agriculture, food, and environment",
        "keywords": (
            "agriculture", "forestry", "horticulture", "fisheries", "food technology",
        ),
        "scope": (
            "Agriculture, food production and processing, fisheries, forestry, research, and related "
            "public and private sector work. Local demand and specialization vary."
        ),
        "higher_study": (
            "Consider M.Sc. or M.Tech. study in agriculture, horticulture, forestry, fisheries, food "
            "technology, or a related research area, depending on your first degree."
        ),
        "salary": "About ₹2.5–7 lakh per year",
    },
    "practical": {
        "label": "Hands-on and vocational learning",
        "keywords": (
            "polytechnic", "iti", "vocation", "vocational", "engineering", "nursing",
        ),
        "scope": (
            "Skilled technical, service, and operations roles. Apprenticeships, hands-on practice, "
            "trade certification, and local employer needs are important."
        ),
        "higher_study": (
            "Explore advanced trade certificates, apprenticeships, related diplomas, and eligible "
            "lateral-entry degree routes. Confirm progression rules with the institution."
        ),
        "salary": "About ₹2–6 lakh per year",
    },
}

PATHWAY_CHOICES = tuple(
    (key, guidance["label"]) for key, guidance in PATHWAY_GUIDANCE.items()
)
STUDY_STAGE_CHOICES = (
    ("class_10", "I am completing / have completed Class 10"),
    ("class_12", "I am completing / have completed Class 12"),
    ("graduate", "I already have a bachelor's degree"),
)
WORK_STYLE_CHOICES = (
    ("analytical", "Solving technical or numerical problems"),
    ("helping", "Supporting people's health or wellbeing"),
    ("organizing", "Organizing teams, money, or businesses"),
    ("creative", "Designing, making, or communicating ideas"),
    ("community", "Teaching or helping communities"),
    ("nature", "Working with food, nature, or the environment"),
    ("hands_on", "Building, repairing, or practical work"),
)
WORK_STYLE_PATHWAYS = {
    "analytical": ("technology", "business"),
    "helping": ("health", "people"),
    "organizing": ("business", "people"),
    "creative": ("creative", "technology"),
    "community": ("people", "health"),
    "nature": ("agriculture", "practical"),
    "hands_on": ("practical", "technology"),
}


def recommend_courses(area, stage, limit=5):
    guidance = PATHWAY_GUIDANCE[area]
    matches = []
    for course in Course.objects.filter(
        is_published=True,
        verification_status=Course.VerificationStatus.VERIFIED,
        information_source__gt="",
        last_verified_at__isnull=False,
    ):
        title = course.name.casefold()
        details = " ".join(
            (course.description, course.eligibility, *course.career_opportunities)
        ).casefold()
        title_score = sum(keyword in title for keyword in guidance["keywords"])
        details_score = sum(keyword in details for keyword in guidance["keywords"])
        score = title_score * 3 + details_score
        if not score:
            continue

        eligibility = course.eligibility.casefold()
        if stage == "class_10" and any(term in title or term in eligibility for term in (
            "class 10", "class 8", "polytechnic", "iti",
        )):
            score += 4
        elif stage == "class_12" and "class 12" in eligibility:
            score += 4
        elif stage == "graduate" and any(term in eligibility for term in (
            "bachelor", "graduate", "graduation",
        )):
            score += 4

        matches.append((score, course))

    matches.sort(key=lambda result: (-result[0], result[1].name))
    return [
        {"course": course, "salary": guidance["salary"]}
        for _, course in matches[:limit]
    ]


def match_pathways(area, work_style, stage):
    scores = {key: 0 for key in PATHWAY_GUIDANCE}
    scores[area] += 2
    for key in WORK_STYLE_PATHWAYS[work_style]:
        scores[key] += 2

    ranked_areas = sorted(
        scores,
        key=lambda key: (-scores[key], key != area, PATHWAY_GUIDANCE[key]["label"]),
    )
    return [
        {
            "key": key,
            "pathway": PATHWAY_GUIDANCE[key],
            "recommendations": recommend_courses(key, stage),
        }
        for key in ranked_areas[:2]
    ]
