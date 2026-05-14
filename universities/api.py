import re
import requests
import json
from bs4 import BeautifulSoup


def get_universities_links():
    cookies = {
        'FCCDCF': '%5Bnull%2Cnull%2Cnull%2Cnull%2Cnull%2Cnull%2C%5B%5B32%2C%22%5B%5C%2222fc9c5c-678f-4fae-93ed-ce2deb967749%5C%22%2C%5B1776864921%2C944000000%5D%5D%22%5D%5D%5D',
        'FCNEC': '%5B%5B%22AKsRol8GzTflpAYl2JESW25Jq4RXyHpIxn49lmop0x3ibo2MJ8sP6MTLGR6U-inYoWUC44ZG28MZjvQMFvYMo_QIdM-PdLo9HUhicWg8SA2kcLlsQNGblhwzo-Xs0IFcU3ItWoShjTdb4hX6BoR2BffExva9PzPhNA%3D%3D%22%5D%5D',
    }

    headers = {
        'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
        'accept-language': 'en-GB,en-US;q=0.9,en;q=0.8,fr;q=0.7',
        'cache-control': 'max-age=0',
        'priority': 'u=0, i',
        'referer': 'https://www.google.com/',
        'sec-ch-ua': '"Google Chrome";v="147", "Not.A/Brand";v="8", "Chromium";v="147"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-platform': '"Windows"',
        'sec-fetch-dest': 'document',
        'sec-fetch-mode': 'navigate',
        'sec-fetch-site': 'cross-site',
        'sec-fetch-user': '?1',
        'upgrade-insecure-requests': '1',
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36',
        # 'cookie': 'FCCDCF=%5Bnull%2Cnull%2Cnull%2Cnull%2Cnull%2Cnull%2C%5B%5B32%2C%22%5B%5C%2222fc9c5c-678f-4fae-93ed-ce2deb967749%5C%22%2C%5B1776864921%2C944000000%5D%5D%22%5D%5D%5D; FCNEC=%5B%5B%22AKsRol8GzTflpAYl2JESW25Jq4RXyHpIxn49lmop0x3ibo2MJ8sP6MTLGR6U-inYoWUC44ZG28MZjvQMFvYMo_QIdM-PdLo9HUhicWg8SA2kcLlsQNGblhwzo-Xs0IFcU3ItWoShjTdb4hX6BoR2BffExva9PzPhNA%3D%3D%22%5D%5D',
    }
    
    for i in range(3):
     response = requests.get('https://www.unirank.org/om/a-z/', cookies=cookies, headers=headers)
     if response.status_code and response.text:
        with open("page.html","w",encoding="utf-8") as f:
           f.write(response.text)
        break


def parse_universities(html_path="page.html", json_path="universities.json"):
    base_url = "https://www.unirank.org"

    with open(html_path, "r", encoding="utf-8") as f:
        soup = BeautifulSoup(f.read(), "html.parser")

    universities = []
    for row in soup.select("table.table tbody tr"):
        link = row.find("a", href=lambda h: h and h.startswith("/om/uni/"))
        if not link:
            continue
        cells = row.find_all("td")
        rank = cells[0].get_text(strip=True) if len(cells) >= 1 else ""
        town = re.sub(r"\s+", " ", cells[2].get_text(" ", strip=True)) if len(cells) >= 3 else ""
        name = re.sub(r"\s+", " ", link.get_text(" ", strip=True))
        universities.append({
            "rank": rank,
            "name": name,
            "url": base_url + link["href"],
            "town": town,
        })

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(universities, f, indent=2, ensure_ascii=False)

    print(f"Saved {len(universities)} universities to {json_path}")
    return universities

def _clean(text):
    if text is None:
        return ""
    t = re.sub(r"\s+", " ", text).strip()
    # uniRank uses "n.a." / "Not reported" as placeholders — treat as empty.
    if t.lower() in {"n.a.", "not reported", "none.", "none"}:
        return ""
    return t


def _panel_by_heading(soup, heading_text):
    for h2 in soup.select(".panel .panel-heading h2"):
        if _clean(h2.get_text(" ")).lower() == heading_text.lower():
            return h2.find_parent(class_="panel")
    return None


def _social_url(panel, label):
    """In the Social Media panel, the canonical external link is inside the <p>
    after the <h4>. uniRank often links to its own /facebook/ review page; when
    that's the case we still return it — the value is 'n.a.' when missing."""
    if panel is None:
        return ""
    for h4 in panel.find_all("h4"):
        if _clean(h4.get_text(" ")).lower() == label.lower():
            p = h4.find_next_sibling("p")
            if not p:
                return ""
            a = p.find("a", href=True)
            if a:
                href = a["href"]
                if href.startswith("/"):
                    href = "https://www.unirank.org" + href
                return href
            return ""
    return ""


def parse_university_map(html):
    """uniRank's /<slug>/map/ page embeds a Google Maps satellite-view iframe
    whose URL carries `center=LAT,LNG`. Return (lat, lng) as strings, or
    ("", "") when missing."""
    m = re.search(r"/maps/embed/v1/(?:view|streetview)[^\"']*?(?:center|location)=(-?\d+\.\d+),(-?\d+\.\d+)", html)
    if m:
        return m.group(1), m.group(2)
    return "", ""


def get_university_map(link_record):
    cookies = {
        'FCCDCF': '%5Bnull%2Cnull%2Cnull%2Cnull%2Cnull%2Cnull%2C%5B%5B32%2C%22%5B%5C%2222fc9c5c-678f-4fae-93ed-ce2deb967749%5C%22%2C%5B1776864921%2C944000000%5D%5D%22%5D%5D%5D',
        'FCNEC': '%5B%5B%22AKsRol8ZIqUuBp6NNoXlmhGK_yodcOlOOktzkRW5vw3JHnG7q5kVUoWREiCQzOykNsjtWkJV-aVjPWuphn6q6s_82ihD-IROUHLfnM0XM5SeHupaeCBjSQETk3mxSxO-gnKHiXHuYymH-csmygT1TzfT5dm6lO7fAQ%3D%3D%22%5D%5D',
    }

    headers = {
        'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
        'accept-language': 'en-GB,en-US;q=0.9,en;q=0.8,fr;q=0.7',
        'referer': link_record["url"],
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36',
    }
    map_url = link_record["url"].rstrip("/") + "/map/"
    response = requests.get(map_url, cookies=cookies, headers=headers, timeout=30)
    response.raise_for_status()
    response.encoding = "utf-8"
    return parse_university_map(response.text)


def parse_university_detail(html, url):
    soup = BeautifulSoup(html, "html.parser")

    # Website lives in the top-of-page panel_body id="uni".
    website_el = soup.find("a", attrs={"itemprop": "url"}, href=re.compile(r"^https?://"))
    website = website_el["href"] if website_el else ""

    # University Identity → founded only (acronym/alt names dropped per spec).
    identity = _panel_by_heading(soup, "University Identity")
    founded = ""
    if identity:
        for tr in identity.find_all("tr"):
            th = tr.find("th")
            td = tr.find("td")
            if not th or not td:
                continue
            label = _clean(th.get_text(" ")).lower()
            if label.startswith("founded"):
                founded = _clean(td.get_text(" "))
                break

    # University Snapshot → Control only.
    snapshot = _panel_by_heading(soup, "University Snapshot")
    control = ""
    if snapshot:
        for col in snapshot.select(".col-sm-6, .col-md-3"):
            label_p = col.find("p")
            value_p = col.find("p", class_="lead")
            if not label_p or not value_p:
                continue
            key = _clean(label_p.get_text(" ")).lower()
            if key == "control":
                control = _clean(value_p.get_text(" "))
                break

    # Country / world rank live in the top #uni panel as inline spans.
    uni_panel = soup.find(id="uni")
    country_rank = world_rank = ""
    if uni_panel:
        txt = _clean(uni_panel.get_text(" "))
        m = re.search(r"country rank\s+(\S+)", txt, re.I)
        if m:
            country_rank = m.group(1)
        m = re.search(r"world rank\s+(\S+)", txt, re.I)
        if m:
            world_rank = m.group(1)

    # University Location → Address (PostalAddress itemprop) + phone/fax.
    location = _panel_by_heading(soup, "University Location")
    address = location_text = phone = fax = ""
    if location:
        addr_block = location.find(attrs={"itemprop": "address"})
        if addr_block:
            parts = [
                _clean(addr_block.find(attrs={"itemprop": "streetAddress"}).get_text(" ")) if addr_block.find(attrs={"itemprop": "streetAddress"}) else "",
                _clean(addr_block.find(attrs={"itemprop": "addressLocality"}).get_text(" ")) if addr_block.find(attrs={"itemprop": "addressLocality"}) else "",
                _clean(addr_block.find(attrs={"itemprop": "postalCode"}).get_text(" ")) if addr_block.find(attrs={"itemprop": "postalCode"}) else "",
                _clean(addr_block.find(attrs={"itemprop": "addressRegion"}).get_text(" ")) if addr_block.find(attrs={"itemprop": "addressRegion"}) else "",
            ]
            address = ", ".join(p for p in parts if p)
            # Exact address: full literal text of the <td> next to <th>Address</th>
            # (preserves country suffix like "Oman" that the itemprop spans omit).
            # Treat <br> as a line break, then join non-empty lines with ", ".
            for tr in addr_block.find_all("tr"):
                th = tr.find("th")
                td = tr.find("td")
                if not th or not td:
                    continue
                if _clean(th.get_text(" ")).lower().startswith("address"):
                    for br in td.find_all("br"):
                        br.replace_with("\n")
                    lines = [_clean(ln) for ln in td.get_text().splitlines()]
                    location_text = ", ".join(ln for ln in lines if ln)
                    break
        # Phone / fax rows are identified by their img alt text.
        for tr in location.find_all("tr"):
            img = tr.find("img")
            td = tr.find("td")
            if not img or not td:
                continue
            alt = (img.get("alt") or "").lower()
            val = _clean(td.get_text(" "))
            if "phone" in alt and not phone:
                phone = val
            elif "fax" in alt and not fax:
                fax = val

    # Social Media panel.
    social_panel = soup.find(id="social-media")
    facebook = _social_url(social_panel, "Facebook")
    twitter = _social_url(social_panel, "X (Twitter)")
    youtube = _social_url(social_panel, "YouTube")
    instagram = _social_url(social_panel, "Instagram")
    linkedin = _social_url(social_panel, "LinkedIn")
    tiktok = _social_url(social_panel, "TikTok")

    wiki_el = soup.find("a", attrs={"itemprop": "sameAs"}, href=True)
    wikipedia = wiki_el["href"] if wiki_el else ""

    contact_info = {
        "phone": phone,
        "fax": fax,
        "email": "",
        "website": website,
        "location": location_text,
        "facebook": facebook,
        "twitter": twitter,
        "instagram": instagram,
        "youtube": youtube,
        "linkedin": linkedin,
        "tiktok": tiktok,
        "wikipedia": wikipedia,
    }
    # Drop empty optional fields; keep the core set even when blank so the
    # shape stays predictable (matches how contact_info works on the school side).
    core = {"phone", "email", "website"}
    contact_info = {k: v for k, v in contact_info.items() if v or k in core}

    university_details = {
        "founded": founded,
        "country_rank": country_rank,
        "world_rank": world_rank,
        "control": control,
    }

    return {
        "name": "",
        "town": "",
        "url": url,
        "address": address,
        "latitude": "",
        "longitude": "",
        "university_details": university_details,
        "contact_info": contact_info,
        "reviews": 0,
    }


def get_university_details(link_record):
    cookies = {
        'FCCDCF': '%5Bnull%2Cnull%2Cnull%2Cnull%2Cnull%2Cnull%2C%5B%5B32%2C%22%5B%5C%2222fc9c5c-678f-4fae-93ed-ce2deb967749%5C%22%2C%5B1776864921%2C944000000%5D%5D%22%5D%5D%5D',
        'FCNEC': '%5B%5B%22AKsRol8ZIqUuBp6NNoXlmhGK_yodcOlOOktzkRW5vw3JHnG7q5kVUoWREiCQzOykNsjtWkJV-aVjPWuphn6q6s_82ihD-IROUHLfnM0XM5SeHupaeCBjSQETk3mxSxO-gnKHiXHuYymH-csmygT1TzfT5dm6lO7fAQ%3D%3D%22%5D%5D',
    }

    headers = {
        'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
        'accept-language': 'en-GB,en-US;q=0.9,en;q=0.8,fr;q=0.7',
        'priority': 'u=0, i',
        'referer': 'https://www.unirank.org/om/a-z/',
        'sec-ch-ua': '"Google Chrome";v="147", "Not.A/Brand";v="8", "Chromium";v="147"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-platform': '"Windows"',
        'sec-fetch-dest': 'document',
        'sec-fetch-mode': 'navigate',
        'sec-fetch-site': 'same-origin',
        'sec-fetch-user': '?1',
        'upgrade-insecure-requests': '1',
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36',
    }

    url = link_record["url"]
    response = requests.get(url, cookies=cookies, headers=headers, timeout=30)
    response.raise_for_status()
    response.encoding = "utf-8"
    with open("detail.html", "w", encoding="utf-8") as f:
        f.write(response.text)
    record = parse_university_detail(response.text, url)
    record["name"] = link_record.get("name", "")
    record["town"] = link_record.get("town", "")
    try:
        lat, lng = get_university_map(link_record)
    except Exception as e:
        print(f"  map ERROR: {e}")
        lat, lng = "", ""
    if lat and lng:
        record["latitude"] = lat
        record["longitude"] = lng
    return record


if __name__=="__main__":
#    get_universities_links()
#    parse_universities()
    detail_records = []
    with open("universities.json", "r", encoding="utf-8") as f:
        product_links_records = json.load(f)
    for i, link_record in enumerate(product_links_records, 1):
        print(f"[{i}/{len(product_links_records)}] {link_record.get('name')}")
        try:
            detail_record = get_university_details(link_record)
            detail_records.append(detail_record)
        except Exception as e:
            print(f"  ERROR: {e}")
        with open("oman_universities.json", "w", encoding="utf-8") as f:
            json.dump(detail_records, f, ensure_ascii=False, indent=4)
  
