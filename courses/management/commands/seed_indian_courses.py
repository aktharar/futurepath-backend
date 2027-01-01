import re

from django.core.management.base import BaseCommand
from django.db import transaction

from courses.models import Course, CourseStream


NCS = "https://www.ncs.gov.in/"
UGC = "https://www.ugc.gov.in/"
AICTE = "https://www.aicte-india.org/"
NMC = "https://nmc.org.in/"
INC = "https://www.indiannursingcouncil.org/"
PCI = "https://pci.gov.in/"
BCI = "https://www.barcouncilofindia.org/"
COA = "https://www.coa.gov.in/"
ICAR = "https://icar.org.in/"
NCTE = "https://ncte.gov.in/"
NCVET = "https://ncvet.gov.in/"
ICAI = "https://www.icai.org/"
ICSI = "https://www.icsi.edu/"
ICMAI = "https://icmai.in/"
NCHMCT = "https://nchm.gov.in/"

COMMON_ADMISSIONS = (
    "Admission may be merit-based, entrance-based, or through counselling. "
    "Eligibility and selection rules vary by institution, state, and year; "
    "check current official notices before applying."
)

SCIENCE_MARKERS = (
    "b.sc.", "b.e.", "b.tech", "m.sc.", "m.tech", "mca", "computer",
    "data science", "data analytics", "statistics", "engineering", "medicine", "medical",
    "nursing", "pharmacy", "dental", "ayurvedic", "homeopathic",
    "physiotherapy", "occupational therapy", "agriculture", "forestry",
    "horticulture", "fisheries", "food technology", "polytechnic", "iti",
    "biology", "botany", "zoology", "biotechnology", "microbiology",
    "biochemistry", "environmental science", "geology", "forensic science",
    "physics", "chemistry", "mathematics", "nutrition", "public health",
    "veterinary", "architecture",
)
COMMERCE_MARKERS = (
    "economics", "commerce", "b.com", "business", "management", "account", "finance",
    "financial", "banking", "insurance", "actuarial", "company secretary",
    "chartered accountancy", "cost and management", "mba", "bba", "bms",
    "logistics", "supply chain", "entrepreneurship",
)
HUMANITIES_MARKERS = (
    "b.a.", "m.a.", "english", "psychology", "sociology", "political science",
    "social work", "law", "laws", "design", "architecture", "fine arts", "journalism",
    "mass communication", "education", "philosophy", "history", "geography",
    "anthropology", "public administration", "international relations",
    "indian languages", "performing arts", "library", "linguistics",
    "film studies", "humanities", "hotel management", "archaeology",
)


def _course_streams(name):
    normalized_name = f" {re.sub(r'[^a-z0-9]+', ' ', name.casefold()).strip()} "

    def contains_marker(marker):
        normalized_marker = re.sub(r"[^a-z0-9]+", " ", marker.casefold()).strip()
        return f" {normalized_marker} " in normalized_name

    streams = []
    if any(contains_marker(marker) for marker in SCIENCE_MARKERS):
        streams.append(CourseStream.Code.SCIENCE)
    if any(contains_marker(marker) for marker in COMMERCE_MARKERS):
        streams.append(CourseStream.Code.COMMERCE)
    if any(contains_marker(marker) for marker in HUMANITIES_MARKERS):
        streams.append(CourseStream.Code.HUMANITIES)
    if " bachelor of vocation " in normalized_name:
        streams = [choice[0] for choice in CourseStream.Code.choices]
    if not streams:
        raise ValueError(f"Course has no stream classification: {name}")
    return streams


def course(name, duration, eligibility, job_paths, source=NCS, admission=COMMON_ADMISSIONS):
    return {
        "name": name,
        "description": (
            f"{name} is offered by institutions across India in different formats "
            "and specializations. Compare the curriculum, recognition, and "
            "practical training offered by each institution."
        ),
        "duration": duration,
        "eligibility": eligibility,
        "admission_process": admission,
        "career_opportunities": job_paths,
        "information_source": source,
        "streams": _course_streams(name),
    }


INDIAN_COURSES = (
    course(
        "B.E. / B.Tech - Computer Science and Engineering",
        "Typically 4 years",
        "Usually Class 12 with Mathematics and Physics; exact subject and marks rules vary.",
        [
            "Graduate engineer trainee → software developer → senior engineer or engineering lead",
            "Junior data analyst → data engineer or data scientist → analytics lead",
            "Cloud / DevOps engineer → platform engineer → cloud architect",
        ],
        AICTE,
    ),
    course(
        "B.E. / B.Tech - Information Technology",
        "Typically 4 years",
        "Usually Class 12 with Mathematics and Physics; exact subject and marks rules vary.",
        [
            "IT support / systems trainee → systems engineer → IT infrastructure lead",
            "Software developer → senior developer → technical lead",
            "Cybersecurity analyst → security engineer → security consultant",
        ],
        AICTE,
    ),
    course(
        "B.E. / B.Tech - Electronics and Communication Engineering",
        "Typically 4 years",
        "Usually Class 12 with Mathematics and Physics; exact subject and marks rules vary.",
        [
            "Graduate engineer trainee → electronics design engineer → hardware lead",
            "Network / telecom engineer → network specialist → telecom architect",
            "Embedded systems engineer → senior embedded engineer → systems architect",
        ],
        AICTE,
    ),
    course(
        "B.E. / B.Tech - Electrical Engineering",
        "Typically 4 years",
        "Usually Class 12 with Mathematics and Physics; exact subject and marks rules vary.",
        [
            "Graduate engineer trainee → electrical design engineer → project engineer",
            "Power systems engineer → grid / renewable-energy specialist → project lead",
            "Automation engineer → controls specialist → industrial automation lead",
        ],
        AICTE,
    ),
    course(
        "B.E. / B.Tech - Mechanical Engineering",
        "Typically 4 years",
        "Usually Class 12 with Mathematics and Physics; exact subject and marks rules vary.",
        [
            "Graduate engineer trainee → design / manufacturing engineer → plant engineer",
            "Quality engineer → process improvement specialist → operations manager",
            "Maintenance engineer → reliability engineer → maintenance lead",
        ],
        AICTE,
    ),
    course(
        "B.E. / B.Tech - Civil Engineering",
        "Typically 4 years",
        "Usually Class 12 with Mathematics and Physics; exact subject and marks rules vary.",
        [
            "Site engineer → project engineer → construction project manager",
            "Structural design trainee → structural engineer → design consultant",
            "Quantity surveyor → contracts engineer → project controls lead",
        ],
        AICTE,
    ),
    course(
        "B.E. / B.Tech - Chemical Engineering",
        "Typically 4 years",
        "Usually Class 12 with Mathematics, Physics, and Chemistry; requirements vary.",
        [
            "Graduate process trainee → process engineer → plant operations lead",
            "Quality-control analyst → process / safety specialist → quality manager",
            "Research assistant → process development engineer → technical specialist",
        ],
        AICTE,
    ),
    course(
        "B.Tech - Artificial Intelligence and Data Science",
        "Typically 4 years",
        "Usually Class 12 with Mathematics; subject combinations and selection rules vary.",
        [
            "Data analyst → machine-learning engineer → AI engineering lead",
            "Junior data scientist → data scientist → applied research specialist",
            "Business intelligence analyst → analytics engineer → analytics manager",
        ],
        AICTE,
    ),
    course(
        "Bachelor of Computer Applications (BCA)",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; Mathematics requirements vary by institution.",
        [
            "Junior application developer → software developer → technical lead",
            "IT support analyst → systems administrator → IT operations lead",
            "Web developer → full-stack developer → engineering lead",
        ],
        UGC,
    ),
    course(
        "B.Sc. Computer Science",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; Mathematics or Computer Science may be required.",
        [
            "Junior software developer → software engineer → technical lead",
            "IT support analyst → systems analyst → systems consultant",
            "Research assistant → postgraduate study → computing researcher",
        ],
        UGC,
    ),
    course(
        "B.Sc. Data Science",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; Mathematics is commonly required.",
        [
            "Data technician / analyst → data scientist → analytics lead",
            "Business intelligence analyst → analytics engineer → data product specialist",
            "Research assistant → postgraduate study → data science researcher",
        ],
        UGC,
    ),
    course(
        "B.Sc. Statistics",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent with Mathematics or Statistics, as required by the institution.",
        [
            "Statistical assistant → statistician / data analyst → analytics specialist",
            "Research data assistant → biostatistics or market-research analyst → research lead",
            "Actuarial analyst trainee → actuarial analyst → qualified actuary (with further exams)",
        ],
        UGC,
    ),
    course(
        "Diploma in Engineering (Polytechnic)",
        "Typically 3 years after Class 10; lateral-entry routes vary",
        "Usually Class 10 or equivalent with required Mathematics and Science subjects.",
        [
            "Engineering technician → junior engineer / supervisor → maintenance or site supervisor",
            "CAD technician → design technician → engineering design specialist",
            "Diploma holder → lateral entry to a related degree, subject to current rules",
        ],
        AICTE,
    ),
    course(
        "Industrial Training Institute (ITI) Trade Certificate",
        "Commonly 1-2 years, depending on trade",
        "Eligibility usually begins at Class 8 or Class 10 and differs by trade.",
        [
            "Trade apprentice → skilled technician → senior technician / workshop supervisor",
            "Electrician / fitter / machinist → licensed or certified specialist where required",
            "Skilled trade worker → self-employment or small-enterprise owner",
        ],
        NCVET,
    ),
    course(
        "Bachelor of Vocation (B.Voc.)",
        "Typically 3 years, depending on institution and qualification structure",
        "Usually Class 12 or equivalent; entry requirements vary by vocational specialization.",
        [
            "Trainee in the chosen trade → skilled practitioner → team supervisor",
            "Operations assistant → domain specialist → service / operations manager",
            "Skilled practitioner → advanced certification → trainer or entrepreneur",
        ],
        UGC,
    ),
    course(
        "Bachelor of Architecture (B.Arch.)",
        "Typically 5 years",
        "Class 12 with required subjects and a recognized aptitude / entrance route; current rules apply.",
        [
            "Architectural assistant → architect after applicable registration → project architect",
            "BIM / CAD technician → BIM coordinator → digital-design specialist",
            "Urban-design or planning assistant → planning professional with further study",
        ],
        COA,
    ),
    course(
        "Bachelor of Design (B.Des.)",
        "Typically 4 years, depending on institution",
        "Class 12 or equivalent; portfolio, aptitude tests, and subject rules vary.",
        [
            "Junior designer → product / communication / fashion designer → design lead",
            "UX design trainee → UX / interaction designer → design strategist",
            "Design researcher → service designer → design research lead",
        ],
        UGC,
    ),
    course(
        "Bachelor of Medicine and Bachelor of Surgery (MBBS)",
        "Typically 5.5 years including internship; verify current regulations",
        "Class 12 with required Biology, Physics, and Chemistry subjects and current eligibility rules.",
        [
            "Medical graduate → compulsory internship and registration → medical officer",
            "Medical officer → postgraduate medical training → specialist doctor",
            "Clinical medical officer → public-health training → public-health professional",
        ],
        NMC,
        "Admission is through NEET-UG and the applicable counselling process under current rules. "
        "Confirm eligibility, college recognition, internship, and registration requirements with NMC "
        "and the official counselling authorities.",
    ),
    course(
        "Bachelor of Dental Surgery (BDS)",
        "Typically 5 years including internship; verify current regulations",
        "Class 12 with required Biology, Physics, and Chemistry subjects and current eligibility rules.",
        [
            "Dental graduate → internship and registration → general dental practitioner",
            "Dental practitioner → postgraduate dental training → dental specialist",
            "Dental officer → community / public-health experience → oral-health program lead",
        ],
        NMC,
    ),
    course(
        "Bachelor of Ayurvedic Medicine and Surgery (BAMS)",
        "Typically 5.5 years including internship; verify current regulations",
        "Class 12 science subjects and other requirements under current national and state rules.",
        [
            "Graduate → internship and applicable registration → Ayurveda practitioner",
            "Practitioner → postgraduate specialization → specialist / academic role",
            "Clinical experience → wellness or public-health services → program or clinic lead",
        ],
        NMC,
    ),
    course(
        "Bachelor of Homeopathic Medicine and Surgery (BHMS)",
        "Typically 5.5 years including internship; verify current regulations",
        "Class 12 science subjects and other requirements under current national and state rules.",
        [
            "Graduate → internship and applicable registration → homeopathy practitioner",
            "Practitioner → postgraduate specialization → specialist / academic role",
            "Clinical experience → community-health or clinic management roles",
        ],
        NMC,
    ),
    course(
        "B.Sc. Nursing",
        "Typically 4 years; verify current council and institution rules",
        "Class 12 with required science subjects and current nursing-council eligibility criteria.",
        [
            "Staff nurse after applicable registration → ward / clinical specialist → nurse manager",
            "Clinical nurse → postgraduate nursing study → educator or advanced-care role",
            "Community nurse → public-health experience → community-health program lead",
        ],
        INC,
    ),
    course(
        "General Nursing and Midwifery (GNM)",
        "Program duration and eligibility depend on current council rules",
        "Entry subjects and qualification requirements are set by current council and state rules.",
        [
            "Registered nursing professional → clinical experience → senior staff nurse",
            "Clinical nurse → specialty training → specialist nursing role",
            "Nursing experience → further study → educator or nursing supervisor",
        ],
        INC,
    ),
    course(
        "Bachelor of Pharmacy (B.Pharm.)",
        "Typically 4 years",
        "Class 12 with required Physics, Chemistry, and Biology or Mathematics subjects.",
        [
            "Pharmacy graduate → registration where required → community / hospital pharmacist",
            "Quality-control trainee → quality assurance / regulatory affairs specialist",
            "Medical sales representative → product specialist → product or sales manager",
        ],
        PCI,
    ),
    course(
        "Diploma in Pharmacy (D.Pharm.)",
        "Typically 2 years plus applicable practical training",
        "Class 12 with required science subjects; confirm current Pharmacy Council rules.",
        [
            "Pharmacy diploma holder → registration where required → pharmacy practice role",
            "Pharmacy assistant → dispensing / inventory specialist → pharmacy supervisor",
            "Further study through eligible entry routes → pharmacy degree and specialist roles",
        ],
        PCI,
    ),
    course(
        "Doctor of Pharmacy (Pharm.D.)",
        "Typically 6 years after Class 12; entry route affects duration",
        "Class 12 with required science subjects or eligible pharmacy qualification.",
        [
            "Pharm.D. graduate → registration where required → clinical pharmacy role",
            "Clinical pharmacist → therapeutic-area experience → medication-safety specialist",
            "Clinical research associate → clinical research specialist → trial / research manager",
        ],
        PCI,
    ),
    course(
        "Bachelor of Physiotherapy (BPT)",
        "Typically 4-4.5 years including internship; verify local rules",
        "Usually Class 12 with Biology and other required science subjects.",
        [
            "Physiotherapy intern → physiotherapist → senior / specialty physiotherapist",
            "Sports rehabilitation assistant → sports physiotherapist → performance specialist",
            "Clinical experience → rehabilitation-center lead or independent practice, subject to rules",
        ],
        UGC,
    ),
    course(
        "B.Sc. Medical Laboratory Technology (B.Sc. MLT)",
        "Typically 3-4 years, depending on institution and internship",
        "Usually Class 12 with Biology and required science subjects.",
        [
            "Laboratory technologist → senior technologist → laboratory supervisor",
            "Quality-control technologist → quality officer → laboratory quality manager",
            "Research laboratory assistant → clinical research technologist → research coordinator",
        ],
        UGC,
    ),
    course(
        "B.Sc. Medical Imaging Technology",
        "Typically 3-4 years, depending on institution and internship",
        "Usually Class 12 with required science subjects; confirm institute-specific eligibility.",
        [
            "Imaging technologist → senior modality technologist → imaging department supervisor",
            "Radiology assistant → modality specialist → imaging applications specialist",
            "Clinical experience → educator / application trainer with further qualifications",
        ],
        UGC,
    ),
    course(
        "Bachelor of Occupational Therapy (BOT)",
        "Typically 4-4.5 years including internship; verify local rules",
        "Usually Class 12 with Biology and other required science subjects.",
        [
            "Occupational therapy intern → occupational therapist → senior therapist",
            "Rehabilitation therapist → specialty practice → rehabilitation team lead",
            "Clinical experience → educator or community rehabilitation program coordinator",
        ],
        UGC,
    ),
    course(
        "B.Sc. Agriculture",
        "Typically 4 years",
        "Class 12 science or agriculture subjects as required by the institution and current rules.",
        [
            "Agriculture field assistant → agronomist / farm advisor → technical field lead",
            "Seed / input sales trainee → agriculture product specialist → territory manager",
            "Agriculture graduate → eligible recruitment exams → agricultural officer roles",
        ],
        ICAR,
    ),
    course(
        "B.Sc. Horticulture",
        "Typically 4 years",
        "Class 12 science or agriculture subjects as required by the institution.",
        [
            "Horticulture assistant → crop / nursery specialist → farm or nursery manager",
            "Protected-cultivation technician → horticulture consultant → project lead",
            "Postgraduate study → horticulture research or extension specialist",
        ],
        ICAR,
    ),
    course(
        "B.Sc. Forestry",
        "Typically 4 years",
        "Class 12 science or equivalent; subject requirements vary by institution.",
        [
            "Forest field assistant → forestry professional → forest / conservation project lead",
            "Biodiversity field researcher → conservation specialist → project manager",
            "Eligible recruitment examinations → forestry and allied public-service roles",
        ],
        ICAR,
    ),
    course(
        "Bachelor of Fisheries Science (B.F.Sc.)",
        "Typically 4 years",
        "Class 12 science subjects as required by the institution and current admission rules.",
        [
            "Fisheries field assistant → aquaculture / fisheries officer → farm manager",
            "Quality-control trainee → seafood processing specialist → quality manager",
            "Research assistant → fisheries research / extension specialist → project lead",
        ],
        ICAR,
    ),
    course(
        "B.Tech. / B.Sc. Food Technology",
        "Typically 3-4 years, depending on degree and institution",
        "Class 12 science subjects; exact subject rules vary by program.",
        [
            "Food laboratory trainee → food technologist → product development specialist",
            "Quality analyst → food safety / quality officer → quality manager",
            "Production trainee → food process engineer → plant operations lead",
        ],
        AICTE,
    ),
    course(
        "Bachelor of Commerce (B.Com.)",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; Mathematics / Accountancy requirements vary.",
        [
            "Accounts assistant → accountant → finance / accounts manager",
            "Audit assistant → audit associate → audit manager with required qualifications",
            "Banking operations associate → financial-services specialist → operations manager",
        ],
        UGC,
    ),
    course(
        "Bachelor of Business Administration (BBA)",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; entrance tests and subject rules vary.",
        [
            "Management trainee → business operations analyst → operations manager",
            "Sales / marketing associate → account manager → marketing or sales lead",
            "HR assistant → HR generalist → people operations manager",
        ],
        UGC,
    ),
    course(
        "Bachelor of Management Studies (BMS)",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; selection rules vary by university.",
        [
            "Business analyst trainee → management analyst → strategy / operations lead",
            "Project coordinator → project manager → program manager with experience",
            "Marketing associate → brand executive → brand manager",
        ],
        UGC,
    ),
    course(
        "B.A. Economics",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; Mathematics requirements vary by university.",
        [
            "Research assistant → economic / policy analyst → research lead",
            "Data / market analyst → senior analyst → consulting or strategy specialist",
            "Postgraduate study → economist or academic / research career",
        ],
        UGC,
    ),
    course(
        "Chartered Accountancy (CA)",
        "Variable; depends on entry route, examinations, and practical training",
        "Entry after Class 12 or through eligible graduate routes under current ICAI rules.",
        [
            "Trainee → qualified chartered accountant → audit / assurance manager",
            "Finance analyst → tax / corporate finance specialist → finance controller",
            "Qualified CA → partner, finance leader, consultant, or independent practice",
        ],
        ICAI,
        "Follow the current ICAI registration, examination, and practical-training scheme. "
        "Entry routes and requirements can change; use ICAI notices.",
    ),
    course(
        "Company Secretary (CS)",
        "Variable; depends on entry route, examinations, and training",
        "Entry routes after Class 12 or graduation are governed by current ICSI rules.",
        [
            "Company-secretarial trainee → qualified company secretary → compliance lead",
            "Governance / compliance associate → legal compliance specialist → governance manager",
            "Qualified CS → company secretary, governance consultant, or independent practice",
        ],
        ICSI,
        "Follow the current ICSI registration, examination, and training requirements; "
        "check ICSI notices for eligibility and exemptions.",
    ),
    course(
        "Cost and Management Accountancy (CMA)",
        "Variable; depends on entry route, examinations, and practical training",
        "Entry routes and exemptions are governed by current ICMAI rules.",
        [
            "Costing trainee → cost accountant → cost / management accounting lead",
            "Finance analyst → budgeting / performance specialist → finance manager",
            "Qualified CMA → controller, consultant, or independent professional practice",
        ],
        ICMAI,
        "Follow the current ICMAI registration, examination, and practical-training requirements.",
    ),
    course(
        "Master of Business Administration (MBA)",
        "Typically 2 years; program formats vary",
        "Usually a bachelor's degree; entrance and work-experience criteria vary by institute.",
        [
            "Management trainee → functional specialist → team / business-unit manager",
            "Business analyst → strategy consultant → engagement / practice lead",
            "Product or marketing associate → product / brand manager → business leader",
        ],
        UGC,
    ),
    course(
        "Master of Commerce (M.Com.)",
        "Typically 2 years",
        "Usually a bachelor's degree in Commerce or a related field; university rules vary.",
        [
            "Accounts / finance associate → senior accountant → finance manager",
            "Tax / audit assistant → specialist analyst → audit or tax manager",
            "Postgraduate study → lecturer / researcher where eligibility rules are met",
        ],
        UGC,
    ),
    course(
        "B.A. LL.B. (Integrated Law)",
        "Typically 5 years",
        "Class 12 or equivalent; law entrance and university requirements vary.",
        [
            "Law graduate → enrolment with the relevant State Bar Council → advocate",
            "Legal researcher / associate → practising lawyer → partner or independent counsel",
            "Legal / compliance trainee → in-house counsel → legal or compliance lead",
        ],
        BCI,
    ),
    course(
        "Bachelor of Laws (LL.B.)",
        "Typically 3 years after a bachelor's degree",
        "A bachelor's degree and other current university / Bar Council requirements.",
        [
            "Law graduate → enrolment with the relevant State Bar Council → advocate",
            "Junior legal associate → specialist lawyer → partner or independent practice",
            "Compliance analyst → legal counsel → corporate compliance lead",
        ],
        BCI,
    ),
    course(
        "Master of Laws (LL.M.)",
        "Typically 1-2 years, depending on institution",
        "Usually an LL.B. or equivalent law degree; university rules vary.",
        [
            "Legal researcher → subject-matter specialist → policy / research lead",
            "Law graduate → specialist legal practice → senior counsel / partner with experience",
            "Postgraduate law study → academic or legal research career, subject to eligibility",
        ],
        BCI,
    ),
    course(
        "B.A. Psychology",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; Psychology may or may not be required previously.",
        [
            "Research assistant → psychology postgraduate study → research professional",
            "HR assistant → people / organizational development specialist → HR manager",
            "Further accredited study and supervised practice → eligible psychology roles",
        ],
        UGC,
    ),
    course(
        "B.A. English",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; language and admission requirements vary by university.",
        [
            "Editorial assistant → editor / content writer → editorial lead",
            "Communications assistant → corporate communications specialist → communications manager",
            "Postgraduate study → teacher, researcher, or academic where eligibility is met",
        ],
        UGC,
    ),
    course(
        "B.A. Political Science",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; university selection rules vary.",
        [
            "Policy research assistant → policy analyst → research / program lead",
            "Program assistant → development-sector project officer → program manager",
            "Further study or eligible examinations → teaching, research, or public-service pathways",
        ],
        UGC,
    ),
    course(
        "B.A. Sociology",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; university selection rules vary.",
        [
            "Field investigator → social research associate → research coordinator",
            "Community program assistant → social development officer → program manager",
            "Postgraduate study → academic, research, or social-policy roles",
        ],
        UGC,
    ),
    course(
        "Bachelor of Journalism and Mass Communication (BJMC)",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; language, aptitude, and portfolio requirements vary.",
        [
            "Reporting / production assistant → journalist or producer → editor / producer lead",
            "Content writer → digital content strategist → editorial lead",
            "Public-relations executive → communications specialist → PR / communications manager",
        ],
        UGC,
    ),
    course(
        "Bachelor of Social Work (BSW)",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; fieldwork and admission requirements vary.",
        [
            "Community outreach worker → social-work professional → program coordinator",
            "Casework assistant → social-service specialist → service / project manager",
            "Postgraduate social-work study → specialist practice or research roles",
        ],
        UGC,
    ),
    course(
        "Master of Social Work (MSW)",
        "Typically 2 years",
        "Usually a bachelor's degree; fieldwork and university-specific requirements apply.",
        [
            "Social-work practitioner → specialist / supervisor → program manager",
            "Monitoring and evaluation assistant → development-sector analyst → MEL lead",
            "Community program officer → project manager → social-impact program director",
        ],
        UGC,
    ),
    course(
        "Bachelor of Education (B.Ed.)",
        "Typically 2 years after a bachelor's degree; verify current rules",
        "A bachelor's degree and current NCTE / state / university eligibility criteria.",
        [
            "Teacher-training candidate → eligible school teacher after required selection steps",
            "Classroom teacher → subject coordinator → academic coordinator",
            "Further study → teacher educator or education researcher where eligible",
        ],
        NCTE,
    ),
    course(
        "Integrated B.Sc.-B.Ed. / ITEP",
        "Typically 4 years where offered; verify current program availability",
        "Class 12 or equivalent; subject combination and selection criteria vary.",
        [
            "Integrated teacher-education graduate → eligible school teaching roles",
            "Classroom teacher → subject / academic coordinator → school leadership",
            "Further study → teacher education, curriculum design, or education research",
        ],
        NCTE,
    ),
    course(
        "Bachelor of Hotel Management (BHM)",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; entrance and practical-training requirements vary.",
        [
            "Hotel operations trainee → department supervisor → hotel operations manager",
            "Food and beverage trainee → outlet manager → hospitality operations lead",
            "Front-office associate → guest-services manager → hotel general manager with experience",
        ],
        NCHMCT,
    ),
    course(
        "Bachelor of Fine Arts (BFA)",
        "Typically 3-4 years, depending on specialization and institution",
        "Class 12 or equivalent; portfolio, practical test, or aptitude requirements vary.",
        [
            "Junior artist / designer → independent creative professional → art director",
            "Illustration or animation assistant → specialist artist → creative lead",
            "Studio assistant → visual arts practitioner → studio owner or educator with further study",
        ],
        UGC,
    ),
    course(
        "Master of Technology (M.Tech.)",
        "Typically 2 years",
        "Usually a relevant engineering / technology bachelor's degree; entrance rules vary.",
        [
            "Graduate engineer → technical specialist → engineering lead",
            "Research assistant → doctoral study → academic or R&D researcher",
            "Design / process engineer → senior specialist → product or systems architect",
        ],
        AICTE,
    ),
    course(
        "Master of Computer Applications (MCA)",
        "Typically 2 years; eligibility and entry route vary",
        "Usually a bachelor's degree; Mathematics requirements depend on current program rules.",
        [
            "Software developer → senior application engineer → technical lead",
            "Systems analyst → solution architect → enterprise architect",
            "Data / cloud engineer → specialist engineer → platform or data engineering lead",
        ],
        UGC,
    ),
    course(
        "M.Sc. Data Science",
        "Typically 2 years",
        "A relevant bachelor's degree with required quantitative / computing background.",
        [
            "Data analyst → data scientist → analytics lead",
            "Machine-learning associate → ML engineer → applied AI specialist",
            "Research assistant → doctoral study → data science researcher",
        ],
        UGC,
    ),
    course(
        "M.A. Psychology",
        "Typically 2 years",
        "A bachelor's degree; Psychology prerequisites and professional eligibility vary.",
        [
            "Research assistant → psychology research specialist → research lead",
            "HR / behavioral analyst → organizational specialist → people / research lead",
            "Additional recognized training and supervised practice → eligible specialist roles",
        ],
        UGC,
    ),
    course(
        "Master of Public Health (MPH)",
        "Typically 1-2 years, depending on institution",
        "A relevant bachelor's degree; accepted disciplines vary by program.",
        [
            "Public-health program assistant → program officer → public-health manager",
            "Epidemiology / monitoring analyst → public-health specialist → technical lead",
            "Research coordinator → public-health researcher → research program lead",
        ],
        UGC,
    ),
    course(
        "Postgraduate Diploma in Data Analytics",
        "Commonly 6-18 months; provider and format vary",
        "A bachelor's degree is common; technical prerequisites differ by provider.",
        [
            "Reporting analyst → data analyst → business intelligence specialist",
            "Data operations associate → analytics engineer → data platform specialist",
            "Analytics trainee → domain data specialist → analytics consultant",
        ],
        NCS,
    ),
    course(
        "B.Sc. Mathematics",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent with Mathematics; subject and marks criteria vary.",
        [
            "Research or teaching assistant → postgraduate study → mathematics educator or researcher",
            "Junior quantitative analyst → statistician or data analyst → analytics specialist",
            "Actuarial trainee → actuarial analyst → qualified actuary after required exams",
        ],
        UGC,
    ),
    course(
        "B.Sc. Physics",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent with Physics and Mathematics as required by the institution.",
        [
            "Laboratory assistant → instrumentation or testing specialist → lab lead",
            "Research assistant → M.Sc. / doctoral study → physicist or academic",
            "Technical support trainee → scientific equipment specialist → applications engineer",
        ],
        UGC,
    ),
    course(
        "B.Sc. Chemistry",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent with Chemistry and other required science subjects.",
        [
            "Laboratory technician → quality-control analyst → laboratory supervisor",
            "Research assistant → postgraduate specialization → research scientist",
            "Production trainee → process or safety specialist → chemical operations lead",
        ],
        UGC,
    ),
    course(
        "B.Sc. Biology",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent with Biology and required science subjects.",
        [
            "Laboratory assistant → biological science technician → lab coordinator",
            "Research assistant → postgraduate study → life-science researcher",
            "Field technician → conservation or ecology specialist → project officer",
        ],
        UGC,
    ),
    course(
        "B.Sc. Botany",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent with Biology or other required science subjects.",
        [
            "Botany lab assistant → plant science technician → laboratory coordinator",
            "Field assistant → conservation or ecology specialist → project officer",
            "Research assistant → postgraduate study → plant science researcher",
        ],
        UGC,
    ),
    course(
        "B.Sc. Zoology",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent with Biology or other required science subjects.",
        [
            "Laboratory assistant → zoology technician → lab coordinator",
            "Field assistant → wildlife or conservation specialist → project officer",
            "Research assistant → postgraduate study → zoology researcher",
        ],
        UGC,
    ),
    course(
        "B.Sc. Biotechnology",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent with required Biology, Chemistry, and other science subjects.",
        [
            "Biotechnology lab trainee → research or quality analyst → lab specialist",
            "Production assistant → bioprocess technician → biomanufacturing supervisor",
            "Research assistant → M.Sc. / doctoral study → biotechnology researcher",
        ],
        UGC,
    ),
    course(
        "B.Sc. Microbiology",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent with Biology and required science subjects.",
        [
            "Microbiology lab assistant → quality-control microbiologist → lab supervisor",
            "Clinical lab trainee → diagnostic microbiology specialist → laboratory lead",
            "Research assistant → postgraduate study → microbiology researcher",
        ],
        UGC,
    ),
    course(
        "B.Sc. Biochemistry",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent with Biology, Chemistry, or other required science subjects.",
        [
            "Laboratory assistant → biochemical testing analyst → lab coordinator",
            "Research assistant → postgraduate specialization → biochemistry researcher",
            "Quality trainee → pharmaceutical or food testing specialist → quality lead",
        ],
        UGC,
    ),
    course(
        "B.Sc. Environmental Science",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; science subjects are commonly preferred.",
        [
            "Environmental field assistant → monitoring analyst → environmental specialist",
            "Sustainability trainee → reporting or compliance analyst → sustainability lead",
            "Research assistant → postgraduate study → environmental researcher",
        ],
        UGC,
    ),
    course(
        "B.Sc. Geology",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent with required science subjects; Mathematics may be required.",
        [
            "Field or lab assistant → geological technician → project geologist with further study",
            "Survey trainee → geospatial or exploration analyst → technical specialist",
            "Research assistant → postgraduate study → geoscience researcher",
        ],
        UGC,
    ),
    course(
        "B.Sc. Forensic Science",
        "Typically 3-4 years, depending on institution",
        "Class 12 science subjects are commonly required; verify institute-specific criteria.",
        [
            "Forensic lab trainee → evidence analyst → laboratory specialist",
            "Quality or compliance assistant → forensic documentation specialist → team lead",
            "Research assistant → postgraduate specialization → forensic science researcher",
        ],
        UGC,
    ),
    course(
        "B.Sc. Nutrition and Dietetics",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; required Biology and science subjects vary by institution.",
        [
            "Nutrition assistant → dietetics practitioner after applicable credentials → specialist",
            "Community nutrition trainee → public-health nutrition worker → program coordinator",
            "Food-service trainee → nutrition and wellness specialist → service lead",
        ],
        UGC,
    ),
    course(
        "B.Com. (Honours)",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; Mathematics and Accountancy requirements vary.",
        [
            "Accounts assistant → accountant → finance or accounts manager",
            "Audit trainee → audit associate → audit professional with required qualifications",
            "Banking operations associate → financial-services specialist → operations lead",
        ],
        UGC,
    ),
    course(
        "B.Com. Accounting and Finance",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; Mathematics and Accountancy requirements vary.",
        [
            "Accounts trainee → finance analyst → financial planning specialist",
            "Audit assistant → audit associate → audit manager with required qualifications",
            "Tax assistant → tax analyst → tax professional with applicable credentials",
        ],
        UGC,
    ),
    course(
        "B.Com. Banking and Insurance",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; subject and entrance requirements vary by institution.",
        [
            "Banking operations trainee → banking associate → branch or operations lead",
            "Insurance support associate → claims or underwriting analyst → specialist",
            "Finance service assistant → risk or compliance analyst → financial-services lead",
        ],
        UGC,
    ),
    course(
        "B.Com. Computer Applications",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; Mathematics and computer-subject rules vary.",
        [
            "Accounts systems assistant → business systems analyst → finance systems specialist",
            "Junior application support associate → software or ERP support analyst → systems lead",
            "Reporting assistant → data and finance analyst → business intelligence specialist",
        ],
        UGC,
    ),
    course(
        "Bachelor of Financial Markets",
        "Typically 3 years, depending on institution",
        "Class 12 or equivalent; Mathematics and entrance requirements vary by institution.",
        [
            "Financial operations trainee → investment operations analyst → operations specialist",
            "Market research assistant → securities or portfolio analyst with required credentials",
            "Compliance trainee → financial compliance analyst → risk and compliance lead",
        ],
        UGC,
    ),
    course(
        "BBA Business Analytics",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; Mathematics, entrance, and selection rules vary.",
        [
            "Business reporting assistant → business analyst → analytics consultant",
            "Operations trainee → process analyst → business operations manager",
            "Marketing associate → customer insights analyst → analytics or marketing lead",
        ],
        UGC,
    ),
    course(
        "Bachelor of Actuarial Science",
        "Typically 3 years, depending on institution",
        "Class 12 or equivalent with strong Mathematics; professional exam routes vary.",
        [
            "Actuarial trainee → actuarial analyst → qualified actuary after required exams",
            "Risk analyst assistant → insurance risk specialist → risk manager",
            "Statistical analyst → pricing specialist → actuarial or analytics lead",
        ],
        UGC,
    ),
    course(
        "BBA Logistics and Supply Chain Management",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; entrance and subject requirements vary.",
        [
            "Logistics coordinator → supply-chain analyst → logistics manager",
            "Procurement assistant → sourcing specialist → procurement lead",
            "Warehouse operations trainee → inventory planner → operations manager",
        ],
        UGC,
    ),
    course(
        "B.A. History",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; admission and subject requirements vary by university.",
        [
            "Research assistant → postgraduate study → historian or academic",
            "Museum or archive assistant → collections specialist → heritage program lead",
            "Content or documentation assistant → editor or researcher → publishing specialist",
        ],
        UGC,
    ),
    course(
        "B.A. Geography",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; Geography or related subjects may be helpful.",
        [
            "Mapping assistant → GIS analyst with technical training → geospatial specialist",
            "Field researcher → planning or environment analyst → project specialist",
            "Research assistant → postgraduate study → geography researcher or educator",
        ],
        UGC,
    ),
    course(
        "B.A. Philosophy",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; admission and subject requirements vary by university.",
        [
            "Research or teaching assistant → postgraduate study → philosophy educator or researcher",
            "Editorial assistant → policy or research analyst → communications specialist",
            "Content associate → ethics or public-policy researcher → specialist with further study",
        ],
        UGC,
    ),
    course(
        "B.A. Anthropology",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; admission and subject requirements vary by university.",
        [
            "Field research assistant → social research analyst → research coordinator",
            "Community program assistant → development specialist → program manager",
            "Research assistant → postgraduate study → anthropologist or academic",
        ],
        UGC,
    ),
    course(
        "B.A. Public Administration",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; admission and subject requirements vary by university.",
        [
            "Program assistant → public administration analyst → program officer",
            "Policy research assistant → policy analyst → policy specialist",
            "Civil-service aspirant → postgraduate study or examinations → eligible public-service roles",
        ],
        UGC,
    ),
    course(
        "B.A. International Relations",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; language, writing, and admission requirements vary.",
        [
            "Research assistant → international affairs analyst → policy researcher",
            "Program coordinator → development or trade specialist → program manager",
            "Editorial assistant → global affairs writer or researcher → communications specialist",
        ],
        UGC,
    ),
    course(
        "B.A. Hindi and Indian Languages",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; language availability and entry requirements vary by university.",
        [
            "Language tutor → language educator with required qualifications → academic",
            "Editorial assistant → translator or content specialist → publishing lead",
            "Research assistant → postgraduate study → language or literature researcher",
        ],
        UGC,
    ),
    course(
        "Bachelor of Performing Arts",
        "Typically 3-4 years, depending on specialization and institution",
        "Class 12 or equivalent; auditions, practical tests, and portfolios may be required.",
        [
            "Performing arts student → performer or production assistant → independent artist",
            "Production trainee → stage or event coordinator → production manager",
            "Arts educator assistant → qualified instructor with required training → program lead",
        ],
        UGC,
    ),
    course(
        "Bachelor of Library and Information Science",
        "Typically 1 year after a bachelor's degree; check university rules",
        "Usually a bachelor's degree; minimum marks and admission criteria vary.",
        [
            "Library assistant → information professional → librarian with required qualifications",
            "Digital archive assistant → metadata or records specialist → information manager",
            "Research support assistant → knowledge services specialist → academic librarian",
        ],
        UGC,
    ),
    course(
        "B.A. Linguistics",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; language and admission requirements vary by university.",
        [
            "Language research assistant → linguistic data analyst → language technology specialist",
            "Editorial or translation assistant → language specialist → localization lead",
            "Research assistant → postgraduate study → linguist or academic",
        ],
        UGC,
    ),
    course(
        "B.A. Film and Media Studies",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; portfolio, aptitude, and practical requirements vary.",
        [
            "Production assistant → media researcher or editor → production specialist",
            "Content assistant → media writer or producer → creative lead",
            "Research assistant → postgraduate study → media researcher or educator",
        ],
        UGC,
    ),
    course(
        "Bachelor of Elementary Education (B.El.Ed.)",
        "Typically 4 years",
        "Class 12 or equivalent; subject and admission requirements vary by university.",
        [
            "Teacher trainee → eligible elementary educator after required credentials → lead teacher",
            "Education program assistant → curriculum support specialist → program coordinator",
            "Teaching experience → postgraduate education study → teacher educator where eligible",
        ],
        NCTE,
    ),
    course(
        "B.A. Liberal Arts",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; subject combinations and admission requirements vary.",
        [
            "Research assistant → postgraduate study → researcher or academic",
            "Communications assistant → policy, media, or content specialist → program lead",
            "Program associate → development or community specialist → project manager",
        ],
        UGC,
    ),
    course(
        "B.Tech. Biotechnology",
        "Typically 4 years",
        "Usually Class 12 with Mathematics, Physics, and Chemistry; subject rules vary.",
        [
            "Bioprocess trainee → biotechnology engineer → biomanufacturing specialist",
            "Research assistant → postgraduate study → biotechnology researcher",
            "Quality analyst → validation specialist → regulated-industry quality lead",
        ],
        AICTE,
    ),
    course(
        "B.Tech. Aerospace Engineering",
        "Typically 4 years",
        "Usually Class 12 with Mathematics and Physics; entrance and marks rules vary.",
        [
            "Graduate engineer trainee → aerospace design engineer → systems specialist",
            "Testing assistant → flight or propulsion test engineer → test lead",
            "Research assistant → postgraduate specialization → aerospace researcher",
        ],
        AICTE,
    ),
    course(
        "B.Tech. Biomedical Engineering",
        "Typically 4 years",
        "Usually Class 12 with Mathematics and Physics; Biology requirements vary by program.",
        [
            "Clinical engineering trainee → medical equipment engineer → service lead",
            "Product support associate → biomedical product specialist → product manager",
            "Research assistant → postgraduate specialization → biomedical researcher",
        ],
        AICTE,
    ),
    course(
        "Bachelor of Veterinary Science and Animal Husbandry (B.V.Sc. & A.H.)",
        "Typically 5.5 years including internship; verify current regulations",
        "Class 12 science subjects and current veterinary-council / counselling rules apply.",
        [
            "Veterinary student → internship and registration → veterinary practitioner",
            "Livestock field assistant → veterinary officer after required qualification → field specialist",
            "Clinical experience → postgraduate specialization → veterinary specialist or researcher",
        ],
        ICAR,
    ),
    course(
        "M.Sc. Physics",
        "Typically 2 years",
        "A relevant bachelor's degree with required Physics and Mathematics coursework.",
        [
            "Laboratory or research assistant → physicist after postgraduate study → research lead",
            "Instrumentation analyst → technical specialist → scientific applications lead",
            "Teaching assistant → further qualifying study → eligible lecturer or academic",
        ],
        UGC,
    ),
    course(
        "M.Sc. Chemistry",
        "Typically 2 years",
        "A relevant bachelor's degree with Chemistry; university prerequisites vary.",
        [
            "Research assistant → chemist or analytical specialist → research lead",
            "Quality-control analyst → laboratory specialist → quality manager",
            "Process trainee → chemical operations specialist → technical lead",
        ],
        UGC,
    ),
    course(
        "M.Sc. Mathematics",
        "Typically 2 years",
        "A relevant bachelor's degree with Mathematics; university prerequisites vary.",
        [
            "Research assistant → mathematician or academic after further study → research lead",
            "Quantitative analyst → statistical or data specialist → analytics lead",
            "Actuarial trainee → actuarial analyst → qualified actuary after required exams",
        ],
        UGC,
    ),
    course(
        "M.Sc. Biotechnology",
        "Typically 2 years",
        "A relevant bachelor's degree in life sciences or a related subject; criteria vary.",
        [
            "Research assistant → biotechnology scientist after further study → research lead",
            "Bioprocess analyst → production specialist → biomanufacturing lead",
            "Quality analyst → regulatory or validation specialist → compliance lead",
        ],
        UGC,
    ),
    course(
        "M.Sc. Environmental Science",
        "Typically 2 years",
        "A relevant bachelor's degree; accepted subjects vary by university.",
        [
            "Environmental analyst → assessment or compliance specialist → project lead",
            "Sustainability associate → environmental reporting specialist → sustainability manager",
            "Research assistant → environmental researcher after further study → research lead",
        ],
        UGC,
    ),
    course(
        "B.Com. Corporate Secretaryship",
        "Typically 3 years, depending on institution",
        "Class 12 or equivalent; subject and university eligibility rules vary.",
        [
            "Corporate compliance assistant → governance associate → compliance lead",
            "Company secretarial trainee → eligible company secretary after ICSI requirements → governance specialist",
            "Legal operations assistant → corporate records specialist → governance manager",
        ],
        ICSI,
    ),
    course(
        "B.Com. Taxation",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; Mathematics and Accountancy requirements vary.",
        [
            "Tax assistant → tax analyst → tax consultant with applicable credentials",
            "Accounts trainee → indirect-tax or compliance associate → finance specialist",
            "Audit assistant → audit associate → audit professional with required qualifications",
        ],
        UGC,
    ),
    course(
        "B.Com. E-Commerce",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; subject and admission rules vary by institution.",
        [
            "E-commerce operations assistant → marketplace analyst → digital commerce lead",
            "Online sales associate → category specialist → category manager",
            "Business reporting assistant → e-commerce analyst → business intelligence specialist",
        ],
        UGC,
    ),
    course(
        "BBA Marketing Management",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; entrance and selection requirements vary.",
        [
            "Marketing assistant → campaign or brand executive → marketing manager",
            "Sales associate → account manager → sales lead",
            "Market research assistant → consumer insights analyst → research manager",
        ],
        UGC,
    ),
    course(
        "BBA Human Resource Management",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; entrance and selection requirements vary.",
        [
            "HR assistant → HR generalist → people operations manager",
            "Recruitment coordinator → talent acquisition specialist → recruitment lead",
            "Learning coordinator → training specialist → learning and development manager",
        ],
        UGC,
    ),
    course(
        "BBA International Business",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; language and entrance requirements vary.",
        [
            "Export operations assistant → trade documentation specialist → export manager",
            "International business analyst → market-entry specialist → regional manager",
            "Procurement trainee → global sourcing analyst → supply-chain lead",
        ],
        UGC,
    ),
    course(
        "Bachelor of Business Economics (BBE)",
        "Typically 3 years, depending on institution",
        "Class 12 or equivalent; Mathematics and entrance-test requirements vary.",
        [
            "Economic research assistant → business or policy analyst → research lead",
            "Market research associate → economic analyst → strategy specialist",
            "Data assistant → quantitative business analyst → analytics consultant",
        ],
        UGC,
    ),
    course(
        "B.A. Sanskrit",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; prior Sanskrit study may or may not be required.",
        [
            "Language tutor → qualified language educator → academic",
            "Editorial or translation assistant → Sanskrit language specialist → publishing lead",
            "Research assistant → postgraduate study → Sanskrit or literature researcher",
        ],
        UGC,
    ),
    course(
        "B.A. Urdu",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; language availability and entry requirements vary.",
        [
            "Language tutor → qualified language educator → academic",
            "Editorial assistant → translator or content specialist → publishing lead",
            "Research assistant → postgraduate study → Urdu language or literature researcher",
        ],
        UGC,
    ),
    course(
        "B.A. Archaeology",
        "Typically 3-4 years, depending on institution",
        "Class 12 or equivalent; History or related subjects may be helpful.",
        [
            "Fieldwork assistant → archaeological researcher after further study → project specialist",
            "Museum assistant → collections or heritage specialist → heritage program lead",
            "Research assistant → postgraduate study → archaeologist or academic",
        ],
        UGC,
    ),
    course(
        "M.A. English",
        "Typically 2 years",
        "A bachelor's degree; English prerequisites vary by university.",
        [
            "Editorial assistant → editor or content specialist → editorial lead",
            "Research assistant → postgraduate research → English literature academic",
            "Language educator trainee → eligible teacher with required credentials → educator",
        ],
        UGC,
    ),
    course(
        "M.A. History",
        "Typically 2 years",
        "A bachelor's degree; History prerequisites vary by university.",
        [
            "Research assistant → historian or academic after further study → research lead",
            "Museum or archive assistant → heritage specialist → collections manager",
            "Policy or content researcher → specialist writer → research editor",
        ],
        UGC,
    ),
    course(
        "M.A. Political Science",
        "Typically 2 years",
        "A bachelor's degree; university subject and admission requirements vary.",
        [
            "Policy research assistant → policy analyst → research or program lead",
            "Public affairs associate → governance specialist → policy manager",
            "Research assistant → doctoral study → political science academic",
        ],
        UGC,
    ),
    course(
        "Master of Education (M.Ed.)",
        "Typically 2 years; check current regulations",
        "Usually a recognized B.Ed. or equivalent; NCTE and university rules apply.",
        [
            "Experienced educator → curriculum specialist → academic coordinator",
            "Teacher trainer → education program specialist → teacher-education lead",
            "Education researcher → doctoral study → eligible academic or policy researcher",
        ],
        NCTE,
    ),
    course(
        "Master of Library and Information Science",
        "Typically 1-2 years, depending on institution",
        "Usually a bachelor's degree in Library and Information Science or an accepted equivalent.",
        [
            "Librarian → digital information specialist → library services manager",
            "Archive assistant → records and metadata specialist → information manager",
            "Research support professional → knowledge services lead → academic librarian",
        ],
        UGC,
    ),
)


class Command(BaseCommand):
    help = "Add a broad, review-marked Indian course catalog with typical job paths."

    def handle(self, *args, **options):
        created_count = 0
        existing_count = 0
        with transaction.atomic():
            streams = {
                code: CourseStream.objects.get_or_create(code=code)[0]
                for code, _ in CourseStream.Code.choices
            }
            for entry in INDIAN_COURSES:
                stream_codes = entry["streams"]
                course_defaults = {
                    key: value for key, value in entry.items() if key != "streams"
                }
                course_record, created = Course.objects.get_or_create(
                    name=entry["name"],
                    defaults={
                        **course_defaults,
                        "verification_status": Course.VerificationStatus.NEEDS_REVIEW,
                        "is_published": False,
                    },
                )
                course_record.streams.set(streams[code] for code in stream_codes)
                if created:
                    created_count += 1
                else:
                    existing_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Added {created_count} courses; left {existing_count} existing courses unchanged."
            )
        )
