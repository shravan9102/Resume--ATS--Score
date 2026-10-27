
import re
from typing import List, Dict, Any, Optional

from backend.models.schemas import IssueDetail


def to_text(value: Any) -> str:
    """Safely convert strings, lists, dictionaries and other values to text."""
    if value is None:
        return ""

    if isinstance(value, str):
        return value

    if isinstance(value, (int, float, bool)):
        return str(value)

    if isinstance(value, list):
        parts = [to_text(item) for item in value]
        return "\n".join(part for part in parts if part.strip())

    if isinstance(value, dict):
        parts = []
        for key, item in value.items():
            text = to_text(item)
            if text.strip():
                parts.append(f"{key}: {text}")
        return "\n".join(parts)

    return str(value)


def analyze_issues(
    resume_text: str,
    parsed_resume: Dict,
    skills: List[str],
    projects: List[Dict],
    action_verbs: List[str],
    skill_validation: Dict,
    scores: Dict,
    contact_info: Optional[Dict] = None,
) -> List[IssueDetail]:

    detected: List[IssueDetail] = []

    # Normalize structured fields safely.
    experience_data = parsed_resume.get("experience") or []
    education_data = parsed_resume.get("education") or []
    project_data = parsed_resume.get("projects") or []

    if not isinstance(experience_data, list):
        experience_data = [experience_data]
    if not isinstance(education_data, list):
        education_data = [education_data]
    if not isinstance(project_data, list):
        project_data = [project_data]

    exp_entries = [
        e for e in experience_data if isinstance(e, dict)
    ]
    edu_entries = [
        e for e in education_data if isinstance(e, dict)
    ]
    proj_entries = [
        p for p in project_data if isinstance(p, dict)
    ]

    summary = to_text(
        parsed_resume.get("professional_summary", "")
    ).strip()

    # Build experience text safely, including nested lists/dictionaries.
    experience_text = "\n".join(
        to_text(e.get("description", ""))
        for e in exp_entries
    ).strip()

    # Include role/title/company fields when description is missing.
    if not experience_text and exp_entries:
        experience_text = "\n".join(
            to_text(e.get(key, ""))
            for e in exp_entries
            for key in ("title", "role", "company", "responsibilities")
            if to_text(e.get(key, "")).strip()
        ).strip()

    resume_lower = to_text(resume_text).lower()

    # 1. Missing Projects Section
    has_projects_signal = any(kw in resume_lower for kw in [
        "project", "github.com", "deployed", "built a", "developed a",
        "created a", "implemented a", "live demo", "tech stack",
    ])

    if not proj_entries and not projects and not has_projects_signal:
        detected.append(IssueDetail(
            issue_title="Missing Projects Section",
            severity_level="High",
            ats_impact="High",
            explanation=(
                "Your resume does not have a dedicated Projects section. "
                "Projects help recruiters verify that your skills have been "
                "applied in practice."
            ),
            where_it_appears="Resume structure — no Projects section detected",
            how_to_fix=(
                "Add a Projects section with 2–3 relevant projects, "
                "technologies used, your contribution, and measurable outcomes."
            ),
            action_items=[
                "Add a PROJECTS section.",
                "Include 2–3 academic, personal, or open-source projects.",
                "Describe the technologies, implementation, and results.",
                "Add GitHub or live-demo links when available.",
            ],
            example_improvement=(
                "PROJECTS\n"
                "• ML Sentiment Analyzer — Built a sentiment analysis model "
                "using Python and NLP; evaluated its performance on a test dataset."
            ),
        ))

    # 2. Missing Experience Section
    has_experience_signal = any(kw in resume_lower for kw in [
        "intern", "internship", "employed", "worked at", "working at",
        "company", "organization", "job", "role", "position", "designation",
        "manager", "engineer", "developer", "analyst", "consultant",
    ])

    if not exp_entries and not has_experience_signal:
        detected.append(IssueDetail(
            issue_title="Missing Work Experience Section",
            severity_level="High",
            ats_impact="High",
            explanation=(
                "No work experience was detected. Freshers can include "
                "internships, freelance work, volunteering, or relevant "
                "open-source contributions."
            ),
            where_it_appears="Resume structure — Experience or Work History",
            how_to_fix=(
                "Add relevant professional experience if available. "
                "If you are a fresher, include internships or practical training."
            ),
            action_items=[
                "Add an EXPERIENCE or INTERNSHIPS section if applicable.",
                "Include role, organization, and dates.",
                "Describe contributions with clear action verbs.",
                "Do not invent employment history if you have none.",
            ],
            example_improvement=(
                "EXPERIENCE\n"
                "Software Engineering Intern — XYZ Corp (Jun 2025 – Aug 2025)\n"
                "• Developed REST APIs and wrote automated tests."
            ),
        ))

    # 3. Missing Education Section
    has_education_signal = any(kw in resume_lower for kw in [
        "b.tech", "btech", "b.e.", "b.sc", "bsc", "m.tech", "mtech",
        "m.sc", "bachelor", "master", "phd", "university", "college",
        "institute of technology", "cgpa", "gpa", "graduated", "diploma",
        "batch of",
    ])

    if not edu_entries and not has_education_signal:
        detected.append(IssueDetail(
            issue_title="Missing Education Section",
            severity_level="Moderate",
            ats_impact="Medium",
            explanation=(
                "No education section was detected. Recruiters generally "
                "expect your degree and institution details."
            ),
            where_it_appears="Resume structure — Education section",
            how_to_fix=(
                "Add your degree, institution, graduation year, and "
                "optionally your CGPA or relevant coursework."
            ),
            action_items=[
                "Add an EDUCATION heading.",
                "Include your degree and institution.",
                "Add dates and CGPA/percentage when appropriate.",
                "List relevant coursework if useful for the target role.",
            ],
            example_improvement=(
                "EDUCATION\n"
                "B.Tech in Computer Science — Example University (2021–2025)\n"
                "CGPA: 8.0/10"
            ),
        ))

    # 4. Missing or Weak Skills Section
    parsed_skills = parsed_resume.get("skills") or []

    if not parsed_skills and len(skills or []) < 3:
        detected.append(IssueDetail(
            issue_title="Missing or Weak Skills Section",
            severity_level="High",
            ats_impact="High",
            explanation=(
                f"Only {len(skills or [])} skill(s) were detected. "
                "A clear, relevant Skills section improves keyword matching."
            ),
            where_it_appears="Skills section",
            how_to_fix=(
                "Add a categorized technical skills section using skills "
                "you genuinely possess and can discuss in an interview."
            ),
            action_items=[
                "Add a TECHNICAL SKILLS heading.",
                "Group languages, frameworks, databases, and tools.",
                "Use accurate terminology from relevant job descriptions.",
                "Remove technologies you cannot confidently explain.",
            ],
            example_improvement=(
                "TECHNICAL SKILLS\n"
                "Languages: Python, SQL\n"
                "Frameworks: FastAPI, Flask\n"
                "Tools: Git, GitHub"
            ),
        ))

    # 5. Skills Lack Supporting Evidence
    skill_validation = skill_validation or {}
    unvalidated = skill_validation.get("unvalidated_skills") or []
    validated = skill_validation.get("validated_skills") or []

    unvalidated = [
        to_text(s).strip() for s in unvalidated if to_text(s).strip()
    ]
    validated = [
        to_text(s).strip() for s in validated if to_text(s).strip()
    ]

    total_skills = len(unvalidated) + len(validated)

    if total_skills > 0 and len(unvalidated) > len(validated):
        unsupported_list = ", ".join(unvalidated[:8])
        pct_unsupported = round(len(unvalidated) / total_skills * 100)

        action_items_skills = [
            f"Show how you used '{skill}' in a project or experience."
            for skill in unvalidated[:5]
        ]
        action_items_skills.append(
            "Remove skills you cannot demonstrate with real examples."
        )

        if len(unvalidated) > 5:
            action_items_skills.append(
                f"Review {len(unvalidated) - 5} additional unvalidated skills."
            )

        detected.append(IssueDetail(
            issue_title="Most Skills Lack Supporting Evidence",
            severity_level="Moderate",
            ats_impact="High",
            explanation=(
                f"{pct_unsupported}% of listed skills "
                f"({len(unvalidated)} out of {total_skills}) lack supporting "
                "evidence in the extracted projects or experience."
            ),
            where_it_appears=(
                f"Skills without supporting context: {unsupported_list}"
            ),
            how_to_fix=(
                "Mention where you used each relevant skill and describe "
                "the work you completed with it."
            ),
            action_items=action_items_skills,
            example_improvement=(
                f"Provide a genuine project example demonstrating "
                f"{unvalidated[0]}, including your contribution and results."
            ),
        ))

    # 6. Weak Action Verbs
    description_lines = [
        line.strip()
        for exp in exp_entries
        for line in to_text(exp.get("description", "")).splitlines()
        if line.strip()
    ]

    normalized_verbs = [
        to_text(v).strip() for v in (action_verbs or []) if to_text(v).strip()
    ]

    if len(description_lines) > 3 and len(normalized_verbs) < 3:
        detected.append(IssueDetail(
            issue_title="Bullet Points Lack Strong Action Verbs",
            severity_level="Moderate",
            ats_impact="Medium",
            explanation=(
                f"Your experience contains {len(description_lines)} description "
                f"lines, while {len(normalized_verbs)} action verbs were detected."
            ),
            where_it_appears="Experience section — bullet point openings",
            how_to_fix=(
                "Start bullets with accurate verbs such as Developed, "
                "Implemented, Designed, Automated, or Optimized."
            ),
            action_items=[
                "Replace vague openers with specific actions.",
                "Describe your individual contribution.",
                "Use past tense for completed work and present tense for current work.",
                "Do not add achievements or responsibilities that are untrue.",
            ],
            example_improvement=(
                "Before: Worked on a backend API.\n"
                "After: Developed a backend API using FastAPI and Python."
            ),
        ))

    # 7. No Quantifiable Achievements
    number_pattern = r"\d+[%+]?|\$\d+"
    has_metrics = bool(re.search(number_pattern, experience_text))

    if experience_text and not has_metrics:
        detected.append(IssueDetail(
            issue_title="No Quantifiable Achievements Found",
            severity_level="Moderate",
            ats_impact="Medium",
            explanation=(
                "No measurable outcomes were detected in your experience "
                "description. Relevant metrics can help recruiters understand "
                "the scale and impact of your work."
            ),
            where_it_appears="Experience section — description content",
            how_to_fix=(
                "Add accurate numbers where available, such as dataset size, "
                "processing time, users served, or measured performance gains."
            ),
            action_items=[
                "Identify outcomes that can be measured honestly.",
                "Include scale, time saved, or performance improvements when known.",
                "Use project evaluation metrics when relevant.",
                "Never invent percentages or results to improve your resume.",
            ],
            example_improvement=(
                "Before: Improved model performance.\n"
                "After: Evaluated the model on a held-out dataset and reported "
                "its measured accuracy."
            ),
        ))

    # 8. Missing Contact Information
    if isinstance(contact_info, dict):
        missing_contacts = []

        if not contact_info.get("email"):
            missing_contacts.append("email")
        if not contact_info.get("phone"):
            missing_contacts.append("phone number")
        if not contact_info.get("linkedin"):
            missing_contacts.append("LinkedIn URL")

        if len(missing_contacts) >= 2:
            contact_action_items = [
                f"Add your {item} to the header section."
                for item in missing_contacts
            ]
            contact_action_items.extend([
                "Keep contact information easy to find.",
                "Add a GitHub or portfolio link when relevant.",
            ])

            detected.append(IssueDetail(
                issue_title="Incomplete Contact Information",
                severity_level="High",
                ats_impact="High",
                explanation=(
                    "Your resume is missing: "
                    f"{', '.join(missing_contacts)}. "
                    "Complete contact information helps recruiters reach you."
                ),
                where_it_appears="Header / Contact section",
                how_to_fix=(
                    "Add the contact details you want recruiters to use."
                ),
                action_items=contact_action_items,
                example_improvement=(
                    "Name\n"
                    "email@example.com | +91-XXXXXXXXXX\n"
                    "linkedin.com/in/your-profile | github.com/your-profile"
                ),
            ))

    # 9. Low Formatting Score
    scores = scores or {}
    formatting_score = scores.get("formatting_score", 20)

    try:
        formatting_score = float(formatting_score)
    except (TypeError, ValueError):
        formatting_score = 20.0

    if formatting_score < 10:
        detected.append(IssueDetail(
            issue_title="Poor Resume Formatting",
            severity_level="High",
            ats_impact="High",
            explanation=(
                f"Your formatting score is {formatting_score:g}/20. "
                "Review the layout, section headings, and document consistency."
            ),
            where_it_appears="Overall document structure and formatting",
            how_to_fix=(
                "Prefer a clean, readable layout with standard headings, "
                "consistent bullets, and selectable text."
            ),
            action_items=[
                "Use standard headings: Experience, Education, Skills, Projects.",
                "Keep fonts and spacing consistent.",
                "Check that text can be selected and copied from the PDF.",
                "Avoid complex layouts if they cause extraction problems.",
            ],
            example_improvement=(
                "Suggested structure:\n"
                "NAME & CONTACT\n"
                "PROFESSIONAL SUMMARY\n"
                "SKILLS\n"
                "PROJECTS / EXPERIENCE\n"
                "EDUCATION"
            ),
        ))

    # 10. Missing Professional Summary
    if not summary:
        detected.append(IssueDetail(
            issue_title="Missing Professional Summary",
            severity_level="Low",
            ats_impact="Low",
            explanation=(
                "No professional summary was extracted. A concise summary "
                "can help recruiters understand your background and target role."
            ),
            where_it_appears="Top of resume — below contact information",
            how_to_fix=(
                "Consider adding a 2–3 sentence summary tailored to the role."
            ),
            action_items=[
                "Add a PROFESSIONAL SUMMARY heading if useful.",
                "Mention your education or experience level.",
                "Highlight a few relevant skills and your target role.",
                "Keep claims accurate and specific.",
            ],
            example_improvement=(
                "PROFESSIONAL SUMMARY\n"
                "Computer Science graduate with hands-on experience in Python "
                "and machine learning projects, seeking an entry-level "
                "AI/ML or software engineering role."
            ),
        ))

    return detected


def generate_issues_summary(
    detected_issues: List[IssueDetail],
) -> List[str]:
    """Return issue titles for the issues summary."""
    return [
        issue.issue_title for issue in (detected_issues or [])
    ]
