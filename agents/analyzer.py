"""
Analysis Agent — synthesizes patterns across collected job descriptions.

Uses the Claude API to analyze multiple JDs and extract structural patterns,
tone, common sections, and best practices to inform the writer agent.
"""

import anthropic
from rich.console import Console

from agents import AnalysisResult, JobDescription

console = Console()

ANALYSIS_SYSTEM_PROMPT = """You are an expert HR and talent acquisition analyst. Your job is to analyze
a collection of real job descriptions and extract actionable patterns that will be used to write
a new, best-in-class job description.

Be specific and detailed in your analysis. Cite examples from the JDs you're reviewing.
Focus on what makes each JD effective or ineffective."""

ANALYSIS_USER_PROMPT = """I've collected the following job descriptions for "{role}" roles from leading companies.
Please analyze them in detail and provide a structured report covering:

## 1. Structural Patterns
- What sections do most JDs include? In what order?
- What's the typical length?
- How are they formatted (bullets, paragraphs, headers)?

## 2. Tone & Voice
- What tone do the best JDs use?
- How do they balance professionalism with personality?
- How do they address the candidate (you, we, the team)?

## 3. Role Description Patterns
- How do they describe the role's impact and purpose?
- How do they frame the "why" of the role?
- Do they lead with the mission or the tactical work?

## 4. Requirements & Qualifications
- How do they structure must-haves vs nice-to-haves?
- What's the typical number of requirements listed?
- How do they handle years of experience?
- Do they use inclusive language?

## 5. Compensation & Benefits
- How are comp and benefits presented?
- What perks and benefits are highlighted?

## 6. Standout Elements
- What makes the best JDs in this set stand out?
- Any unique sections or creative approaches?
- What would you steal from each JD?

## 7. Weaknesses to Avoid
- What common mistakes or weak patterns do you see?
- What's missing from the weaker JDs?

---

Here are the job descriptions:

{jd_content}
"""


class AnalysisAgent:
    """Analyzes patterns across collected job descriptions using Claude."""

    def __init__(self, api_key: str | None = None):
        self.client = anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()

    def analyze(self, job_descriptions: list[JobDescription], role: str) -> AnalysisResult:
        """Analyze a collection of JDs and return structured insights."""
        if not job_descriptions:
            return AnalysisResult(
                raw_analysis="No job descriptions were found to analyze.",
                num_jds_analyzed=0,
            )

        console.print(f"[bold blue]📊 Analyzing[/] {len(job_descriptions)} job descriptions...\n")

        # Format JDs for the prompt
        jd_content = self._format_jds(job_descriptions)

        # Call Claude for analysis
        message = self.client.messages.create(
            model="claude-sonnet-4-5-20250929",
            max_tokens=4096,
            system=ANALYSIS_SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": ANALYSIS_USER_PROMPT.format(role=role, jd_content=jd_content),
                }
            ],
        )

        analysis_text = message.content[0].text
        console.print("[green]✓[/] Analysis complete\n")

        return AnalysisResult(
            raw_analysis=analysis_text,
            num_jds_analyzed=len(job_descriptions),
        )

    @staticmethod
    def _format_jds(jds: list[JobDescription]) -> str:
        """Format job descriptions for inclusion in the analysis prompt."""
        parts = []
        for i, jd in enumerate(jds, 1):
            parts.append(
                f"### JD #{i}: {jd.title} — {jd.company}\n"
                f"Source: {jd.source} | URL: {jd.url}\n\n"
                f"{jd.content[:5000]}\n"  # cap individual JDs to keep within context
            )
        return "\n---\n\n".join(parts)
