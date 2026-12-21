import re
from urllib.parse import quote

import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

from collectors.base import JobOffer
from processing.filters import passes_hard_filters
from processing.recency import is_recent_indeed_text

SEARCH_URL = "https://www.hellowork.com/fr-fr/emploi/recherche.html"
MAX_CANDIDATES_TO_CHECK = 8

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
}


def _clean_page_text(full_text: str) -> str:
    end_markers = [
        "ces offres pourraient aussi",
        "recherches similaires",
        "créez votre compte hellowork",
    ]
    lower_text = full_text.lower()
    cut_idx = len(full_text)
    for marker in end_markers:
        idx = lower_text.find(marker)
        if idx != -1 and idx < cut_idx:
            cut_idx = idx
    cleaned = full_text[:cut_idx].strip()
    cleaned = cleaned.replace("Aller au contenu principal", "")
    return cleaned.strip()


def _extract_job_content_fast(soup: BeautifulSoup) -> str:
    parts = []
    for li in soup.find_all("li"):
        li_text = li.get_text(strip=True)
        if re.search(r"exp\.?\s*\d", li_text, re.IGNORECASE):
            parts.append(li_text)

    for details in soup.find_all("details"):
        summary = details.find("summary")
        if not summary:
            continue
        summary_text = summary.get_text(strip=True).lower()
        if (
            "profil recherche" in summary_text
            or "missions du poste" in summary_text
            or "profil recherché" in summary_text
        ):
            parts.append(details.get_text(separator=" ", strip=True))

    return " ".join(parts).strip()


def _get_full_description_fast(url: str) -> str:
    try:
        resp = requests.get(url, headers=HEADERS, timeout=8)
        if resp.status_code != 200:
            return ""
        soup = BeautifulSoup(resp.text, "html.parser")

        targeted = _extract_job_content_fast(soup)
        if targeted and len(targeted) > 100:
            return targeted

        raw_text = soup.get_text(separator=" ", strip=True)
        return _clean_page_text(raw_text)
    except Exception:
        return ""


def _get_full_description(page, url: str) -> str:
    fast_result = _get_full_description_fast(url)
    if fast_result and len(fast_result) > 100:
        return fast_result

    try:
        page.goto(url, timeout=10000)
        page.wait_for_timeout(1000)

        try:
            cookie_button = page.query_selector("text=Continuer sans accepter")
            if cookie_button:
                cookie_button.click()
                page.wait_for_timeout(500)
        except Exception:
            pass

        targeted = page.evaluate("""
            () => {
                let parts = [];
                const lis = Array.from(document.querySelectorAll('li'));
                for (const li of lis) {
                    const t = (li.textContent || '').trim();
                    if (/exp\\.?\\s*\\d/i.test(t)) {
                        parts.push(t);
                    }
                }
                const detailsList = Array.from(document.querySelectorAll('details'));
                for (const d of detailsList) {
                    const summary = d.querySelector('summary');
                    if (!summary) continue;
                    const st = (summary.textContent || '').toLowerCase();
                    if (st.includes('profil recherche') || st.includes('missions du poste')) {
                        parts.push(d.textContent || '');
                    }
                }
                return parts.join(' ').trim();
            }
        """)

        if targeted and len(targeted) > 100:
            return targeted

        raw_text = page.inner_text("body")
        return _clean_page_text(raw_text)

    except Exception as e:
        print(f"    ⚠️ Impossible de charger la description complète : {e}")
        return ""


def fetch_offers_for_keyword(page, keyword: str, max_hours: int = 48) -> list[JobOffer]:
    offers = []

    url = f"{SEARCH_URL}?k={quote(keyword)}&st=date&d=h"
    page.goto(url, timeout=30000)
    page.wait_for_timeout(2000)
    print(f"  🔎 Debug HW | URL={page.url} | Titre={page.title()}")

    try:
        cookie_button = page.query_selector("text=Continuer sans accepter")
        if cookie_button:
            cookie_button.click()
            page.wait_for_timeout(500)
    except Exception:
        pass

    cards = page.query_selector_all("li[data-id-storage-target='item']")
    print(f"  → {len(cards)} cartes trouvées pour '{keyword}' (≤24h, triées par date)")

    consecutive_old = 0
    candidates = []

    for card in cards:
        card_text = card.inner_text()

        # Sélecteurs robustes ciblant les cartes HelloWork modernes
        link_el = (
            card.query_selector('a[data-cy="offerTitle"]')
            or card.query_selector('a[href*="/emplois/"]')
            or card.query_selector('a[href*="/emploi/"]')
        )
        title_el = card.query_selector(
            'a[data-cy="offerTitle"] h3'
        ) or card.query_selector("h3")
        company_el = card.query_selector(
            '[data-cy="companyName"]'
        ) or card.query_selector('a[data-cy="offerTitle"] h3 p:nth-child(2)')
        location_el = card.query_selector('[data-cy="localisationCard"]')
        date_el = card.query_selector(".typo-s.text-grey-500.pl-1.pt-1")

        if not title_el or not link_el:
            continue

        title = title_el.inner_text().strip()
        company = company_el.inner_text().strip() if company_el else "N/A"
        location = location_el.inner_text().strip() if location_el else ""
        posted_text = date_el.inner_text().strip() if date_el else ""
        href = link_el.get_attribute("href") or ""
        url_job = f"https://www.hellowork.com{href}" if href.startswith("/") else href
        offer_id = href.split("/")[-1].replace(".html", "") if href else ""

        if not offer_id or not url_job.startswith("https://www.hellowork.com/"):
            continue
        # Détection du type de contrat
        card_text_lower = card_text.lower()
        if "cdi" in card_text_lower:
            contract = "CDI"
        elif "cdd" in card_text_lower:
            contract = "CDD"
        elif any(
            k in card_text_lower
            for k in ["stage", "alternance", "apprentissage", "intérim"]
        ):
            contract = "AUTRE"
        else:
            continue

        if not is_recent_indeed_text(posted_text, max_hours=max_hours):
            print(f"  ✗ Filtrée (date : '{posted_text}') : {title} — {company}")
            consecutive_old += 1
            if consecutive_old >= 3:
                print(
                    f"  ⏹ Arrêt anticipé : {consecutive_old} offres trop vieilles d'affilée"
                )
                break
            continue
        else:
            consecutive_old = 0

        raw = {
            "typeContrat": contract,
            "intitule": title,
            "description": "",
            "secteurActiviteLibelle": "",
            "entreprise": {"nom": company},
        }

        # Évaluation avec affichage des logs de rejet
        if not passes_hard_filters(raw, debug=True):
            print(f"  ✗ Filtrée (titre) : {title} — {company}")
            continue

        candidates.append(
            {
                "id": f"hellowork_{offer_id}",
                "title": title,
                "company": company,
                "location": location,
                "url": url_job,
                "posted_date": posted_text,
                "contract": contract,
            }
        )

    print(f"  → {len(candidates)} candidat(e)s après filtrage rapide")

    if len(candidates) > MAX_CANDIDATES_TO_CHECK:
        print(
            f"  → limite à {MAX_CANDIDATES_TO_CHECK} candidat(e)s vérifié(e)s (les plus récent(e)s)"
        )
        candidates = candidates[:MAX_CANDIDATES_TO_CHECK]

    for c in candidates:
        full_text = _get_full_description(page, c["url"])

        raw_full = {
            "typeContrat": c["contract"],
            "intitule": c["title"],
            "description": full_text,
            "secteurActiviteLibelle": "",
            "entreprise": {"nom": c["company"]},
        }

        if not passes_hard_filters(raw_full, debug=True):
            print(f"  ✗ Filtrée (critères complets) : {c['title']} — {c['company']}")
            continue

        print(f"  ✓ Retenue : {c['title']} — {c['company']}")

        offers.append(
            JobOffer(
                id=c["id"],
                title=c["title"],
                company=c["company"],
                description=full_text[:2000],
                url=c["url"],
                location=c["location"],
                source="hellowork",
                posted_date=c["posted_date"],
                raw_data={},
            )
        )

    return offers


def fetch_offers(keyword: str, max_hours: int = 48) -> list[JobOffer]:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(user_agent=HEADERS["User-Agent"])
        page.route(
            "**/*.{png,jpg,jpeg,gif,svg,woff,woff2}", lambda route: route.abort()
        )
        offers = fetch_offers_for_keyword(page, keyword, max_hours)
        browser.close()
        return offers


def fetch_offers_batch(
    keywords: list[str], max_hours: int = 48
) -> dict[str, list[JobOffer]]:
    results = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(user_agent=HEADERS["User-Agent"])
        page.route(
            "**/*.{png,jpg,jpeg,gif,svg,woff,woff2}", lambda route: route.abort()
        )

        for keyword in keywords:
            results[keyword] = fetch_offers_for_keyword(page, keyword, max_hours)

        browser.close()
    return results


if __name__ == "__main__":
    offers = fetch_offers("Data Engineer")
    print(f"{len(offers)} offres retenues après filtrage")
    if offers:
        print(offers[0])
