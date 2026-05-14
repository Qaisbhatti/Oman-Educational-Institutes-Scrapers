"""Detail-page fetching and parsing for omanschoolfinder.com.

Uses content-based anchors instead of fixed RSC row IDs so parsing survives
responses where Next.js orders the streamed rows differently. The orchestrator
in scraper.py imports `fetch_school_page` and `parse_detail_text` from here.
"""

import json
import re
from urllib.parse import quote

import requests

from schools.parse_page import (
    find_balanced_array,
    find_balanced_object,
    scrub_rsc_refs,
)


BASE_URL = "https://www.omanschoolfinder.com"
DEPLOYMENT_ID = "dpl_EsQZWteHE9tZqg9SgwoG5xhbckxW"

HEADERS = {
    "accept": "*/*",
    "accept-language": "en-GB,en-US;q=0.9,en;q=0.8,fr;q=0.7",
    "next-url": "/schools",
    "priority": "u=1, i",
    "referer": f"{BASE_URL}/schools?lang=en",
    "rsc": "1",
    "sec-ch-ua": '"Google Chrome";v="147", "Not.A/Brand";v="8", "Chromium";v="147"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"Windows"',
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-origin",
    "user-agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36"
    ),
    "x-deployment-id": DEPLOYMENT_ID,
}


def build_state_tree(slug: str) -> str:
    tree = [
        "",
        {
            "children": [
                "schools",
                {
                    "children": [
                        ["slug", slug, "d"],
                        {"children": ["__PAGE__", {}, None, "refetch", False]},
                        None,
                        None,
                        False,
                    ]
                },
                None,
                None,
                False,
            ]
        },
        None,
        None,
        True,
    ]
    return quote(json.dumps(tree, separators=(",", ":")), safe="")


def fetch_school_page(session: requests.Session, slug: str) -> str:
    headers = dict(HEADERS)
    headers["next-router-state-tree"] = build_state_tree(slug)
    params = {"lang": "en", "_rsc": "1eia4"}
    resp = session.get(
        f"{BASE_URL}/schools/{slug}", params=params, headers=headers, timeout=30
    )
    resp.raise_for_status()
    resp.encoding = "utf-8"
    return resp.text


def find_json_ld(text: str, type_name: str):
    needle = f'{{"@context":"https://schema.org","@type":"{type_name}"'
    idx = text.find(needle)
    if idx == -1:
        return None
    try:
        obj_text = find_balanced_object(text, idx)
        return json.loads(obj_text)
    except Exception:
        return None


def find_school_detail_props(text: str):
    """Locate the SchoolDetail props — the object anchored by `,null,{"school":{"id":`."""
    pattern = re.compile(r',null,(\{"school":\{"id":")')
    m = pattern.search(text)
    if not m:
        return None
    obj_start = m.start(1)
    try:
        obj_text = find_balanced_object(text, obj_start)
        return json.loads(obj_text)
    except Exception:
        return None


def find_similar_schools_props(text: str):
    """The SimilarSchools component props start with `{"schools":[` and contain `"currentSchool":`."""
    pattern = re.compile(r',null,(\{"schools":\[)')
    for m in pattern.finditer(text):
        obj_start = m.start(1)
        try:
            obj_text = find_balanced_object(text, obj_start)
        except Exception:
            continue
        if '"currentSchool"' not in obj_text:
            continue
        try:
            return json.loads(obj_text)
        except Exception:
            continue
    return None


def extract_metadata(text: str) -> dict:
    """Pull title, description, and canonical URL from the `<head>` RSC rows.

    There are two metadata arrays in the stream — a short one starting with
    `[["$","meta","0",{"charSet":"utf-8"}]` and a longer one starting with
    `[["$","title","0",...]` that carries the actual title + canonical link.
    We scan both so we end up with the union of what's available.
    """
    anchors = ['[["$","title","0",', '[["$","meta","0",{"charSet":"utf-8"}]']
    meta = {}
    for anchor in anchors:
        idx = 0
        while True:
            idx = text.find(anchor, idx)
            if idx == -1:
                break
            try:
                arr_text = find_balanced_array(text, idx)
                data = json.loads(arr_text)
            except Exception:
                idx += 1
                continue
            for item in data:
                if not isinstance(item, list) or len(item) < 4:
                    continue
                tag = item[1]
                props = item[3] if isinstance(item[3], dict) else None
                if not props:
                    continue
                if tag == "title" and "title" not in meta:
                    meta["title"] = props.get("children")
                elif tag == "meta":
                    name = props.get("name") or props.get("property")
                    content = props.get("content")
                    if name and content is not None and name not in meta:
                        meta[name] = content
                elif tag == "link":
                    if props.get("rel") == "canonical" and "canonical" not in meta:
                        meta["canonical"] = props.get("href")
            idx += 1
    return meta


def flatten_facilities(detail_props: dict) -> list:
    out = []
    for cat in detail_props.get("facilities") or []:
        category = cat.get("category") or {}
        for fac in cat.get("facilities") or []:
            ftype = fac.get("facilityType") or {}
            out.append(
                {
                    "category_id": category.get("id"),
                    "category_name_en": category.get("nameEn"),
                    "category_name_ar": category.get("nameAr"),
                    "facility_id": ftype.get("id"),
                    "name_en": ftype.get("nameEn"),
                    "name_ar": ftype.get("nameAr"),
                    "quantity": fac.get("quantity"),
                    "capacity": fac.get("capacity"),
                    "is_available": fac.get("isAvailable"),
                }
            )
    return out


def flatten_faqs(detail_props: dict) -> list:
    return [
        {
            "question_en": f.get("questionEn"),
            "question_ar": f.get("questionAr"),
            "answer_en": f.get("answerEn"),
            "answer_ar": f.get("answerAr"),
            "template_key": f.get("templateKey"),
            "display_order": f.get("displayOrder"),
        }
        for f in detail_props.get("faqs") or []
    ]


def flatten_similar(similar_props: dict) -> list:
    return [
        {
            "name_en": s.get("nameEn"),
            "name_ar": s.get("nameAr"),
            "slug": s.get("slug"),
            "school_type": s.get("schoolType"),
            "grade_type": s.get("gradeType"),
            "student_gender": s.get("studentGender"),
            "curriculum": s.get("curriculum"),
            "curriculum_ar": s.get("curriculumAr"),
            "grade_levels": s.get("gradeLevels"),
            "min_grade_level": s.get("minGradeLevel"),
            "max_grade_level": s.get("maxGradeLevel"),
            "working_period": s.get("workingPeriod"),
            "wilaya": s.get("wilaya"),
            "zone_name": s.get("zoneName"),
            "latitude": s.get("latitude"),
            "longitude": s.get("longitude"),
            "primary_image": s.get("primaryImage"),
            "url": f"{BASE_URL}/schools/{s.get('slug')}" if s.get("slug") else None,
        }
        for s in (similar_props or {}).get("schools") or []
    ]


def build_contact(school: dict, metadata: dict) -> dict:
    def s(key):
        v = school.get(key)
        return v if isinstance(v, str) and v else ""

    contact = {
        "phone": s("phone"),
        "email": s("email"),
        "website": s("website"),
        "instagram": s("instagramUrl"),
    }

    # Other social handles: include only when the school actually has them.
    optional_socials = [
        ("facebook", "facebookUrl"),
        ("twitter", "twitterUrl"),
        ("whatsapp", "whatsappNum"),
        ("linkedin", "linkedinUrl"),
        ("youtube", "youtubeUrl"),
    ]
    for out_key, src_key in optional_socials:
        v = school.get(src_key)
        if isinstance(v, str) and v.strip():
            contact[out_key] = v

    return contact


def build_school_details(school: dict) -> dict:
    """Mirror the rendered info in the `grid gap-4 sm:grid-cols-2` card:
    School Type, Student Gender, Grades (+ gradeType badge), Working Period.
    """
    def title(v):
        return v.title() if isinstance(v, str) and v else ""

    grades_raw = school.get("grades")
    grades = grades_raw if isinstance(grades_raw, str) and grades_raw.strip() else "Not specified"

    return {
        "school_type": title(school.get("schoolType")),
        "student_gender": title(school.get("studentGender")),
        "grades": grades,
        "grade_type": school.get("gradeType") or "",
        "working_period": title(school.get("workingPeriod")),
    }


def parse_detail_text(text: str, slug_hint: str = None) -> dict:
    detail_props = find_school_detail_props(text) or {}
    detail_props = scrub_rsc_refs(detail_props)

    metadata = extract_metadata(text)
    school = detail_props.get("school") or {}
    slug = school.get("slug") or slug_hint

    reviews = detail_props.get("reviews") or []
    return {
        "url": f"{BASE_URL}/schools/{slug}" if slug else metadata.get("canonical"),
        "school_details": build_school_details(school),
        "contact_info": build_contact(school, metadata),
        "reviews": reviews if reviews else "0 reviews",
    }
