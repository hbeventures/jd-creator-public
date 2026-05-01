"""
Research Agent — finds and extracts job descriptions from company career pages.

Supports Greenhouse, Lever, and Ashby ATS platforms via their public APIs,
plus generic career page scraping as a fallback.
"""

import asyncio
import html
import re
from bs4 import BeautifulSoup
import httpx
from rich.console import Console

from agents import JobDescription

console = Console()


class ResearchAgent:
    """Researches job descriptions from company career pages and ATS platforms."""

    TIMEOUT = 15.0  # seconds per request

    def __init__(self):
        self.client = httpx.AsyncClient(
            timeout=self.TIMEOUT,
            follow_redirects=True,
            headers={"User-Agent": "JD-Creator-Research/1.0"},
        )

    async def close(self):
        await self.client.aclose()

    async def research(
        self, companies: list[dict], role: str
    ) -> list[JobDescription]:
        """Research job descriptions across all companies for a given role."""
        console.print(f"\n[bold blue]🔍 Researching:[/] '{role}' across {len(companies)} companies\n")

        all_jds: list[JobDescription] = []
        tasks = [self._research_company(company, role) for company in companies]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for company, result in zip(companies, results):
            name = company["name"]
            if isinstance(result, Exception):
                console.print(f"  [red]✗[/] {name}: Error — {result}")
            elif not result:
                console.print(f"  [yellow]–[/] {name}: No matching roles found")
            else:
                console.print(f"  [green]✓[/] {name}: Found {len(result)} matching role(s)")
                all_jds.extend(result)

        console.print(f"\n[bold]Total JDs collected: {len(all_jds)}[/]\n")
        return all_jds

    async def _research_company(
        self, company: dict, role: str
    ) -> list[JobDescription]:
        """Research a single company across all ATS platforms."""
        name = company["name"]
        slug = company.get("slug", self._derive_slug(name))
        urls = company.get("urls", [])

        jds: list[JobDescription] = []

        # Try all ATS platforms in parallel
        ats_results = await asyncio.gather(
            self._try_greenhouse(slug, role, name),
            self._try_lever(slug, role, name),
            self._try_ashby(slug, role, name),
            return_exceptions=True,
        )

        for result in ats_results:
            if isinstance(result, list):
                jds.extend(result)

        # If direct URLs were provided, scrape those too
        if urls:
            scrape_tasks = [self._scrape_url(url, name) for url in urls]
            scrape_results = await asyncio.gather(*scrape_tasks, return_exceptions=True)
            for result in scrape_results:
                if isinstance(result, JobDescription):
                    jds.append(result)

        return jds

    # ── ATS: Greenhouse ──────────────────────────────────────────────

    async def _try_greenhouse(
        self, slug: str, role: str, company_name: str
    ) -> list[JobDescription]:
        """Fetch jobs from Greenhouse boards API."""
        list_url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"
        try:
            resp = await self.client.get(list_url)
            if resp.status_code != 200:
                return []

            data = resp.json()
            jobs = data.get("jobs", [])
            role_keywords = self._extract_keywords(role)
            matching = self._rank_matches(jobs, "title", role_keywords)

            if not matching:
                return []

            # Fetch full descriptions for matching jobs
            jds = []
            for job in matching[:5]:  # cap at 5 per company
                detail_url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs/{job['id']}"
                try:
                    detail_resp = await self.client.get(detail_url)
                    if detail_resp.status_code == 200:
                        detail = detail_resp.json()
                        content = detail.get("content", "")
                        jds.append(
                            JobDescription(
                                company=company_name,
                                title=detail.get("title", job.get("title", "")),
                                url=detail.get("absolute_url", ""),
                                content=self._html_to_text(content),
                                html_content=content,
                                source="greenhouse",
                            )
                        )
                except httpx.HTTPError:
                    continue

            return jds

        except httpx.HTTPError:
            return []

    # ── ATS: Lever ───────────────────────────────────────────────────

    async def _try_lever(
        self, slug: str, role: str, company_name: str
    ) -> list[JobDescription]:
        """Fetch jobs from Lever postings API."""
        list_url = f"https://api.lever.co/v0/postings/{slug}"
        try:
            resp = await self.client.get(list_url)
            if resp.status_code != 200:
                return []

            jobs = resp.json()
            if not isinstance(jobs, list):
                return []

            role_keywords = self._extract_keywords(role)
            matching = self._rank_matches(jobs, "text", role_keywords)

            jds = []
            for job in matching[:5]:
                # Lever includes description in the list response
                description = job.get("descriptionPlain", "")
                lists_content = ""
                for lst in job.get("lists", []):
                    lists_content += f"\n\n{lst.get('text', '')}:\n"
                    lists_content += "\n".join(
                        f"• {item}" for item in lst.get("content", "").split("\n") if item.strip()
                    )

                full_content = f"{description}\n{lists_content}".strip()

                jds.append(
                    JobDescription(
                        company=company_name,
                        title=job.get("text", ""),
                        url=job.get("hostedUrl", ""),
                        content=full_content if full_content else self._html_to_text(job.get("description", "")),
                        html_content=job.get("description", ""),
                        source="lever",
                    )
                )

            return jds

        except httpx.HTTPError:
            return []

    # ── ATS: Ashby ───────────────────────────────────────────────────

    async def _try_ashby(
        self, slug: str, role: str, company_name: str
    ) -> list[JobDescription]:
        """Fetch jobs from Ashby job board API."""
        list_url = f"https://api.ashbyhq.com/posting-api/job-board/{slug}"
        try:
            resp = await self.client.get(list_url)
            if resp.status_code != 200:
                return []

            data = resp.json()
            jobs = data.get("jobs", [])
            role_keywords = self._extract_keywords(role)
            matching = self._rank_matches(jobs, "title", role_keywords)

            jds = []
            for job in matching[:5]:
                # Try to get the full job description
                job_id = job.get("id", "")
                description = job.get("descriptionHtml", "") or job.get("description", "")

                # Try fetching individual job for more detail
                if job_id:
                    try:
                        detail_url = f"https://api.ashbyhq.com/posting-api/job-board/{slug}/job/{job_id}"
                        detail_resp = await self.client.get(detail_url)
                        if detail_resp.status_code == 200:
                            detail = detail_resp.json()
                            description = detail.get("descriptionHtml", "") or detail.get("description", description)
                    except httpx.HTTPError:
                        pass

                posting_url = f"https://jobs.ashbyhq.com/{slug}/{job_id}" if job_id else ""

                jds.append(
                    JobDescription(
                        company=company_name,
                        title=job.get("title", ""),
                        url=job.get("jobUrl", posting_url),
                        content=self._html_to_text(description) if "<" in description else description,
                        html_content=description if "<" in description else "",
                        source="ashby",
                    )
                )

            return jds

        except httpx.HTTPError:
            return []

    # ── Generic URL scraping ─────────────────────────────────────────

    async def _scrape_url(self, url: str, company_name: str) -> JobDescription | None:
        """Scrape a specific job posting URL."""
        try:
            resp = await self.client.get(url)
            if resp.status_code != 200:
                return None

            soup = BeautifulSoup(resp.text, "html.parser")

            # Remove script/style elements
            for tag in soup(["script", "style", "nav", "footer", "header"]):
                tag.decompose()

            # Try to find the job title
            title = ""
            title_tag = soup.find("h1")
            if title_tag:
                title = title_tag.get_text(strip=True)

            # Try to find the main content area
            main = soup.find("main") or soup.find("article") or soup.find(class_=re.compile(r"job|posting|description", re.I))
            if main:
                content = main.get_text(separator="\n", strip=True)
            else:
                content = soup.get_text(separator="\n", strip=True)

            # Clean up excessive whitespace
            content = re.sub(r"\n{3,}", "\n\n", content)

            return JobDescription(
                company=company_name,
                title=title,
                url=url,
                content=content[:10000],  # cap length
                html_content=str(main) if main else "",
                source="scraped",
            )

        except httpx.HTTPError:
            return None

    # ── Helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _derive_slug(name: str) -> str:
        """Derive an ATS slug from a company name."""
        return re.sub(r"[^a-z0-9]+", "", name.lower())

    @staticmethod
    def _extract_keywords(role: str) -> list[str]:
        """Extract meaningful keywords from a role string."""
        stop_words = {"a", "an", "the", "and", "or", "of", "for", "in", "at", "to", "is"}
        words = role.lower().split()
        return [w for w in words if w not in stop_words and len(w) > 1]

    @staticmethod
    def _rank_matches(jobs: list[dict], title_key: str, role_keywords: list[str]) -> list[dict]:
        """Rank and filter jobs by keyword relevance. Returns best matches first."""
        scored = []
        for job in jobs:
            title_lower = job.get(title_key, "").lower()
            matches = sum(1 for kw in role_keywords if kw in title_lower)
            if matches >= max(1, len(role_keywords) // 2):
                scored.append((matches, job))
        # Sort by match count descending — most relevant first
        scored.sort(key=lambda x: x[0], reverse=True)
        return [job for _, job in scored]

    @staticmethod
    def _html_to_text(raw: str) -> str:
        """Convert HTML to clean plain text."""
        if not raw:
            return ""
        # Unescape HTML entities (Greenhouse returns entity-encoded HTML)
        unescaped = html.unescape(raw)
        soup = BeautifulSoup(unescaped, "html.parser")
        # Convert list items to bullet points
        for li in soup.find_all("li"):
            li.insert_before("• ")
        text = soup.get_text(separator="\n", strip=True)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text
