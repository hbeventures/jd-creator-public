"""
Voice Profiler Agent — builds a tone/voice/style profile from a company's existing JDs.

Scrapes a company's current job postings and uses Claude to analyze their
writing patterns, creating a reusable voice profile that the writer agent
can use to match the company's established tone and style.
"""

import json
from pathlib import Path

import anthropic
import httpx
from rich.console import Console

from agents import JobDescription

console = Console()

PROFILES_DIR = Path(__file__).parent.parent / "profiles"

PROFILER_PROMPT = """You are an expert brand voice analyst. I'm giving you all of the current job descriptions
from a company called "{company_name}". Analyze them carefully and produce a detailed voice profile
that captures exactly how this company writes job descriptions.

Your analysis should be specific and actionable — someone reading this profile should be able to
write a new JD that sounds like it came from this company.

Produce a JSON object with the following structure:

{{
  "company_name": "{company_name}",
  "summary": "2-3 sentence summary of the company's JD voice and style",
  "tone": "specific tone descriptors (e.g., 'direct, mission-driven, pragmatic')",
  "formality_level": "scale of 1-10 where 1 is very casual and 10 is very formal",
  "candidate_address": "how they address the candidate (you/we/they/the candidate)",
  "company_narrative": "how they describe themselves — key phrases, positioning, mission statement patterns",
  "structure_pattern": [
    "ordered list of sections they typically use, e.g. 'Mission statement', 'About the role', 'Responsibilities', etc."
  ],
  "writing_patterns": {{
    "sentence_style": "short/long, simple/complex, etc.",
    "bullet_style": "how they format bullet points — start with verbs? fragments? full sentences?",
    "emphasis_style": "how they emphasize things — bold, caps, specific phrasing",
    "jargon_level": "how much industry/company-specific jargon they use"
  }},
  "recurring_phrases": ["exact phrases or patterns that appear across multiple JDs"],
  "values_signals": ["what values they consistently signal in their JDs"],
  "requirements_style": "how they frame requirements — strict/flexible, years of experience patterns, etc.",
  "unique_elements": ["anything distinctive about their JD style that should be preserved"],
  "about_company_boilerplate": "the standard company description they reuse (if any), cleaned up for reuse",
  "dos": ["specific things to DO when writing in this voice"],
  "donts": ["specific things to AVOID when writing in this voice"]
}}

Return ONLY the JSON object, no markdown code fences or other text.

Here are all their current job descriptions:

{jd_content}
"""


class VoiceProfiler:
    """Builds a voice/tone profile from a company's existing job descriptions."""

    def __init__(self, api_key: str | None = None):
        self.client = anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()

    async def build_profile(self, company_name: str, company_slug: str | None = None) -> dict:
        """Scrape a company's JDs and build a voice profile."""
        console.print(f"\n[bold blue]🎨 Building voice profile[/] for {company_name}...\n")

        # Fetch all JDs from the company
        slug = company_slug or company_name.lower().replace(" ", "")
        jds = await self._fetch_all_jds(slug, company_name)

        if not jds:
            console.print(f"[red]✗[/] Could not find any JDs for {company_name}")
            return {}

        console.print(f"  [green]✓[/] Found {len(jds)} existing JDs")

        # Analyze with Claude
        profile = self._analyze_voice(company_name, jds)

        # Save the profile
        self._save_profile(company_name, profile)

        return profile

    async def _fetch_all_jds(self, slug: str, company_name: str) -> list[JobDescription]:
        """Fetch all JDs from a company across ATS platforms."""
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            jds = []

            # Try Ashby
            try:
                resp = await client.get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
                if resp.status_code == 200:
                    for job in resp.json().get("jobs", []):
                        jds.append(JobDescription(
                            company=company_name,
                            title=job.get("title", ""),
                            url=job.get("jobUrl", ""),
                            content=job.get("descriptionPlain", ""),
                            source="ashby",
                        ))
            except httpx.HTTPError:
                pass

            # Try Greenhouse
            try:
                import html as html_mod
                from bs4 import BeautifulSoup
                resp = await client.get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs")
                if resp.status_code == 200:
                    for job in resp.json().get("jobs", []):
                        detail_resp = await client.get(
                            f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs/{job['id']}"
                        )
                        if detail_resp.status_code == 200:
                            detail = detail_resp.json()
                            raw_content = detail.get("content", "")
                            unescaped = html_mod.unescape(raw_content)
                            text = BeautifulSoup(unescaped, "html.parser").get_text(separator="\n", strip=True)
                            jds.append(JobDescription(
                                company=company_name,
                                title=detail.get("title", ""),
                                url=detail.get("absolute_url", ""),
                                content=text,
                                source="greenhouse",
                            ))
            except httpx.HTTPError:
                pass

            # Try Lever
            try:
                resp = await client.get(f"https://api.lever.co/v0/postings/{slug}")
                if resp.status_code == 200:
                    for job in resp.json():
                        if isinstance(job, dict):
                            jds.append(JobDescription(
                                company=company_name,
                                title=job.get("text", ""),
                                url=job.get("hostedUrl", ""),
                                content=job.get("descriptionPlain", ""),
                                source="lever",
                            ))
            except httpx.HTTPError:
                pass

            return jds

    def _analyze_voice(self, company_name: str, jds: list[JobDescription]) -> dict:
        """Use Claude to analyze the voice/tone across all JDs."""
        console.print("  [bold blue]📊 Analyzing[/] voice patterns...")

        jd_content = "\n\n---\n\n".join(
            f"### {jd.title}\n{jd.content[:4000]}" for jd in jds
        )

        message = self.client.messages.create(
            model="claude-sonnet-4-5-20250929",
            max_tokens=4096,
            messages=[{
                "role": "user",
                "content": PROFILER_PROMPT.format(
                    company_name=company_name,
                    jd_content=jd_content,
                ),
            }],
        )

        raw = message.content[0].text.strip()

        # Parse JSON (handle potential markdown fences)
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[1].rsplit("```", 1)[0]

        profile = json.loads(raw)
        console.print("  [green]✓[/] Voice profile built\n")
        return profile

    def _save_profile(self, company_name: str, profile: dict):
        """Save the voice profile to disk."""
        PROFILES_DIR.mkdir(parents=True, exist_ok=True)
        slug = company_name.lower().replace(" ", "_")
        path = PROFILES_DIR / f"{slug}.json"
        path.write_text(json.dumps(profile, indent=2), encoding="utf-8")
        console.print(f"  [green]✓[/] Saved voice profile: {path}")

    @staticmethod
    def load_profile(company_name: str) -> dict | None:
        """Load a previously saved voice profile."""
        slug = company_name.lower().replace(" ", "_")
        path = PROFILES_DIR / f"{slug}.json"
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        return None
