# Changelog

## v1.1.0 — 2026-05-06

### Added
- **Hiring Manager intake** (`agents/hiring_manager.py`) — captures who YOU are (name, role, hiring philosophy, the story behind the role, what success looks like at 90 days). Persists at `profiles/hiring_manager.json` (or scoped per company). Surface via `--interactive`, individual flags (`--your-name`, `--your-role`, `--your-philosophy`, `--role-story`, `--success-90`), or the `save_hiring_manager_profile` MCP tool.
- **Founder Voice agent** (`agents/founder_voice.py`) — synthesizes hiring philosophy for named founders/operators we admire. Uses Claude with optional web search to draw from their public essays, interviews, and careers pages. Cached at `profiles/founders/<slug>.json`. Surface via `--founders "Patrick Collison,Tobi Lütke"` or the `synthesize_founder_voices` MCP tool.
- **Layered context in writer prompt** — the writer now receives four explicit context layers (Company Voice, Hiring Manager, Founder Philosophy, Competitive Analysis) with documented precedence rules. Company voice wins on structure; hiring manager wins on opinion and angle.

### Changed
- `main.py` adds Phase 0a (hiring manager) and Phase 0c (founder philosophy) to the pipeline.
- `mcp_server.py` `create_jd` tool now accepts hiring-manager and founders inputs.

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
