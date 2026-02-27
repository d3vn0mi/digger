# Digger

**People search and profiling tool for private investigation.**

Digger aggregates publicly available data from multiple sources to build comprehensive profiles of individuals. Give it a name (or email, username, phone) and it searches across 10+ data sources, building a unified profile with contact info, social media presence, employment history, corporate affiliations, court records, domain registrations, and more.

## Features (MVP)

- **10 Data Source Connectors**: Google, GitHub, LinkedIn, Twitter/X, Facebook, WHOIS/RDAP, Court Records (CourtListener), OpenCorporates, SEC EDGAR, Have I Been Pwned
- **Rich CLI**: Beautiful terminal output with tables, trees, and progress indicators
- **Web Dashboard**: FastAPI-powered UI for searching and browsing profiles
- **Report Generation**: Export profiles as JSON, HTML, or PDF
- **Profile Database**: SQLite-backed storage for saving and searching profiles
- **Concurrent Search**: Parallel source queries with configurable concurrency
- **Modular Architecture**: Easy to add new data sources

## Quick Start

### Installation

```bash
# Clone the repo
git clone https://github.com/d3vn0mi/digger.git
cd digger

# Install with pip
pip install -e .

# Or install with dev dependencies
pip install -e ".[dev]"
```

### Configuration

Set optional API keys for enhanced data access:

```bash
# Copy the example env file
cp .env.example .env

# Edit with your API keys
export DIGGER_GITHUB_TOKEN="ghp_..."          # GitHub API (higher rate limits)
export DIGGER_HIBP_API_KEY="..."              # Have I Been Pwned (required for breach data)
export DIGGER_OPENCORPORATES_API_KEY="..."    # OpenCorporates (higher rate limits)
```

> **Note**: Most sources work without API keys. Keys just give higher rate limits and additional data.

### CLI Usage

```bash
# Search by name
digger search --name "John Doe"

# Search with multiple parameters
digger search --name "Jane Smith" --email "jane@company.com" --company "Acme Corp"

# Search by username
digger search --username "johndoe" --name "John Doe"

# Export results
digger search --name "John Doe" --output report.html
digger search --name "John Doe" --output report.pdf
digger search --name "John Doe" --output report.json

# Search specific sources only
digger search --name "John Doe" --sources "google,github,linkedin"

# List saved profiles
digger profiles

# Search saved profiles
digger profiles "John"

# View a saved profile
digger show <profile-id>

# Export a saved profile
digger show <profile-id> --export report.html

# Delete a profile
digger delete <profile-id>

# Check available data sources
digger sources

# Start the web dashboard
digger web
digger web --port 9000
```

### Web Dashboard

```bash
# Start the web UI
digger web

# Open http://127.0.0.1:8000 in your browser
```

The web dashboard provides:
- Search form with all parameters
- Profile cards with summary data
- Full HTML report viewer
- JSON export
- Profile management (view, delete)

### API Endpoints

When the web server is running:

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/search` | Execute a person search |
| `GET` | `/api/profiles` | List all profiles |
| `GET` | `/api/profiles/{id}` | Get profile summary |
| `GET` | `/api/profiles/{id}/json` | Get full profile JSON |
| `GET` | `/api/profiles/{id}/report` | Get HTML report |
| `DELETE` | `/api/profiles/{id}` | Delete a profile |
| `GET` | `/api/sources` | List available sources |

## Data Sources

| Source | Data Collected | API Key Required |
|--------|---------------|-----------------|
| **Google Search** | Web presence, social profile URLs, mentions | No |
| **GitHub** | Developer profile, repos, emails, company, location | No (optional for rate limits) |
| **LinkedIn** | Professional info, employment, education | No |
| **Twitter/X** | Social profile, bio, follower stats | No |
| **Facebook** | Public profile data, about info | No |
| **WHOIS/RDAP** | Domain registrations, registrant info | No |
| **CourtListener** | Federal court records, dockets | No |
| **OpenCorporates** | Corporate officer/director roles | No (optional for rate limits) |
| **SEC EDGAR** | Public company filings, insider trades | No |
| **Have I Been Pwned** | Email breach history | **Yes** |

## Architecture

```
digger/
├── models.py              # Pydantic data models (PersonProfile, SearchRequest, etc.)
├── config.py              # Configuration management
├── cli.py                 # Typer CLI application
├── sources/               # Data source connectors
│   ├── base.py            # Abstract base class
│   ├── google.py          # Google search scraper
│   ├── github.py          # GitHub API connector
│   ├── social.py          # Twitter, LinkedIn, Facebook
│   ├── whois_source.py    # WHOIS/RDAP lookups
│   ├── court.py           # CourtListener API
│   ├── corporate.py       # OpenCorporates, SEC EDGAR
│   └── hibp.py            # Have I Been Pwned
├── services/
│   ├── search_engine.py   # Search orchestration (parallel source queries)
│   ├── storage.py         # SQLite profile persistence
│   └── report.py          # HTML/PDF/JSON report generation
├── api/
│   └── app.py             # FastAPI web application
├── templates/
│   ├── dashboard.html     # Web UI dashboard
│   └── report.html        # HTML report template
└── static/
    ├── css/dashboard.css
    └── js/dashboard.js
```

## Product Roadmap

### Phase 1 - MVP (Current)
- [x] Core data models with Pydantic validation
- [x] 10 public data source connectors
- [x] Search engine with parallel source orchestration
- [x] SQLite profile storage
- [x] Rich CLI with search, list, show, export commands
- [x] Web dashboard with search form and profile cards
- [x] HTML report generation with professional styling
- [x] JSON export
- [x] PDF report generation (via WeasyPrint)

### Phase 2 - Enhanced Data Collection
- [ ] **Additional public sources**:
  - Instagram scraping
  - Reddit profile lookup
  - Stack Overflow / dev community profiles
  - Crunchbase (company/founder data)
  - Public property records APIs (county assessor data)
  - Voter registration records (state-specific)
  - FCC license lookup
  - Patent search (USPTO)
  - Academic publications (Google Scholar, ORCID)
- [ ] **Email discovery**: Generate and verify email permutations (first.last@company.com, etc.)
- [ ] **Phone number OSINT**: Carrier lookup, caller ID APIs, Truecaller integration
- [ ] **Image search**: Reverse image search for profile photos
- [ ] **Username enumeration**: Check username across 300+ platforms (Sherlock-style)

### Phase 3 - Proprietary Data Integration
- [ ] **LexisNexis / Accurint** connector (requires subscription)
- [ ] **TLO / TransUnion TLOxp** integration
- [ ] **IRB Search** connector
- [ ] **Tracers / Skip tracing databases**
- [ ] **Credit header data** (permissible purpose required)
- [ ] **DMV records** (authorized access only)
- [ ] **Professional license databases** (state-by-state)
- [ ] **Insurance claims databases**
- [ ] **Plug-in architecture** for custom proprietary sources

### Phase 4 - Intelligence & Analysis
- [ ] **Relationship mapping**: Graph visualization of connections between people
- [ ] **Timeline analysis**: Chronological view of a person's activities
- [ ] **Location history**: Map view of known addresses and check-ins
- [ ] **Entity resolution**: Smart deduplication and identity merging
- [ ] **Confidence scoring**: Weighted scoring system for data reliability
- [ ] **Change detection**: Monitor profiles for new data and alert
- [ ] **Batch search**: Search multiple subjects from CSV/Excel input
- [ ] **Case management**: Organize profiles into investigation cases

### Phase 5 - Enterprise & Compliance
- [ ] **Multi-user support**: Role-based access control
- [ ] **Audit logging**: Full trail of who searched what and when
- [ ] **DPPA/GLBA compliance**: Permissible purpose tracking for regulated data
- [ ] **Data retention policies**: Automatic purging of old profiles
- [ ] **API rate limiting**: Manage source API quotas
- [ ] **Encrypted storage**: At-rest encryption for sensitive profile data
- [ ] **Export compliance**: Redacted reports for client delivery
- [ ] **Webhook integrations**: Push results to Slack, email, CRM
- [ ] **Custom branding**: White-label reports with your firm's branding

### Phase 6 - Advanced OSINT
- [ ] **Dark web monitoring**: Breach paste monitoring, dark web mentions
- [ ] **Cryptocurrency tracing**: Blockchain address association
- [ ] **Social network analysis**: Friend/follower graph analysis
- [ ] **Sentiment analysis**: NLP on social media posts
- [ ] **Geolocation from metadata**: EXIF data extraction from images
- [ ] **Document analysis**: OCR and entity extraction from PDFs/images
- [ ] **AI-powered insights**: LLM-generated investigation summaries

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Run tests with coverage
pytest --cov=digger

# Lint
ruff check digger/

# Type check
mypy digger/
```

## Legal Notice

This tool is designed for **licensed private investigators** and authorized security professionals. Users are responsible for ensuring compliance with all applicable laws, including:

- **Fair Credit Reporting Act (FCRA)** - for consumer report data
- **Driver's Privacy Protection Act (DPPA)** - for motor vehicle records
- **Gramm-Leach-Bliley Act (GLBA)** - for financial data
- **State-specific PI licensing requirements**
- **Computer Fraud and Abuse Act (CFAA)** - no unauthorized access
- **Terms of service** of individual data sources

Only collect and use data for lawful purposes. This tool only accesses publicly available information in its default configuration.

## License

MIT
