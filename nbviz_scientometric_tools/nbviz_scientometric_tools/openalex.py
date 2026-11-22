import polars as pl
import requests

from .utils.exceptions import NoneValueAtProp, OpenAlexApiKeyError

OPENALEX_WORKS_URL = "https://api.openalex.org/works"


def fetch_openalex_works(
    search_term: str, api_key: str, limit: int | None = None,
    full_references: bool = False,
) -> pl.DataFrame:
    if not search_term:
        raise NoneValueAtProp('Property "search_term" is required at that function.')

    if not api_key:
        raise OpenAlexApiKeyError(
            "OpenAlex API_KEY is needed to be passed as a property function"
        )

    url = OPENALEX_WORKS_URL
    cursor = "*"
    results = []
    campos_necessarios = [
        "id",
        "authorships",
        "title",
        "type",
        "publication_year",
        "primary_location",
        "doi",
        "keywords",
        "abstract_inverted_index",
        "referenced_works",
    ]

    session = requests.Session()
    session.headers.update({"User-Agent": "mailto:leonardobolfarini@gmail.com"})
    session.params.update(
        {
            "search": search_term,
            "api_key": api_key,
            "select": ",".join(campos_necessarios),
            "filter": "has_abstract:true",
            "per_page": 200,
        }
    )

    with session as s:
        while cursor:
            s.params.update({"cursor": cursor})
            response = s.get(url)
            response.raise_for_status()
            data = response.json()

            works = data.get("results", [])

            if not works:
                break

            for article in works:
                results.append(format_openalex_response(article))

                if limit and len(results) >= limit:
                    break

            if limit and len(results) >= limit:
                break
            cursor = data.get("meta", {}).get("next_cursor")

        if full_references and results:
            resolve_references(s, url, results)

    return pl.DataFrame(results)



def format_reference(work: dict) -> str | None:
    """Format available bibliographic metadata as a semicolon-safe citation."""
    authors = work.get("authorships") or []
    name = next(
        ((entry.get("author") or {}).get("display_name") for entry in authors
         if (entry.get("author") or {}).get("display_name")), None
    )
    source = ((work.get("primary_location") or {}).get("source") or {}).get("display_name")
    biblio = work.get("biblio") or {}
    pages = "-".join(str(page) for page in (biblio.get("first_page"), biblio.get("last_page")) if page)
    pieces = [oa_name_format(name) if name else None, work.get("publication_year"),
              work.get("title"), source,
              f"v. {biblio['volume']}" if biblio.get("volume") else None,
              f"n. {biblio['issue']}" if biblio.get("issue") else None,
              f"p. {pages}" if pages else None, work.get("doi")]
    # A bare year, volume or DOI alone is not a useful bibliographic citation.
    if not (name or work.get("title") or source):
        return None
    return ", ".join(str(value).replace(";", ",").strip() for value in pieces if value)


def resolve_references(session: requests.Session, url: str, results: list[dict]) -> None:
    """Resolve each unique OpenAlex ID once, in batches of at most 100."""
    ids = list(dict.fromkeys(
        reference.strip() for row in results
        for reference in (row.get("References") or "").split(";") if reference.strip()
    ))
    citations = {}
    for start in range(0, len(ids), 100):
        batch = ids[start:start + 100]
        response = session.get(url, params={
            "search": None, "cursor": None,
            "filter": "ids.openalex:" + "|".join(batch),
            "corpus": "all",
            "per_page": 100,
            "select": "id,authorships,title,publication_year,primary_location,biblio,doi",
        }, timeout=60)
        response.raise_for_status()
        data = response.json()
        for work in data.get("results", []):
            citation = format_reference(work)
            if work.get("id") and citation:
                citations[work["id"]] = citation
        # OpenAlex may resolve a merged identifier to a different canonical ID.
        for merged in data.get("meta", {}).get("merged_ids") or []:
            old_id, new_id = merged.get("id"), merged.get("merge_into_id")
            if old_id and new_id in citations:
                citations[old_id] = citations[new_id]
    for row in results:
        refs = row.get("References")
        if refs:
            row["References"] = "; ".join(citations.get(ref.strip(), ref.strip()) for ref in refs.split(";"))


def oa_name_format(name: str):
    parts = name.lower().split()
    if not parts:
        return ""

    lastnames = parts[-1]
    initials = " ".join(f"{part[0]}." for part in parts[:-1])
    return f"{lastnames} {initials}"


def format_openalex_response(article):
    primary_loc = article.get("primary_location") or {}
    source_obj = primary_loc.get("source") or {}
    source_name = source_obj.get("display_name").lower() if source_obj else None

    authors_list = [
        oa_name_format(author.get("author", {}).get("display_name"))
        for author in article.get("authorships", [])
        if author.get("author") and author.get("author", {}).get("display_name")
    ]
    authors_str = "; ".join(authors_list).lower().strip() if authors_list else None

    keywords_list = [
        keyword.get("display_name").lower()
        for keyword in article.get("keywords", [])
        if keyword.get("display_name")
    ]
    keywords_str = "; ".join(keywords_list).lower().strip() if keywords_list else None

    abstract_text = construct_abstract(article.get("abstract_inverted_index"))

    referenced_works = article.get("referenced_works", [])
    references_str = "; ".join(referenced_works) if referenced_works else None

    return {
        "Author": authors_str,
        "Title": article.get("title"),
        "Year": str(article.get("publication_year")),
        "Source": source_name,
        "DOI": article.get("doi"),
        "Abstract": abstract_text,
        "Keyword": keywords_str,
        "References": references_str,
        "Type": article.get("type"),
        "_database": "openalex",
    }


def construct_abstract(inverted_index: dict) -> str | None:
    if not inverted_index:
        return None

    words_in_order = []
    for word, positions in inverted_index.items():
        for pos in positions:
            words_in_order.append((pos, word))

    words_in_order.sort(key=lambda x: x[0])

    return " ".join(word.lower().replace('"', "").strip() for _, word in words_in_order)
