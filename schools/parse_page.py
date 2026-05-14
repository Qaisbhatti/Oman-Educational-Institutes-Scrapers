import json
import re


def find_balanced_object(text: str, start: int) -> str:
    """Given text[start] == '{', retu
    rn the substring up to the matching '}'.

    Respects quoted strings and escape characters.
    """
    if text[start] != "{":
        raise ValueError(f"Expected '{{' at position {start}, got {text[start]!r}")

    depth = 0
    in_str = False
    escape = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[start : i + 1]
    raise ValueError("Unbalanced braces")


def find_balanced_array(text: str, start: int) -> str:
    if text[start] != "[":
        raise ValueError(f"Expected '[' at position {start}, got {text[start]!r}")

    depth = 0
    in_str = False
    escape = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0:
                    return text[start : i + 1]
    raise ValueError("Unbalanced brackets")


def extract_rsc_payload(row_id: str, text: str) -> str:
    """Find a line starting with '<row_id>:' and return the JSON payload."""
    # Rows look like: `1a:["$","div",null,{...}]` or `17:T65f,{...}`.
    # Multiple rows can be concatenated on one line, so also accept `}` or `]`
    # as a separator (the previous payload's closing bracket).
    pattern = re.compile(rf"(?:^|\n|\}}|\]){re.escape(row_id)}:", re.MULTILINE)
    m = pattern.search(text)
    if not m:
        raise ValueError(f"Row {row_id!r} not found")

    # Skip past an optional "T<hex>," length prefix used for text streams.
    cursor = m.end()
    t_match = re.match(r"T[0-9a-f]+,", text[cursor:])
    if t_match:
        cursor += t_match.end()

    ch = text[cursor]
    if ch == "[":
        return find_balanced_array(text, cursor)
    if ch == "{":
        return find_balanced_object(text, cursor)
    raise ValueError(f"Unexpected start character {ch!r} for row {row_id}")


def extract_school_detail_props(rsc_array_text: str) -> dict:
    """The row 1a array wraps a props object keyed by '$L1b'. Pull it out."""
    # Find: "$L1b",null,{...}
    anchor = '"$L1b",null,'
    idx = rsc_array_text.find(anchor)
    if idx == -1:
        raise ValueError("SchoolDetail props anchor not found")
    obj_start = rsc_array_text.index("{", idx)
    obj_text = find_balanced_object(rsc_array_text, obj_start)
    return json.loads(obj_text)


def extract_similar_schools_props(rsc_array_text: str) -> dict:
    """Row 1d wraps the SimilarSchools props."""
    anchor = '"$L1f",null,'
    idx = rsc_array_text.find(anchor)
    if idx == -1:
        raise ValueError("SimilarSchools props anchor not found")
    obj_start = rsc_array_text.index("{", idx)
    obj_text = find_balanced_object(rsc_array_text, obj_start)
    return json.loads(obj_text)


def extract_metadata_title_description(text: str) -> dict:
    """Row 9 is a metadata array — pull title + description."""
    row9 = extract_rsc_payload("9", text)
    data = json.loads(row9)
    meta = {}
    for item in data:
        if not isinstance(item, list) or len(item) < 4:
            continue
        tag = item[1] if len(item) > 1 else None
        props = item[3] if len(item) > 3 and isinstance(item[3], dict) else None
        if not props:
            continue
        if tag == "title":
            meta["title"] = props.get("children")
        elif tag == "meta":
            name = props.get("name") or props.get("property")
            content = props.get("content")
            if name and content is not None:
                meta[name] = content
        elif tag == "link":
            rel = props.get("rel")
            href = props.get("href")
            if rel == "canonical" and href:
                meta["canonical"] = href
    return meta


def scrub_rsc_refs(value):
    """Replace internal RSC back-references like "$1a:props:children:..." with None."""
    if isinstance(value, str):
        if value.startswith("$") and (":" in value or value == "$undefined"):
            return None
        return value
    if isinstance(value, list):
        return [scrub_rsc_refs(v) for v in value]
    if isinstance(value, dict):
        return {k: scrub_rsc_refs(v) for k, v in value.items()}
    return value


def main():
    src_path = "page.html"
    out_path = "school_details.json"

    with open(src_path, "r", encoding="utf-8") as f:
        text = f.read()

    # page.html was saved with latin-1 encoding on a utf-8 response, so Arabic
    # bytes got double-encoded. Round-trip through latin-1 to restore them.
    try:
        text = text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass

    # JSON-LD payloads
    org_ld = json.loads(extract_rsc_payload("17", text))
    faq_ld = json.loads(extract_rsc_payload("18", text))

    # Main SchoolDetail props
    row_1a = extract_rsc_payload("1a", text)
    detail_props = extract_school_detail_props(row_1a)

    # Similar schools
    row_1d = extract_rsc_payload("1d", text)
    similar_props = extract_similar_schools_props(row_1d)

    detail_props = scrub_rsc_refs(detail_props)
    similar_props = scrub_rsc_refs(similar_props)

    metadata = extract_metadata_title_description(text)

    school = detail_props.get("school", {})

    flat_contact = {
        "name_en": school.get("nameEn"),
        "name_ar": school.get("nameAr"),
        "email": school.get("email"),
        "phone": school.get("phone"),
        "latitude": school.get("latitude"),
        "longitude": school.get("longitude"),
        "google_maps_embed_url": school.get("googleMapsEmbedUrl"),
        "wilaya": school.get("wilaya"),
        "wilaya_ar": school.get("wilayaAr"),
        "zone_name": school.get("zoneName"),
        "zone_name_ar": school.get("zoneNameAr"),
        "school_type": school.get("schoolType"),
        "grade_type": school.get("gradeType"),
        "student_gender": school.get("studentGender"),
        "working_period": school.get("workingPeriod"),
        "primary_image": school.get("primaryImage"),
        "images": school.get("images", []),
        "canonical_url": metadata.get("canonical"),
    }

    facilities_flat = []
    for cat in detail_props.get("facilities", []):
        category = cat.get("category", {})
        for fac in cat.get("facilities", []):
            ftype = fac.get("facilityType", {})
            facilities_flat.append(
                {
                    "category_id": category.get("id"),
                    "category_name_en": category.get("nameEn"),
                    "category_name_ar": category.get("nameAr"),
                    "facility_id": ftype.get("id"),
                    "name_en": ftype.get("nameEn"),
                    "name_ar": ftype.get("nameAr"),
                    "quantity": fac.get("quantity"),
                    "is_available": fac.get("isAvailable"),
                }
            )

    faqs_flat = [
        {
            "question_en": f.get("questionEn"),
            "question_ar": f.get("questionAr"),
            "answer_en": f.get("answerEn"),
            "answer_ar": f.get("answerAr"),
            "template_key": f.get("templateKey"),
            "display_order": f.get("displayOrder"),
        }
        for f in detail_props.get("faqs", [])
    ]

    similar_flat = [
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
            "url": f"https://www.omanschoolfinder.com/schools/{s.get('slug')}"
            if s.get("slug")
            else None,
        }
        for s in similar_props.get("schools", [])
    ]

    output = {
        "metadata": metadata,
        "school": school,
        "summary": flat_contact,
        "facilities": facilities_flat,
        "fees": detail_props.get("fees", []),
        "reviews": detail_props.get("reviews", []),
        "school_curricula": detail_props.get("schoolCurricula", []),
        "faqs": faqs_flat,
        "json_ld": {
            "educational_organization": org_ld,
            "faq_page": faq_ld,
        },
        "similar_schools": similar_flat,
    }

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"Wrote {out_path}")
    print(f"  school: {flat_contact['name_en']}")
    print(f"  facilities: {len(facilities_flat)}")
    print(f"  faqs: {len(faqs_flat)}")
    print(f"  similar schools: {len(similar_flat)}")


if __name__ == "__main__":
    main()
