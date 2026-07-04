# ScripTex - Lab Journal Management System

A modern Flask application for managing laboratory journals with PDF export capabilities.

## Features

- ✅ User authentication and authorization
- ✅ Multi-tier academic structure (Program → Semester → Subject → Journal)
- ✅ Experiment management with rich text editor
- ✅ Image uploads for experiments
- ✅ Journal collaboration
- ✅ PDF export with custom templates
- ✅ Clean architecture with service layer
- ✅ Type-safe validation with Pydantic

## Architecture

```
HTML Request → Routes → Schemas → Services → Repositories → Database
                ↓         ↓          ↓           ↓
              Flask   Pydantic   Business    Data Access
                               Logic (Pure Python)
```

## Quick Start

### Prerequisites

```bash
# Python 3.10+
python --version

# PDF generation tools
sudo apt install -y pandoc texlive-latex-base texlive-latex-extra
```

### Installation

```bash
# 1. Clone repository
git clone <repository-url>
cd scriptex

# 2. Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env and set SECRET_KEY

# 5. Initialize database
flask shell
>>> from app.extensions import db
>>> db.create_all()
>>> exit()

# 6. Run application
python run.py
```

Visit: http://localhost:5000

## Project Structure

```
scriptex/
├── run.py                      # Application entry point
├── wsgi.py                     # Production WSGI
├── config/                     # Environment configurations
├── app/
│   ├── __init__.py            # Application factory
│   ├── core/                  # Core utilities
│   ├── models/                # Database models
│   ├── schemas/               # Pydantic validation
│   ├── repositories/          # Data access layer
│   ├── services/              # Business logic
│   ├── routes/                # Flask routes
│   └── extensions.py          # Flask extensions
├── infrastructure/
│   ├── storage/               # File storage
│   ├── converters/            # HTML → Markdown
│   └── pdf/                   # PDF generation
├── templates/                 # Jinja2 templates
└── static/                    # Static files
```

## Usage

### Create Journal

```python
from app.services import JournalService
from app.schemas import CreateJournalSchema

service = JournalService()
data = CreateJournalSchema(
    title='My Lab Journal',
    subject_id=1
)

journal = service.create_journal(
    user_id=current_user.id,
    data=data
)
```

### Generate PDF

```python
from infrastructure import PDFService

pdf_service = PDFService(output_dir='./outputs')
pdf_path, error = pdf_service.generate_pdf(journal)

if error:
    print(f'Error: {error}')
else:
    print(f'PDF: {pdf_path}')
```

## Development

### Running Tests

```bash
pytest
```

### Code Style

```bash
# Format code
black .

# Lint
flake8
```

## Deployment

### Production with Gunicorn

```bash
# Install gunicorn
pip install gunicorn

# Run
gunicorn -w 4 -b 0.0.0.0:8000 wsgi:app
```

### Environment Variables

See `.env.example` for all configuration options.

## Documentation

- **INSTALLATION_GUIDE.md** - Detailed setup instructions
- **PHASE*_COMPLETE.md** - Architecture documentation
- **REFACTORING_PROGRESS.md** - Development roadmap

## License

MIT License

## Contributors

Built with clean architecture principles and modern Python best practices.

## EOF