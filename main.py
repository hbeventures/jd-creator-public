#!/usr/bin/env python3
"""
JD Creator — Research-driven job description generator.

Researches real job descriptions from top companies, analyzes patterns,
and generates a polished JD ready for posting on Ashby or similar platforms.

Usage:
    python main.py --companies "Ramp,Brex,Figma" --role "Lifecycle Marketing"
    python main.py --config config.yaml
    python main.py --companies "Ramp,Brex" --role "Lifecycle Marketing" --your-company yourcompany
    python main.py --role "Lifecycle Marketing" --interactive
"""

import argparse
import asyncio
import os
import sys
from datetime import datetime
from pathlib import Path

import yaml
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown

from agents import AnalysisResult, OutputConfig, ResearchResult
from agents.researcher import ResearchAgent
from agents.analyzer import AnalysisAgent
from agents.writer import WriterAgent
from agents.voice_profiler import VoiceProfiler
from agents.hiring_manager import (
    HiringManagerProfile,
    load_hiring_manager,
    save_hiring_manager,
    interactive_intake,
)
from agents.founder_voice import FounderVoiceAgent

console = Console()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Research-driven job description generator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--config", "-c",
        type=str,
        help="Path to YAML config file",
    )
    parser.add_argument(
        "--companies",
        type=str,
        help="Comma-separated list of companies to research (e.g. 'Ramp,Brex,Figma')",
    )
    parser.add_argument(
        "--role", "-r",
        type=str,
        help="Role to search for (e.g. 'Lifecycle Marketing')",
    )
    parser.add_argument(
        "--your-company",
        type=str,
        help="Your company slug (e.g. 'ramp') — scrapes your JDs to build a voice profile",
    )
    parser.add_argument(
        "--your-company-name",
        type=str,
        help="Your company display name (e.g. 'Ramp') — defaults to titlecased slug",
    )
    parser.add_argument(
        "--role-context",
        type=str,
        default="",
        help="Specific requirements or context from the hiring manager (free text)",
    )
    parser.add_argument(
        "--role-title",
        type=str,
        help="Exact role title for the output JD (defaults to --role value)",
    )
    parser.add_argument(
        "--department",
        type=str,
        default="",
        help="Department for the output JD",
    )
    parser.add_argument(
        "--location",
        type=str,
        default="",
        help="Location for the output JD",
    )
    parser.add_argument(
        "--salary-range",
        type=str,
        default="",
        help="Salary range for the output JD",
    )
    parser.add_argument(
        "--output-dir", "-o",
        type=str,
        default="output",
        help="Directory for output files (default: output/)",
    )
    parser.add_argument(
        "--skip-research",
        action="store_true",
        help="Skip research phase (use for testing the writer with no input JDs)",
    )
    parser.add_argument(
        "--rebuild-profile",
        action="store_true",
        help="Force rebuild the voice profile even if one already exists",
    )

    # Hiring manager intake (who YOU are)
    parser.add_argument(
        "--interactive", "-i",
        action="store_true",
        help="Walk through an interactive intake of who you are and what you're hiring for",
    )
    parser.add_argument("--your-name", type=str, help="Your name (the hiring manager)")
    parser.add_argument("--your-role", type=str, help="Your role/title (e.g. 'Head of Marketing')")
    parser.add_argument(
        "--your-philosophy", type=str,
        help="Your hiring philosophy (one or two sentences — what you optimize for)",
    )
    parser.add_argument(
        "--role-story", type=str,
        help="Why this role exists now (the narrative, not the spec)",
    )
    parser.add_argument(
        "--success-90", type=str,
        help="What success looks like 90 days into the role",
    )
    parser.add_argument(
        "--rebuild-manager-profile", action="store_true",
        help="Force rebuild the hiring manager profile via interactive intake",
    )

    # Inspiration sources (companies + founders we admire)
    parser.add_argument(
        "--founders", type=str, default="",
        help="Comma-separated founders/operators we admire (e.g. 'Patrick Collison,Tobi Lütke')",
    )
    parser.add_argument(
        "--rebuild-founders", action="store_true",
        help="Force rebuild founder philosophy profiles even if cached",
    )
    parser.add_argument(
        "--no-web-search", action="store_true",
        help="Disable web search when synthesizing founder philosophy (use Claude training data only)",
    )

    return parser.parse_args()


def load_config(config_path: str) -> dict:
    """Load configuration from a YAML file."""
    with open(config_path, "r") as f:
        return yaml.safe_load(f)


def build_config_from_args(args: argparse.Namespace) -> dict:
    """Build a config dict from CLI arguments."""
    if args.config:
        config = load_config(args.config)
    else:
        if not args.companies or not args.role:
            # Allow --role with --interactive or --skip-research without --companies
            if args.role and (args.interactive or args.skip_research):
                config = {"companies": [], "role": args.role, "output": {}}
            else:
                console.print("[red]Error:[/] Either --config or both --companies and --role are required.")
                sys.exit(1)
        else:
            company_names = [c.strip() for c in args.companies.split(",")]
            config = {
                "companies": [{"name": name} for name in company_names],
                "role": args.role,
                "output": {},
            }

    # CLI args override config file values
    output = config.get("output", {})

    company_name = "Your Company"
    if args.your_company_name:
        company_name = args.your_company_name
    elif args.your_company:
        company_name = args.your_company.title()

    if company_name != "Your Company" or "company_name" not in output:
        output.setdefault("company_name", company_name)
    if args.your_company_name:
        output["company_name"] = args.your_company_name
    if args.role_title:
        output["role_title"] = args.role_title
    if args.department:
        output["department"] = args.department
    if args.location:
        output["location"] = args.location
    if args.salary_range:
        output["salary_range"] = args.salary_range

    config["output"] = output

    # Voice profile settings
    if args.your_company:
        config["your_company_slug"] = args.your_company
        config["your_company_name"] = company_name
    if args.role_context:
        config["role_context"] = args.role_context
    if args.rebuild_profile:
        config["rebuild_profile"] = True

    # Hiring manager + founder settings
    config["interactive"] = args.interactive
    config["rebuild_manager_profile"] = args.rebuild_manager_profile
    config["hiring_manager_overrides"] = {
        "name": args.your_name or "",
        "role": args.your_role or "",
        "company": args.your_company_name or "",
        "hiring_philosophy": args.your_philosophy or "",
        "role_story": args.role_story or "",
        "success_at_90_days": args.success_90 or "",
    }
    config["founders"] = [f.strip() for f in args.founders.split(",") if f.strip()]
    config["rebuild_founders"] = args.rebuild_founders
    config["use_web_search"] = not args.no_web_search

    return config


def resolve_hiring_manager(config: dict) -> HiringManagerProfile | None:
    """Load, override, prompt-for, or skip the hiring manager profile."""
    slug = config.get("your_company_slug")
    overrides = config.get("hiring_manager_overrides", {})
    has_overrides = any(overrides.values())

    existing = load_hiring_manager(slug) or load_hiring_manager(None)

    if config.get("rebuild_manager_profile") or config.get("interactive"):
        return interactive_intake(slug, existing)

    if existing and not has_overrides:
        # Use the saved profile as-is
        return existing

    if has_overrides:
        # Merge: start from existing, layer overrides on top
        base = existing.to_dict() if existing else {}
        for k, v in overrides.items():
            if v:
                base[k] = v
        profile = HiringManagerProfile.from_dict(base)
        if not profile.is_empty():
            save_hiring_manager(profile, slug)
            return profile

    # Nothing saved, no flags, no interactive — proceed without it
    return None


async def run_pipeline(config: dict, output_dir: str, skip_research: bool = False):
    """Run the full research → analysis → writing pipeline."""
    companies = config.get("companies", [])
    role = config.get("role", "")
    output_config = config.get("output", {})
    api_key = config.get("anthropic_api_key") or os.environ.get("ANTHROPIC_API_KEY")
    role_context = config.get("role_context", "")

    output_cfg = OutputConfig(
        company_name=output_config.get("company_name", "Your Company"),
        role_title=output_config.get("role_title", role),
        department=output_config.get("department", ""),
        location=output_config.get("location", ""),
        tone=output_config.get("tone", "professional, warm, and inclusive"),
        additional_context=output_config.get("additional_context", ""),
        salary_range=output_config.get("salary_range", ""),
        about_company=output_config.get("about_company", ""),
    )

    # ── Phase 0a: Hiring Manager Profile ─────────────────────────────
    manager_profile = resolve_hiring_manager(config)

    # ── Phase 0b: Company Voice Profile ──────────────────────────────
    voice_profile = None
    your_company_slug = config.get("your_company_slug")
    your_company_name = config.get("your_company_name", "")

    if your_company_slug:
        profiler = VoiceProfiler(api_key=api_key)
        if not config.get("rebuild_profile"):
            voice_profile = VoiceProfiler.load_profile(your_company_name or your_company_slug)

        if voice_profile:
            console.print(f"[green]✓[/] Loaded existing voice profile for {your_company_name}")
        else:
            voice_profile = await profiler.build_profile(
                your_company_name or your_company_slug.title(),
                your_company_slug,
            )

        if voice_profile and not output_cfg.about_company:
            output_cfg.about_company = voice_profile.get("about_company_boilerplate", "")

    # ── Phase 0c: Founder Philosophy ─────────────────────────────────
    founder_profiles: list[dict] = []
    founders = config.get("founders") or []
    if founders:
        console.print(f"\n[bold blue]🧠 Founder philosophy[/] for {len(founders)} operator(s)...")
        agent = FounderVoiceAgent(api_key=api_key, use_web_search=config.get("use_web_search", True))
        founder_profiles = agent.synthesize(founders, rebuild=config.get("rebuild_founders", False))

    # ── Banner ───────────────────────────────────────────────────────
    panel_lines = [
        f"[bold]Role:[/] {role}",
        f"[bold]Research:[/] {', '.join(c['name'] for c in companies) or '(none)'}",
        f"[bold]Output for:[/] {output_cfg.company_name}",
    ]
    if voice_profile:
        panel_lines.append("[bold]Voice profile:[/] ✓ loaded")
    if manager_profile:
        who = manager_profile.name or "(unnamed)"
        panel_lines.append(f"[bold]Hiring manager:[/] {who}")
    if founder_profiles:
        names = ", ".join(p.get("name", "?") for p in founder_profiles if p.get("known"))
        panel_lines.append(f"[bold]Founder voices:[/] {names or '(none recognized)'}")
    console.print(Panel(
        "\n".join(panel_lines),
        title="[bold blue]JD Creator[/]",
        border_style="blue",
    ))

    # ── Phase 1: Research ────────────────────────────────────────────
    job_descriptions = []
    if not skip_research and companies:
        researcher = ResearchAgent()
        try:
            job_descriptions = await researcher.research(companies, role)
        finally:
            await researcher.close()

        # Save raw research for reference
        research_dir = Path(output_dir) / "research"
        research_dir.mkdir(parents=True, exist_ok=True)
        for i, jd in enumerate(job_descriptions):
            research_file = research_dir / f"{jd.company.lower()}_{i+1}.md"
            research_file.write_text(
                f"# {jd.title}\n**Company:** {jd.company}\n**Source:** {jd.source}\n**URL:** {jd.url}\n\n---\n\n{jd.content}",
                encoding="utf-8",
            )

    # ── Phase 2: Analysis ────────────────────────────────────────────
    analyzer = AnalysisAgent(api_key=api_key)
    analysis = analyzer.analyze(job_descriptions, role)

    # Save analysis for reference
    analysis_path = Path(output_dir) / "analysis.md"
    analysis_path.parent.mkdir(parents=True, exist_ok=True)
    analysis_path.write_text(
        f"# JD Analysis: {role}\n\n{analysis.raw_analysis}",
        encoding="utf-8",
    )
    console.print(f"[dim]Saved analysis to {analysis_path}[/]")

    # ── Phase 3: Writing ─────────────────────────────────────────────
    hiring_manager_prompt = manager_profile.format_for_prompt() if manager_profile else ""
    founder_voice_prompt = FounderVoiceAgent.format_for_prompt(founder_profiles) if founder_profiles else ""

    writer = WriterAgent(
        api_key=api_key,
        voice_profile=voice_profile,
        hiring_manager_prompt=hiring_manager_prompt,
        founder_voice_prompt=founder_voice_prompt,
    )
    jd_markdown = writer.write(analysis, output_cfg, role, role_context=role_context)

    # Generate filenames: COMPANY-ROLE-MONTH-YEAR-VXXX
    company_slug = output_cfg.company_name.upper().replace(" ", "-")
    role_slug = (output_cfg.role_title or role).upper().replace(" ", "-")
    now = datetime.now()
    month_year = now.strftime("%m-%Y")
    base_name = f"{company_slug}-{role_slug}-{month_year}"

    # Organize output by company
    company_dir = Path(output_dir) / company_slug.lower()
    company_dir.mkdir(parents=True, exist_ok=True)

    # Auto-increment version number
    existing = list(company_dir.glob(f"{base_name}-V*.md"))
    if existing:
        versions = []
        for f in existing:
            try:
                v = int(f.stem.rsplit("-V", 1)[1])
                versions.append(v)
            except (ValueError, IndexError):
                pass
        next_version = max(versions) + 1 if versions else 1
    else:
        next_version = 1

    versioned_name = f"{base_name}-V{next_version:03d}"
    md_path = str(company_dir / f"{versioned_name}.md")
    docx_path = str(company_dir / f"{versioned_name}.docx")

    writer.save_markdown(jd_markdown, md_path)
    writer.save_docx(jd_markdown, docx_path)

    # Print the result
    console.print("\n")
    console.print(Panel(Markdown(jd_markdown), title="[bold green]Generated Job Description[/]", border_style="green"))
    console.print(f"\n[bold green]Done![/] Files saved to [bold]{company_dir}/[/]")
    console.print(f"  📄 Markdown: {md_path}")
    console.print(f"  📝 Word doc: {docx_path}  ← Upload this to Google Docs")

    return jd_markdown


def main():
    args = parse_args()
    config = build_config_from_args(args)
    output_dir = args.output_dir

    asyncio.run(run_pipeline(config, output_dir, skip_research=args.skip_research))


if __name__ == "__main__":
    main()
