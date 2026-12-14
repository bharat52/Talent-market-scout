import os
import httpx
from langchain_core.tools import tool

@tool
def search_adzuna_jobs(
    what: str,
    where: str,
    country: str = "in",
    max_days_old: int = 30,
    page: int = 1,
    results_per_page: int = 50,
) -> list[dict]:
    """Search real job postings from the Adzuna Jobs API."""
    app_id = os.getenv("ADZUNA_APP_ID")
    app_key = os.getenv("ADZUNA_APP_KEY")
    url = f"https://api.adzuna.com/v1/api/jobs/{country}/search/{page}"
    params = {
        "app_id": app_id,
        "app_key": app_key,
        "what": what,
        "where": where,
        "max_days_old": max_days_old,
        "results_per_page": results_per_page,
        "content-type": "application/json",
    }
    try:
        resp = httpx.get(url, params=params, timeout=15.0)
        resp.raise_for_status()
        results = resp.json().get("results", [])
        return [
            {
                "id": str(j.get("id", "")),
                "title": j.get("title", ""),
                "company": j.get("company", {}).get("display_name", "Unknown"),
                "location": j.get("location", {}).get("display_name", ""),
                "salary_min": j.get("salary_min"),
                "salary_max": j.get("salary_max"),
                "created": j.get("created", ""),
                "description": j.get("description", "")[:600],
            }
            for j in results
        ]
    except Exception as e:
        return [{"error": f"Adzuna API error: {str(e)}"}]