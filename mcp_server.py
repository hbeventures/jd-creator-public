#!/usr/bin/env python3
"""
JD Creator MCP Server

Exposes the JD Creator pipeline as MCP tools that can be called from
Claude Desktop, Claude Code, or any MCP-compatible client.
"""

import asyncio
import json
import os
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("jd-creator", instructions="""
JD Creator: A research-driven job description generator.
Use these tools to create polished job descriptions based on competitive research,
company voice profiles, and the hiring manager's own point of view.
""")

PROJECT_DIR = Path(__file__).parent


@mcp.tool()
async def create_jd(
    companies: str,
    role: str,
    your_company: str = "",
    your_company_name: str = "",
    role_title: str = "",
    role_context: str = "",
    department: str = "",
    location: str = "",
    salary_range: str = "",
    use_reference_companies: bool = True,
    your_name: str = "",
    your_role: str = "",
    your_philosophy: str = "",
    role_story: str = "",
    success_at_90_days: str = "",
    founders: str = "",
) -> str:
    """Create a job description by researching similar roles at top companies.

    Args:
        companies: Comma-separated company names to research (e.g. "Ramp,Brex,Figma").
                   If use_reference_companies is True, these are added to the reference list.
        role: The role to search for (e.g. "Lifecycle Marketing")
        your_company: Your company's ATS slug for voice profiling (e.g. "ramp")
        your_company_name: Your company's display name (e.g. "Ramp")
        role_title: Exact title for the output JD (defaults to role)
        role_context: Specific requirements from the hiring manager (free text)
        department: Department name for the JD
        location: Job location
        salary_range: Salary range to include
        use_reference_companies: If True, also search the 35 reference companies
        your_name: Your name (the hiring manager) — shapes JD voice
        your_role: Your role/title (e.g. "Head of Marketing")
        your_philosophy: Your hiring philosophy (one or two sentences)
        role_story: Why this role exists now (the narrative, not the spec)
        success_at_90_days: What success looks like 90 days into the role
        founders: Comma-separated founders/operators we admire (e.g. "Patrick Collison,Tobi Lütke")
    """
    from main import run_pipeline

    # Build company list
    company_list = [{"name": c.strip()} for c in companies.split(",") if c.strip()]

    # Optionally add reference companies with correct slugs
    if use_reference_companies:
        ref_path = PROJECT_DIR / "reference_companies_verified.json"
        if ref_path.exists():
            with open(ref_path) as f:
                verified = json.load(f)
            ref_names = {c["name"] for c in company_list}
            for c in verified:
                if c["name"] not in ref_names:
                    company_list.append({"name": c["name"], "slug": c["ats_slug"]})

    config = {
        "companies": company_list,
        "role": role,
        "output": {
            "company_name": your_company_name or (your_company.title() if your_company else "Your Company"),
            "role_title": role_title or role,
            "department": department,
            "location": location,
            "salary_range": salary_range,
        },
        "hiring_manager_overrides": {
            "name": your_name,
            "role": your_role,
            "company": your_company_name or (your_company.title() if your_company else ""),
            "hiring_philosophy": your_philosophy,
            "role_story": role_story,
            "success_at_90_days": success_at_90_days,
        },
        "founders": [f.strip() for f in founders.split(",") if f.strip()],
        "use_web_search": True,
    }

    if your_company:
        config["your_company_slug"] = your_company
        config["your_company_name"] = your_company_name or your_company.title()
    if role_context:
        config["role_context"] = role_context

    output_dir = str(PROJECT_DIR / "output")
    jd_markdown = await run_pipeline(config, output_dir)

    return jd_markdown


@mcp.tool()
async def build_voice_profile(
    company_name: str,
    company_slug: str = "",
) -> str:
    """Build or rebuild a voice/tone profile from a company's existing job descriptions.

    Args:
        company_name: The company's display name (e.g. "Ramp")
        company_slug: The company's ATS slug (e.g. "ramp"). Defaults to lowercased name.
    """
    from agents.voice_profiler import VoiceProfiler

    profiler = VoiceProfiler()
    slug = company_slug or company_name.lower().replace(" ", "")
    profile = await profiler.build_profile(company_name, slug)

    if profile:
        return json.dumps(profile, indent=2)
    return f"Could not build voice profile for {company_name}. No JDs found on Greenhouse, Lever, or Ashby."


@mcp.tool()
async def save_hiring_manager_profile(
    name: str = "",
    role: str = "",
    company: str = "",
    hiring_philosophy: str = "",
    role_story: str = "",
    success_at_90_days: str = "",
    company_slug: str = "",
) -> str:
    """Persist a hiring manager profile (who YOU are) for reuse across runs.

    Args:
        name: Your name
        role: Your role/title
        company: Your company name
        hiring_philosophy: One or two sentences on what you optimize for
        role_story: Why this role exists (narrative, not spec)
        success_at_90_days: What success looks like 90 days in
        company_slug: Optional slug to scope the profile to a specific company
    """
    from agents.hiring_manager import HiringManagerProfile, save_hiring_manager

    profile = HiringManagerProfile(
        name=name, role=role, company=company,
        hiring_philosophy=hiring_philosophy,
        role_story=role_story,
        success_at_90_days=success_at_90_days,
    )
    path = save_hiring_manager(profile, company_slug or None)
    return f"Saved to {path}"


@mcp.tool()
async def synthesize_founder_voices(
    founders: str,
    rebuild: bool = False,
    use_web_search: bool = True,
) -> str:
    """Synthesize hiring philosophy for a list of founders/operators we admire.

    Cached at profiles/founders/<slug>.json. Subsequent calls reuse the cache
    unless rebuild=True.

    Args:
        founders: Comma-separated names (e.g. "Patrick Collison,Tobi Lütke,Eric Yuan")
        rebuild: Force re-synthesis even if cached
        use_web_search: Allow Claude to web-search for fresher signals (slower, costlier)
    """
    from agents.founder_voice import FounderVoiceAgent

    names = [n.strip() for n in founders.split(",") if n.strip()]
    if not names:
        return "Provide at least one founder name."

    agent = FounderVoiceAgent(use_web_search=use_web_search)
    profiles = agent.synthesize(names, rebuild=rebuild)
    return json.dumps(profiles, indent=2)


@mcp.tool()
async def list_profiles() -> str:
    """List all available company voice profiles."""
    profiles_dir = PROJECT_DIR / "profiles"
    if not profiles_dir.exists():
        return "No profiles found. Use build_voice_profile to create one."

    profiles = []
    for f in sorted(profiles_dir.glob("*.json")):
        if f.name.startswith("hiring_manager"):
            continue
        with open(f) as fh:
            data = json.load(fh)
        profiles.append({
            "file": f.name,
            "company": data.get("company_name", f.stem),
            "tone": data.get("tone", ""),
            "sections": data.get("structure_pattern", []),
        })

    return json.dumps(profiles, indent=2)


@mcp.tool()
async def list_reference_companies() -> str:
    """List all verified reference companies available for JD research."""
    ref_path = PROJECT_DIR / "reference_companies_verified.json"
    if not ref_path.exists():
        return "No reference companies file found."

    with open(ref_path) as f:
        verified = json.load(f)

    lines = [f"{'Company':25s} {'Platform':12s} {'Jobs':>5s}  {'Stage'}"]
    lines.append("-" * 55)
    for c in verified:
        lines.append(f"{c['name']:25s} {c['ats_platform']:12s} {c['job_count']:5d}  {c.get('stage', '?')}")

    lines.append(f"\nTotal: {len(verified)} companies")
    return "\n".join(lines)


if __name__ == "__main__":
    mcp.run()
