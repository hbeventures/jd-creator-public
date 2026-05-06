"""
Founder Voice agent — synthesizes hiring philosophy from a list of founders/operators
the user admires. Founders rarely post JDs themselves, so we ask Claude to surface
how they publicly talk about hiring (essays, interviews, careers pages they wrote).

Cached to profiles/founders/<slug>.json.
"""

import json
import re
from pathlib import Path

import anthropic
from rich.console import Console

console = Console()

FOUNDERS_DIR = Path(__file__).parent.parent / "profiles" / "founders"


SYNTHESIS_PROMPT = """You are an expert at reading founders and operators for their hiring philosophy.

I'm going to give you a name. Synthesize what is publicly known about how this person
thinks about hiring, talent, and team-building — drawing from their essays, interviews,
podcasts, public memos, and the careers pages of companies they've led.

Be specific. Quote phrases when you remember them. Avoid generic platitudes.
If you don't know who this person is or have no signal on their hiring philosophy,
say so honestly — return null fields, don't fabricate.

Return ONLY this JSON, no markdown fences:

{{
  "name": "{name}",
  "known": true|false,
  "summary": "2-3 sentence summary of how they think about hiring",
  "what_they_optimize_for": ["specific qualities they hire for"],
  "what_they_avoid": ["specific anti-patterns they reject"],
  "signature_phrases": ["actual phrases or memes associated with their hiring style"],
  "applicable_techniques": ["concrete moves a JD writer could borrow from them"],
  "sources": ["essays, talks, books, or memos that inform this — be specific"]
}}
"""


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


class FounderVoiceAgent:
    """Synthesizes hiring philosophy from named founders/operators we admire."""

    def __init__(self, api_key: str | None = None, use_web_search: bool = True):
        self.client = anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()
        self.use_web_search = use_web_search

    def synthesize(self, names: list[str], rebuild: bool = False) -> list[dict]:
        """Return a hiring-philosophy profile for each named founder. Cached per founder."""
        FOUNDERS_DIR.mkdir(parents=True, exist_ok=True)
        out = []
        for name in names:
            name = name.strip()
            if not name:
                continue
            cache = FOUNDERS_DIR / f"{_slug(name)}.json"
            if cache.exists() and not rebuild:
                console.print(f"  [green]✓[/] Loaded founder profile: {name}")
                out.append(json.loads(cache.read_text(encoding="utf-8")))
                continue

            console.print(f"  [bold blue]🧠 Synthesizing[/] hiring philosophy: {name}")
            profile = self._call_claude(name)
            cache.write_text(json.dumps(profile, indent=2), encoding="utf-8")
            out.append(profile)
        return out

    def _call_claude(self, name: str) -> dict:
        prompt = SYNTHESIS_PROMPT.format(name=name)
        kwargs = dict(
            model="claude-sonnet-4-5-20250929",
            max_tokens=2048,
            messages=[{"role": "user", "content": prompt}],
        )
        if self.use_web_search:
            kwargs["tools"] = [{
                "type": "web_search_20250305",
                "name": "web_search",
                "max_uses": 5,
            }]

        try:
            message = self.client.messages.create(**kwargs)
        except Exception as exc:  # web search may be unavailable on some orgs
            if "tools" in kwargs:
                console.print(f"    [yellow]⚠[/] web search unavailable, falling back to training data ({exc.__class__.__name__})")
                kwargs.pop("tools", None)
                message = self.client.messages.create(**kwargs)
            else:
                raise

        # Find the last text block — web-search runs may interleave tool blocks
        text = ""
        for block in message.content:
            if getattr(block, "type", None) == "text":
                text = block.text
        text = text.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1].rsplit("```", 1)[0]
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"name": name, "known": False, "summary": "Could not parse model response."}

    @staticmethod
    def format_for_prompt(profiles: list[dict]) -> str:
        """Format a list of founder profiles for injection into the writer prompt."""
        known = [p for p in profiles if p.get("known")]
        if not known:
            return ""

        lines = ["## Founder Philosophy Inspiration"]
        lines.append(
            "The hiring manager admires the following operators. "
            "Borrow texture, sharp opinions, and signature moves from how THEY think about hiring. "
            "Don't quote them directly — internalize their thinking and let it inform tone, "
            "what's emphasized, what's filtered out, and how requirements are framed."
        )
        for p in known:
            lines.append(f"\n### {p.get('name', '')}")
            if p.get("summary"):
                lines.append(f"_{p['summary']}_")
            for k, label in [
                ("what_they_optimize_for", "Optimizes for"),
                ("what_they_avoid", "Avoids"),
                ("signature_phrases", "Signature phrases"),
                ("applicable_techniques", "Borrowable techniques"),
            ]:
                items = p.get(k) or []
                if items:
                    lines.append(f"- **{label}:** " + "; ".join(items))
        return "\n".join(lines)
