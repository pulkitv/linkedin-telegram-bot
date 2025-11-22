# LinkedIn Telegram Bot

A production-ready Telegram bot that uses RAG (Retrieval-Augmented Generation) to research topics and generate high-quality LinkedIn posts. Simply send your idea to the bot, and it will research the topic thoroughly, then generate a polished LinkedIn post ready for publishing.

## Features

- **Research-Driven Content**: Uses web search to find real examples, data, and insights
- **RAG Pipeline**: Employs embeddings and vector search for comprehensive research
- **Interactive Editing**: Review, revise, and refine posts through Telegram
- **Scheduled Publishing**: Schedule posts for optimal timing
- **LinkedIn Integration**: Optional direct publishing to LinkedIn
- **Production Ready**: Containerized with proper logging and error handling

## Architecture

```
User Idea → Research Queries → Web Search → Content Analysis → 
Vector Embeddings → Research Synthesis → LinkedIn Post → Review/Edit → Publish
```

### Components

- **Telegram Bot**: User interface with inline keyboards and conversation flows
- **RAG Pipeline**: Research and content generation system
- **Web Scrapers**: SerpAPI and Tavily for comprehensive web search
- **Vector Store**: FAISS for semantic search and retrieval
- **Content Writers**: Specialized AI agents for different writing tasks
- **Scheduler**: APScheduler for delayed posting
- **LinkedIn API**: Direct publishing integration

## Quick Start

### 1. Prerequisites

- Python 3.11+
- Poetry (for dependency management)
- Telegram Bot Token (from @BotFather)
- OpenAI API Key
- SerpAPI Key

### 2. Installation

```bash
# Clone the repository
git clone <repository-url>
cd linkedin-telegram-bot

# Copy environment template
cp .env.example .env

# Edit .env with your API keys
nano .env

# Install dependencies
poetry install

# Create storage directory
mkdir -p storage
```

### 3. Development Setup

```bash
# Run in development mode (polling)
poetry run python scripts/dev.py
```

### 4. Production Deployment

```bash
# Using Docker Compose
docker-compose up -d

# Or build and run manually
docker build -t linkedin-bot .
docker run -p 8000:8000 --env-file .env linkedin-bot
```

## Configuration

### Required Environment Variables

```bash
# Telegram
TELEGRAM_BOT_TOKEN=your_bot_token

# OpenAI
OPENAI_API_KEY=your_openai_key

# Search
SERPAPI_API_KEY=your_serpapi_key
```

### Optional Variables

```bash
# LinkedIn Publishing (optional)
LINKEDIN_ACCESS_TOKEN=your_linkedin_token
LINKEDIN_ORGANIC_URN=your_linkedin_urn

# Alternative Search (fallback)
TAVILY_API_KEY=your_tavily_key

# Webhook Mode (for production)
TELEGRAM_WEBHOOK_URL=https://yourdomain.com/telegram/webhook
TELEGRAM_USE_POLLING=false
```

## Usage

### Basic Workflow

1. **Send Idea**: Message the bot with your topic idea
2. **Research**: Bot automatically researches the topic using web search
3. **Review Draft**: Receive a generated LinkedIn post with approval options
4. **Edit (Optional)**: Request revisions with specific feedback
5. **Publish**: Choose to post immediately or schedule for later

### Bot Commands

- `/start` - Welcome message and instructions
- Send any text - Treat as idea to research and develop

### Inline Buttons

- **👍 Approve** - Approve the current draft
- **✍️ Revise** - Request changes to the post
- **🗓️ Schedule** - Set a time for automatic posting
- **📤 Post Now** - Publish immediately to LinkedIn
- **🗓️ Pick Time** - Choose specific scheduling time

## API Endpoints

- `GET /healthz` - Health check endpoint
- `POST /telegram/webhook` - Telegram webhook receiver

## Development

### Project Structure

```
app/            # Core application
├── config.py   # Configuration management
├── models.py   # Database models
├── main.py     # FastAPI application
├── scheduler.py # Job scheduling
└── telemetry.py # Logging setup

bot/            # Telegram bot components
├── telegram_bot.py # Main bot handlers
└── keyboards.py    # Inline keyboards

rag/            # RAG pipeline
├── pipeline.py  # Main orchestrator
├── loaders.py   # Web content fetching
├── embedder.py  # Vector embeddings
├── writers.py   # AI content generators
└── prompts.py   # LLM prompt templates

linkedin/       # LinkedIn integration
└── client.py   # API client

infra/          # Infrastructure
└── nginx.conf  # Reverse proxy config

scripts/        # Utility scripts
└── dev.py      # Development runner
```

### Running Tests

```bash
poetry run pytest tests/
```

### Code Quality

```bash
# Format code
poetry run black .

# Sort imports
poetry run isort .

# Type checking
poetry run mypy .

# Linting
poetry run flake8 .
```

## Deployment

### Docker Compose (Recommended)

1. Set up your domain and SSL certificates
2. Update `infra/nginx.conf` with your domain
3. Configure environment variables
4. Deploy with `docker-compose up -d`

### Manual Deployment

1. Set up reverse proxy (nginx/caddy)
2. Configure webhook URL in Telegram
3. Set `TELEGRAM_USE_POLLING=false`
4. Run with `uvicorn app.main:app --host 0.0.0.0 --port 8000`

## Monitoring

The application uses structured logging with JSON output. Key metrics:

- Pipeline execution times
- Research query success rates
- Post generation completion
- API call rates and errors

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Ensure code quality checks pass
6. Submit a pull request

## License

MIT License - see LICENSE file for details

## Support

For issues and questions:
1. Check the troubleshooting section below
2. Search existing GitHub issues
3. Create a new issue with detailed information

## Troubleshooting

### Common Issues

**Bot not responding**
- Verify `TELEGRAM_BOT_TOKEN` is correct
- Check bot is started with `/start` command
- Ensure webhook URL is accessible (if using webhooks)

**Research failing**
- Verify `SERPAPI_API_KEY` is valid and has credits
- Check OpenAI API key and quotas
- Review logs for specific error messages

**LinkedIn publishing not working**
- Ensure LinkedIn app has proper permissions
- Verify `LINKEDIN_ACCESS_TOKEN` and `LINKEDIN_ORGANIC_URN`
- Check token hasn't expired

**Vector search issues**
- Ensure storage directory is writable
- Check FAISS index isn't corrupted
- Verify OpenAI embeddings API is accessible

### Performance Optimization

- Use SSD storage for vector index
- Consider PostgreSQL for high-volume usage
- Implement Redis for session management
- Scale with multiple worker processes

## Roadmap

- [ ] Multi-language support
- [ ] Custom prompt templates
- [ ] Analytics dashboard
- [ ] Team collaboration features
- [ ] Advanced scheduling options
- [ ] Integration with other social platforms