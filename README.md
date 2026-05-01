# JD Creator

Research-driven job description generator. Scrapes real JDs from top companies, analyzes patterns, and generates a polished JD in your company's voice.

## How It Works

1. **Voice Profiling** — Scrapes your company's existing JDs from your ATS and builds a tone/style profile so all output sounds like you.
2. **Competitive Research** — Hits Greenhouse, Lever, and Ashby ATS APIs across 35+ reference companies to find similar roles.
3. **Pattern Analysis** — Claude analyzes all collected JDs for structural patterns, tone, requirements, and standout elements.
4. **JD Generation** — Claude writes a polished JD using your voice profile, the competitive analysis, and role-specific context.
5. **Output** — Saves as `.md` and `.docx` (ready to upload to Google Docs, Ashby, Greenhouse, etc.).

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

```bash
python main.py \
  --companies "Ramp,Brex,Figma" \
  --role "Lifecycle Marketing" \
  --your-company yourcompany \
  --your-company-name "Your Company" \
  --role-title "Lifecycle Marketing Manager" \
  --department "Marketing" \
  --location "San Francisco, CA" \
  --role-context "Must know HubSpot, be an email marketing expert, hands-on builder role"
```

The first run will build a voice profile for `yourcompany` (cached to `profiles/yourcompany.json`). Subsequent runs reuse it.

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
| `--rebuild-profile` | Force rebuild the voice profile |
| `--skip-research` | Skip research phase (write with no competitive input) |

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
| `create_jd` | Generate a job description with research and voice profiling |
| `build_voice_profile` | Build/rebuild a voice profile for a company |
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
Voice Profiler -> Research Agent -> Analysis Agent -> Writer Agent -> .md + .docx
```

All agents run in sequence. Research is async (parallel across companies and ATS platforms).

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
