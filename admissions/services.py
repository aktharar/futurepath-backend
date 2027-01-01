from decimal import Decimal, ROUND_HALF_UP

from students.models import StudentProfile


def assess_student_eligibility(profile, rules):
    rules = list(rules)
    if not rules:
        return {
            "status": "not_assessed",
            "explanation": (
                "No human-verified eligibility criteria are available for this course."
            ),
            "rule": None,
            "calculated_percentage": None,
        }

    if profile is None:
        return {
            "status": "insufficient_data",
            "explanation": "Complete your student profile before checking eligibility.",
            "rule": rules[0],
            "calculated_percentage": None,
        }

    applicable_rules = []
    needs_stream = False
    needs_academic_year = False
    for rule in rules:
        if rule.stream_id:
            if profile.stream == StudentProfile.Stream.UNDECIDED:
                needs_stream = True
                continue
            if profile.stream != rule.stream.code:
                continue
        if rule.academic_year:
            if not profile.academic_year:
                needs_academic_year = True
                continue
            if profile.academic_year != rule.academic_year:
                continue
        applicable_rules.append(rule)

    if not applicable_rules:
        if needs_stream or needs_academic_year:
            detail = (
                "Choose your Plus Two stream."
                if needs_stream
                else "Add your academic year to check this rule."
            )
            return {
                "status": "insufficient_data",
                "explanation": detail,
                "rule": rules[0],
                "calculated_percentage": None,
            }
        return {
            "status": "not_eligible",
            "explanation": (
                "Your submitted stream or academic year does not match the "
                "verified course criteria."
            ),
            "rule": rules[0],
            "calculated_percentage": None,
        }

    marks = {
        mark.subject.casefold(): mark
        for mark in profile.subject_marks.all()
    }
    incomplete = []
    failed_rules = []

    for rule in applicable_rules:
        required_subjects = rule.required_subjects
        if (
            not isinstance(required_subjects, list)
            or any(not isinstance(subject, str) or not subject.strip() for subject in required_subjects)
        ):
            return {
                "status": "not_assessed",
                "explanation": (
                    "The verified eligibility record is incomplete and requires "
                    "administrator review."
                ),
                "rule": rule,
                "calculated_percentage": None,
            }

        required_keys = [subject.strip().casefold() for subject in required_subjects]
        if rule.minimum_aggregate_percentage is not None and not required_keys:
            return {
                "status": "not_assessed",
                "explanation": (
                    "The verified minimum does not specify which subjects to use; "
                    "an administrator must clarify the criteria."
                ),
                "rule": rule,
                "calculated_percentage": None,
            }
        missing = [subject for subject in required_keys if subject not in marks]
        if missing:
            incomplete.append((rule, None))
            continue

        calculation_subjects = [marks[subject] for subject in required_keys]
        calculated_percentage = None
        if rule.minimum_aggregate_percentage is not None:
            if not calculation_subjects:
                incomplete.append((rule, None))
                continue
            total_marks = sum(
                (mark.marks_obtained for mark in calculation_subjects),
                Decimal("0"),
            )
            maximum_marks = sum(
                (mark.max_marks for mark in calculation_subjects),
                Decimal("0"),
            )
            if maximum_marks <= 0:
                incomplete.append((rule, None))
                continue
            calculated_percentage = (
                total_marks * Decimal("100") / maximum_marks
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if calculated_percentage < rule.minimum_aggregate_percentage:
                failed_rules.append((rule, calculated_percentage))
                continue

        if rule.additional_requirements:
            return {
                "status": "needs_manual_review",
                "explanation": (
                    "The recorded subject and marks checks pass, but the official "
                    "criteria include additional requirements that need manual review."
                ),
                "rule": rule,
                "calculated_percentage": calculated_percentage,
            }

        return {
            "status": "eligible",
            "explanation": (
                "The submitted stream, required subjects, and recorded marks meet "
                "the verified criteria shown."
            ),
            "rule": rule,
            "calculated_percentage": calculated_percentage,
        }

    if incomplete:
        rule, percentage = incomplete[0]
        return {
            "status": "insufficient_data",
            "explanation": (
                "Enter marks for all required subjects to check this verified rule."
            ),
            "rule": rule,
            "calculated_percentage": percentage,
        }

    rule, percentage = failed_rules[0]
    return {
        "status": "not_eligible",
        "explanation": (
            "The recorded aggregate percentage is below the verified minimum "
            "for the applicable criteria."
        ),
        "rule": rule,
        "calculated_percentage": percentage,
    }
