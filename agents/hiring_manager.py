"""
Hiring Manager profile — captures WHO is using the tool and WHY.

Persisted at profiles/hiring_manager.json (or profiles/hiring_manager_<slug>.json
when scoped to a specific company). The writer uses this to give the JD voice
and conviction beyond what structural research alone can produce.
"""

import json
from dataclasses import dataclass, field, asdict
from pathlib import Path

from rich.console import Console
from rich.prompt import Prompt

console = Console()

PROFILES_DIR = Path(__file__).parent.parent / "profiles"


@dataclass
class HiringManagerProfile:
    """The person using the tool — name, role, philosophy, purpose."""
    name: str = ""
    role: str = ""
    company: str = ""
    hiring_philosophy: str = ""
    role_story: str = ""           # why this role exists, the narrative
    success_at_90_days: str = ""   # what success looks like

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "HiringManagerProfile":
        return cls(**{k: data.get(k, "") for k in cls.__dataclass_fields__})

    def is_empty(self) -> bool:
        return not any([self.name, self.role, self.company, self.hiring_philosophy,
                        self.role_story, self.success_at_90_days])

    def format_for_prompt(self) -> str:
        """Format this profile for injection into the writer system prompt."""
        if self.is_empty():
            return ""

        lines = ["## Hiring Manager Context"]
        lines.append(
            "This JD is being written by a real person with a real point of view. "
            "Honor it. The voice should feel like it came from them."
        )
        if self.name and self.role:
            who = f"**{self.name}**, {self.role}"
            if self.company:
                who += f" at **{self.company}**"
            lines.append(f"\n**Who's hiring:** {who}")
        if self.hiring_philosophy:
            lines.append(f"\n**Their hiring philosophy:** {self.hiring_philosophy}")
        if self.role_story:
            lines.append(f"\n**Why this role exists:** {self.role_story}")
        if self.success_at_90_days:
            lines.append(f"\n**What success looks like at 90 days:** {self.success_at_90_days}")
        return "\n".join(lines)


def _path_for(slug: str | None) -> Path:
    name = "hiring_manager.json" if not slug else f"hiring_manager_{slug.lower()}.json"
    return PROFILES_DIR / name


def load_hiring_manager(slug: str | None = None) -> HiringManagerProfile | None:
    """Load a saved hiring manager profile from disk."""
    path = _path_for(slug)
    if not path.exists():
        return None
    try:
        return HiringManagerProfile.from_dict(json.loads(path.read_text(encoding="utf-8")))
    except (json.JSONDecodeError, TypeError):
        return None


def save_hiring_manager(profile: HiringManagerProfile, slug: str | None = None) -> Path:
    """Save a hiring manager profile to disk."""
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    path = _path_for(slug)
    path.write_text(json.dumps(profile.to_dict(), indent=2), encoding="utf-8")
    console.print(f"[green]✓[/] Saved hiring manager profile: {path}")
    return path


def interactive_intake(slug: str | None = None,
                       existing: HiringManagerProfile | None = None) -> HiringManagerProfile:
    """Walk the user through the 'who are you' intake. Reuses existing values as defaults."""
    e = existing or HiringManagerProfile()
    console.print("\n[bold blue]👤 Who are you?[/] (this shapes the voice of the JD)\n")

    name = Prompt.ask("Your name", default=e.name or None)
    role = Prompt.ask("Your role / title", default=e.role or None)
    company = Prompt.ask("Your company", default=e.company or None)
    philosophy = Prompt.ask(
        "Your hiring philosophy (one or two sentences — what do you optimize for?)",
        default=e.hiring_philosophy or None,
    )
    story = Prompt.ask(
        "Why does THIS role exist now? (the story, not the job spec)",
        default=e.role_story or None,
    )
    success = Prompt.ask(
        "What does success look like 90 days in?",
        default=e.success_at_90_days or None,
    )

    profile = HiringManagerProfile(
        name=name or "",
        role=role or "",
        company=company or "",
        hiring_philosophy=philosophy or "",
        role_story=story or "",
        success_at_90_days=success or "",
    )
    save_hiring_manager(profile, slug)
    return profile
