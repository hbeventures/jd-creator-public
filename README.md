# JD Creator

Research-driven job description generator. Scrapes real JDs from top companies, analyzes patterns, and generates a polished JD in your company's voice.

## How It Works

1. **Hiring Manager Intake** — Captures who YOU are: your role, your hiring philosophy, why this role exists, what success looks like at 90 days. The tool's voice should feel like it came from you, not a generic template.
2. **Voice Profiling** — Scrapes your company's existing JDs from your ATS and builds a tone/style profile so all output sounds like your company.
3. **Founder Inspiration** — Optional. Name founders/operators you admire (Patrick Collison, Tobi Lütke, etc.) and the tool synthesizes their hiring philosophy from their public writing to inform tone, filtering, and conviction.
4. **Competitive Research** — Hits Greenhouse, Lever, and Ashby ATS APIs across 35+ reference companies to find similar roles.
5. **Pattern Analysis** — Claude analyzes all collected JDs for structural patterns, tone, requirements, and standout elements.
6. **JD Generation** — Claude writes a polished JD using ALL the above context.
7. **Output** — Saves as `.md` and `.docx` (ready to upload to Google Docs, Ashby, Greenhouse, etc.).

## Requirements

- Python 3.10+
- An [Anthropic API key](https://console.anthropic.com/)
- (Optional) A company slug on Greenhouse, Lever, or Ashby for voice profiling

## Setup

```bash
# 1. Clone
git clone https://github.com/hbeventures/jd-creator.git
cd jd-creator

# 2. Create a virtual environment (recommended)
python3 -m venv .venv
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set your Anthropic API key
cp .env.example .env
# then edit .env and paste your key, OR just export it:
export ANTHROPIC_API_KEY="sk-ant-..."
```

## Quick Start

The fastest way: run with `--interactive` and the tool will walk you through the intake.

```bash
python main.py --role "Lifecycle Marketing" --interactive
```

Or pass everything via flags:

```bash
python main.py \
  --companies "Ramp,Brex,Figma" \
  --role "Lifecycle Marketing" \
  --your-company yourcompany \
  --your-company-name "Your Company" \
  --your-name "Jane Doe" \
  --your-role "Head of Marketing" \
  --your-philosophy "I hire for ownership over credentials. I want builders who ship." \
  --role-story "We hit Series B and our lifecycle is broken. This role owns it end to end." \
  --success-90 "By day 90: every key lifecycle flow is instrumented and at least one is producing measurable lift." \
  --founders "Patrick Collison,Tobi Lütke" \
  --role-title "Lifecycle Marketing Manager" \
  --department "Marketing" \
  --location "San Francisco, CA" \
  --role-context "Must know HubSpot, be an email marketing expert, hands-on builder role"
```

The first run will:
- Build a **voice profile** for `yourcompany` (cached to `profiles/yourcompany.json`)
- Save your **hiring manager profile** (cached to `profiles/hiring_manager.json` or `profiles/hiring_manager_<slug>.json`)
- Synthesize **founder philosophy** for each named founder (cached to `profiles/founders/<slug>.json`)

Subsequent runs reuse all of these. To rebuild any: `--rebuild-profile`, `--rebuild-manager-profile`, `--rebuild-founders`.

## Finding Your Company Slug

`--your-company` expects your company's ATS slug (the bit that appears in the URL of your public job board):

| ATS | URL pattern | Slug |
|-----|------------|------|
| Greenhouse | `boards.greenhouse.io/<slug>` | `<slug>` |
| Lever | `jobs.lever.co/<slug>` | `<slug>` |
| Ashby | `jobs.ashbyhq.com/<slug>` | `<slug>` |

If your company isn't on one of these ATSes, run with `--skip-research` and skip the voice profile (the writer falls back to a neutral, professional tone).

## CLI Options

| Flag | Description |
|------|-------------|
| `--companies` | Comma-separated companies to research (e.g. `"Ramp,Brex,Figma"`) |
| `--role` | Role keywords to search for across companies |
| `--your-company` | Your company's ATS slug (e.g. `ramp`) for voice profiling |
| `--your-company-name` | Your company's display name (e.g. `Ramp`) |
| `--role-title` | Exact title for the output JD |
| `--role-context` | Hiring manager context (free text about requirements) |
| `--department` | Department name |
| `--location` | Job location |
| `--salary-range` | Salary range to include |
| `--config` | Path to YAML config file (alternative to CLI flags) |
| `--output-dir` | Output directory (default: `output/`) |
| `--rebuild-profile` | Force rebuild the company voice profile |
| `--skip-research` | Skip research phase (write with no competitive input) |
| `--interactive` / `-i` | Walk through hiring manager intake interactively |
| `--your-name` | Your name (the hiring manager) |
| `--your-role` | Your role/title (e.g. "Head of Marketing") |
| `--your-philosophy` | Your hiring philosophy in one or two sentences |
| `--role-story` | Why this role exists now (the narrative) |
| `--success-90` | What success looks like 90 days into the role |
| `--rebuild-manager-profile` | Re-prompt for the hiring manager intake |
| `--founders` | Comma-separated founders/operators we admire |
| `--rebuild-founders` | Force re-synthesis of founder philosophy |
| `--no-web-search` | Use Claude training data only when synthesizing founder voices |

## Using a Config File

```bash
python main.py --config config.yaml
```

See `config.example.yaml` for the full format.

## Output Format

Files are organized by company with auto-incrementing version numbers:

```
output/
  yourcompany/
    YOURCOMPANY-LIFECYCLE-MARKETING-MANAGER-05-2026-V001.md
    YOURCOMPANY-LIFECYCLE-MARKETING-MANAGER-05-2026-V001.docx
    YOURCOMPANY-LIFECYCLE-MARKETING-MANAGER-05-2026-V002.md
    YOURCOMPANY-LIFECYCLE-MARKETING-MANAGER-05-2026-V002.docx
```

## Voice Profiles

Voice profiles are built automatically from your company's existing JDs and cached in `profiles/{slug}.json`. They capture tone, section structure, writing patterns, recurring phrases, and dos/don'ts.

To rebuild: `--rebuild-profile`.

Voice profiles are not committed to the repo by default — they're personal to your company. If you want to share one, copy it out of `profiles/` manually.

## Reference Companies

35 verified Series B-D startups with correct ATS slugs in `reference_companies_verified.json`. Used for competitive research. Edit this file to add your own.

## MCP Server

Run as an [MCP](https://modelcontextprotocol.io/) server for integration with Claude Desktop or other MCP clients:

```bash
python mcp_server.py
```

### MCP Tools

| Tool | Description |
|------|-------------|
| `create_jd` | Generate a job description with research, voice profiling, hiring-manager context, and founder inspiration |
| `build_voice_profile` | Build/rebuild a voice profile for a company |
| `save_hiring_manager_profile` | Persist who YOU are (name, role, philosophy, role story, 90-day success) for reuse |
| `synthesize_founder_voices` | Synthesize hiring philosophy for a list of founders/operators we admire |
| `list_profiles` | List available voice profiles |
| `list_reference_companies` | List verified reference companies |

### Claude Desktop Config

Add to `~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "jd-creator": {
      "command": "python",
      "args": ["/absolute/path/to/jd-creator/mcp_server.py"],
      "env": {
        "ANTHROPIC_API_KEY": "sk-ant-..."
      }
    }
  }
}
```

## Architecture

```
Hiring Manager Intake ─┐
Voice Profiler ────────┤
Founder Voice Agent ───┼─► Research Agent ─► Analysis Agent ─► Writer Agent ─► .md + .docx
                       ┘
```

Phase 0 produces three context layers (who YOU are, your company's voice, founders we admire). The writer system prompt receives all of them with explicit precedence rules (company voice wins on structure; hiring manager wins on opinion). Research is async and parallel across companies and ATS platforms.

## Dependencies

- `anthropic` — Claude API
- `httpx` — Async HTTP for ATS APIs
- `beautifulsoup4` — HTML parsing
- `python-docx` — Word document generation
- `pyyaml` — Config parsing
- `rich` — Terminal formatting
- `mcp` — MCP server (optional, for external tool integration)

## License

MIT
