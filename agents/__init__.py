from dataclasses import dataclass, field


@dataclass
class JobDescription:
    """A single job description found during research."""
    company: str
    title: str
    url: str
    content: str
    html_content: str = ""
    source: str = ""  # e.g. "greenhouse", "lever", "ashby", "scraped"


@dataclass
class ResearchResult:
    """Output from the research agent."""
    job_descriptions: list[JobDescription]
    companies_searched: list[str]
    role_query: str


@dataclass
class AnalysisResult:
    """Output from the analysis agent."""
    raw_analysis: str
    num_jds_analyzed: int


@dataclass
class OutputConfig:
    """Configuration for the final JD output."""
    company_name: str = "Your Company"
    role_title: str = ""
    department: str = ""
    location: str = ""
    tone: str = "professional, warm, and inclusive"
    additional_context: str = ""
    salary_range: str = ""
    about_company: str = ""
