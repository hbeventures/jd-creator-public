"""
Writer Agent — generates the final job description using Claude.

Takes the analysis results and output configuration to produce a polished,
ready-to-post job description in both Markdown and .docx formats.
"""

import json
import os
from pathlib import Path

import anthropic
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from rich.console import Console

from agents import AnalysisResult, OutputConfig

console = Console()

PROMPTS_DIR = Path(__file__).parent.parent / "prompts"


class WriterAgent:
    """Generates polished job descriptions using Claude and the custom writing prompt."""

    def __init__(
        self,
        api_key: str | None = None,
        voice_profile: dict | None = None,
        hiring_manager_prompt: str = "",
        founder_voice_prompt: str = "",
    ):
        self.client = anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()
        self.system_prompt = self._load_system_prompt()
        self.voice_profile = voice_profile
        self.hiring_manager_prompt = hiring_manager_prompt
        self.founder_voice_prompt = founder_voice_prompt

    def write(
        self,
        analysis: AnalysisResult,
        config: OutputConfig,
        role: str,
        role_context: str = "",
    ) -> str:
        """Generate a job description based on the analysis and configuration."""
        console.print("[bold blue]✍️  Writing[/] job description...\n")

        system = self.system_prompt
        if self.voice_profile:
            system += "\n\n" + self._format_voice_instructions()
        if self.hiring_manager_prompt:
            system += "\n\n" + self.hiring_manager_prompt
        if self.founder_voice_prompt:
            system += "\n\n" + self.founder_voice_prompt

        user_prompt = self._build_user_prompt(analysis, config, role, role_context)

        message = self.client.messages.create(
            model="claude-sonnet-4-5-20250929",
            max_tokens=4096,
            system=system,
            messages=[{"role": "user", "content": user_prompt}],
        )

        jd_markdown = message.content[0].text
        console.print("[green]✓[/] Job description written\n")
        return jd_markdown

    def _format_voice_instructions(self) -> str:
        """Format the voice profile into instructions for the system prompt."""
        vp = self.voice_profile
        lines = [
            "## IMPORTANT: Company Voice Profile",
            f"You are writing for **{vp.get('company_name', 'this company')}**. "
            "Match their established voice and tone precisely.\n",
            f"**Voice summary:** {vp.get('summary', '')}",
            f"**Tone:** {vp.get('tone', '')}",
            f"**Formality level:** {vp.get('formality_level', 'N/A')}/10",
            f"**Candidate address style:** {vp.get('candidate_address', '')}",
        ]

        if vp.get("structure_pattern"):
            lines.append(
                "\n**MANDATORY section structure (use these EXACT headers in this EXACT order):**"
            )
            for section in vp["structure_pattern"]:
                lines.append(f"  {section}")
            lines.append(
                "\nYou MUST use these exact section headers. Do not rename, reorder, add, or skip any section. "
                "All JDs for this company must be structurally identical. Only the content within each section changes per role."
            )

        if vp.get("writing_patterns"):
            wp = vp["writing_patterns"]
            lines.append(f"\n**Writing style:**")
            for k, v in wp.items():
                lines.append(f"- {k}: {v}")

        if vp.get("recurring_phrases"):
            lines.append(f"\n**Recurring phrases to incorporate naturally:** {', '.join(vp['recurring_phrases'][:8])}")

        if vp.get("about_company_boilerplate"):
            lines.append(f"\n**Company boilerplate (use as the 'About' section):**\n{vp['about_company_boilerplate']}")

        if vp.get("dos"):
            lines.append("\n**DO:**")
            for d in vp["dos"]:
                lines.append(f"- {d}")

        if vp.get("donts"):
            lines.append("\n**DON'T:**")
            for d in vp["donts"]:
                lines.append(f"- {d}")

        return "\n".join(lines)

    def save_markdown(self, content: str, output_path: str) -> str:
        """Save the JD as a markdown file."""
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        console.print(f"[green]✓[/] Saved markdown: {path}")
        return str(path)

    def save_docx(self, content: str, output_path: str) -> str:
        """Save the JD as a .docx file suitable for uploading to Google Docs."""
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)

        doc = Document()

        # Set default font
        style = doc.styles["Normal"]
        font = style.font
        font.name = "Arial"
        font.size = Pt(11)
        font.color.rgb = RGBColor(0x33, 0x33, 0x33)

        # Set narrow margins
        for section in doc.sections:
            section.top_margin = Inches(0.75)
            section.bottom_margin = Inches(0.75)
            section.left_margin = Inches(1.0)
            section.right_margin = Inches(1.0)

        # Parse markdown and build document
        self._markdown_to_docx(doc, content)

        doc.save(str(path))
        console.print(f"[green]✓[/] Saved docx:     {path}")
        return str(path)

    def _build_user_prompt(
        self, analysis: AnalysisResult, config: OutputConfig, role: str,
        role_context: str = "",
    ) -> str:
        """Build the user prompt for the writer."""
        parts = [f"Write a job description for a **{config.role_title or role}** role"]

        if config.company_name and config.company_name != "Your Company":
            parts[0] += f" at **{config.company_name}**"

        parts[0] += "."

        if config.department:
            parts.append(f"Department: {config.department}")
        if config.location:
            parts.append(f"Location: {config.location}")
        if config.salary_range:
            parts.append(f"Salary range: {config.salary_range}")
        if config.tone:
            parts.append(f"Tone: {config.tone}")
        if config.about_company:
            parts.append(f"\nAbout the company:\n{config.about_company}")
        if config.additional_context:
            parts.append(f"\nAdditional context:\n{config.additional_context}")

        if role_context:
            parts.append(
                f"\n---\n\n**Specific requirements from the hiring manager:**\n{role_context}"
            )

        if analysis.num_jds_analyzed > 0:
            parts.append(
                f"\n---\n\n"
                f"I've analyzed {analysis.num_jds_analyzed} similar job descriptions from leading companies. "
                f"Here's what I found — use these insights to write a best-in-class JD:\n\n"
                f"{analysis.raw_analysis}"
            )

        return "\n".join(parts)

    @staticmethod
    def _load_system_prompt() -> str:
        """Load the custom writer system prompt from disk."""
        prompt_path = PROMPTS_DIR / "writer_system_prompt.md"
        if prompt_path.exists():
            return prompt_path.read_text(encoding="utf-8")
        return "You are a world-class job description writer."

    @staticmethod
    def _markdown_to_docx(doc: Document, markdown: str):
        """Convert markdown content to a Word document with proper formatting."""
        lines = markdown.split("\n")
        i = 0
        while i < len(lines):
            line = lines[i]
            stripped = line.strip()

            # Skip empty lines
            if not stripped:
                i += 1
                continue

            # H1
            if stripped.startswith("# ") and not stripped.startswith("##"):
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                run = p.add_run(stripped[2:].strip())
                run.bold = True
                run.font.size = Pt(20)
                run.font.color.rgb = RGBColor(0x1A, 0x1A, 0x1A)
                p.space_after = Pt(6)

            # H2
            elif stripped.startswith("## ") and not stripped.startswith("###"):
                p = doc.add_paragraph()
                run = p.add_run(stripped[3:].strip())
                run.bold = True
                run.font.size = Pt(14)
                run.font.color.rgb = RGBColor(0x1A, 0x1A, 0x1A)
                p.space_before = Pt(12)
                p.space_after = Pt(4)

            # H3
            elif stripped.startswith("### "):
                p = doc.add_paragraph()
                run = p.add_run(stripped[4:].strip())
                run.bold = True
                run.font.size = Pt(12)
                run.font.color.rgb = RGBColor(0x33, 0x33, 0x33)
                p.space_before = Pt(10)
                p.space_after = Pt(4)

            # Bullet points
            elif stripped.startswith("- ") or stripped.startswith("* ") or stripped.startswith("• "):
                text = stripped[2:].strip()
                p = doc.add_paragraph(style="List Bullet")
                _add_formatted_text(p, text)

            # Horizontal rule
            elif stripped in ("---", "***", "___"):
                p = doc.add_paragraph()
                p.space_before = Pt(8)
                p.space_after = Pt(8)

            # Regular paragraph
            else:
                # Collect consecutive non-special lines into one paragraph
                para_lines = [stripped]
                while i + 1 < len(lines):
                    next_line = lines[i + 1].strip()
                    if (
                        next_line
                        and not next_line.startswith("#")
                        and not next_line.startswith("- ")
                        and not next_line.startswith("* ")
                        and not next_line.startswith("• ")
                        and next_line not in ("---", "***", "___")
                    ):
                        para_lines.append(next_line)
                        i += 1
                    else:
                        break

                p = doc.add_paragraph()
                _add_formatted_text(p, " ".join(para_lines))

            i += 1


def _add_formatted_text(paragraph, text: str):
    """Add text with basic markdown formatting (bold, italic) to a paragraph."""
    import re

    # Pattern to match **bold** and *italic* segments
    pattern = re.compile(r"(\*\*(.+?)\*\*|\*(.+?)\*)")
    last_end = 0

    for match in pattern.finditer(text):
        # Add text before the match
        if match.start() > last_end:
            paragraph.add_run(text[last_end : match.start()])

        if match.group(2):  # **bold**
            run = paragraph.add_run(match.group(2))
            run.bold = True
        elif match.group(3):  # *italic*
            run = paragraph.add_run(match.group(3))
            run.italic = True

        last_end = match.end()

    # Add remaining text
    if last_end < len(text):
        paragraph.add_run(text[last_end:])
