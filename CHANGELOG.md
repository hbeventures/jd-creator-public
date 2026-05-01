# Changelog

## v1.0.0 — 2026-02-26

### Built
- **Research Agent** (`agents/researcher.py`) — Async agent that hits Greenhouse, Lever, and Ashby ATS APIs to find and extract job descriptions matching a role query. Supports keyword-based fuzzy matching with relevance ranking.
- **Analysis Agent** (`agents/analyzer.py`) — Sends collected JDs to Claude Sonnet for structured pattern analysis (tone, structure, requirements, standout elements, weaknesses).
- **Writer Agent** (`agents/writer.py`) — Generates polished JDs using Claude with a custom writing prompt, voice profile integration, and .docx output via python-docx.
- **Voice Profiler** (`agents/voice_profiler.py`) — Scrapes a company's existing JDs from ATS platforms and uses Claude to build a reusable tone/voice/style profile. Cached to `profiles/`.
- **CLI Orchestrator** (`main.py`) — Full pipeline with argparse CLI, YAML config support, and rich terminal output.
- **MCP Server** (`mcp_server.py`) — Model Context Protocol server exposing JD creation as tools for external clients.
- **Custom Writing Prompt** (`prompts/writer_system_prompt.md`) — Detailed prompt with structure, tone, formatting rules, and inclusive language guidelines.
- **Reference Company List** — 35 verified Series B-D startups with correct ATS slugs across Greenhouse, Lever, and Ashby.

### Fixes
- Fixed Greenhouse API returning HTML-entity-encoded content (added `html.unescape()`)
- Fixed overly broad role matching (added relevance ranking)
- Removed em-dashes from generated content by default
- Aligned section headers across multiple JDs for structural consistency

### Output
- Company-organized output directories (`output/{company}/`)
- Naming format: `COMPANY-ROLE-MONTH-YEAR-VXXX` with auto-incrementing versions
- Both `.md` and `.docx` output for Google Docs upload
