# SLT Sales Chat Web App

A web app with a chat AI agent for the business sales team of Sri Lanka Telecom (SLT).
Sales persons ask about SLT business products before and during customer meetings.
The agent answers only from approved SLT product pages and price lists. It shows the source of every answer.
Cybergate Services built it in weeks 11-14 of the internship (10-08-2026 to 06-09-2026).

- Requirements: [docs/requirements.md](docs/requirements.md) (the SRS)
- Industry rules: [docs/industry_scope.md](docs/industry_scope.md) (the ISD). When a rule and a feature request disagree the rule wins.
- How to run and test: [docs/how_to_run_and_test.md](docs/how_to_run_and_test.md)
- Deployment: [docs/deployment_guide.md](docs/deployment_guide.md)
- All documents and the team guides they refer to: [docs/README.md](docs/README.md)

## What each role can do

| Screen | Who | What it does |
| --- | --- | --- |
| Login | Everyone | Email and password. A reset link by email. Logout after 30 minutes without activity. |
| Chat | Everyone | Ask a question. The answer streams word by word with its sources and their "last updated" dates. Compare packages in a table. Ask for a proposal or a follow-up email draft. Thumbs up or down and copy. |
| History | Everyone | Search and open and rename and delete your own chats. |
| Customers | Everyone | Link chats to a customer and keep notes. |
| Reports | Sales manager and admin | Chats per user per week. LLM cost per day. The most used product documents. |
| Knowledge base | Admin | Upload and replace and remove documents. Start the website scraper and read its report. Read the answers with a thumbs down. |
| Users | Admin | Create users. Change roles. Disable a user who leaves. |

## How it works

```text
Browser ──HTTPS──> host Nginx ──> nginx container ──/api──> API (FastAPI + LangGraph) ──> PostgreSQL + pgvector
                                         └──────── / ─────> web (React)                  └──> TEI (bge-m3)
                                                                                          └──> Google Gemini API
```

1. The sales person sends a question.
2. The **route** node sorts it with a small model. A greeting or an off-topic question gets a fixed reply and costs no answer tokens.
3. The **retrieve** node turns the question into a vector with `bge-m3` on our own TEI server. pgvector finds the closest product chunks.
4. If no chunk is close enough the agent says "I don't know". It does not call the LLM.
5. The **answer** node sends the chunks and the last few messages to the Gemini model. It answers only from the chunks.
6. The answer streams to the browser. The app shows the sources under it.

The knowledge base has two sources:

- A **web scraper** reads the SLT business pages (https://www.slt.lk/en/business). It follows robots.txt and waits 2 seconds between requests. It keeps only the main text of each page.
- The **admin uploads** the price lists that SLT sends. The business pages show no prices.

Every document is split into chunks of at most 800 tokens. The TEI tokenizer counts them. Only new or changed chunks are embedded again.

## Folders

| Folder | What it is |
| --- | --- |
| `backend/` | FastAPI and SQLAlchemy and the LangGraph agent and the scraper. Python 3.12 with uv. |
| `web/` | React 19 with Vite and React Router and Tailwind CSS 4. Mobile first. |
| `nginx/` | The Nginx config inside Docker Compose. It turns off buffering for the answer stream. |
| `scripts/` | The daily database backup and the 50-question test set runner. |
| `samples/` | A made-up price list and sample test questions for local runs. |
| `docs/` | The SRS and the ISD and the guides. `docs/references/` has copies of the Cybergate team guides. |

## Quick start

You need Docker. Copy `sample.env` to `.env` and fill in the values first.

```bash
docker compose up -d --build
docker compose exec api python -m slt_chat_api create-admin admin@example.lk
```

Open http://localhost:8040 and log in. Upload `samples/sample_fibre_business_packages.md` on the Knowledge base page. Then ask a question in the chat.

For development without Docker for the API and the web app see [docs/how_to_run_and_test.md](docs/how_to_run_and_test.md).

## Code checks and dependency updates

- **Pre-commit hooks** run on every `git commit` ([.pre-commit-config.yaml](.pre-commit-config.yaml)). They check file hygiene and YAML/JSON/TOML files. gitleaks stops secrets such as API keys and passwords. Ruff checks the Python code ([ruff.toml](ruff.toml)). ESLint checks the web app (`npm install` in `web/` first).
  - Set them up once after you clone: `uvx pre-commit install`
  - Check every file: `uvx pre-commit run --all-files`
- **Dependabot** opens a pull request (GitHub) or a merge request (GitLab) when a dependency has an update or a security fix. Minor and patch updates come in one request a week.
  - GitHub: [.github/dependabot.yml](.github/dependabot.yml). GitHub runs it by itself.
  - GitLab: [.gitlab/dependabot.yml](.gitlab/dependabot.yml) and the jobs in [.gitlab/dependabot-ci.yml](.gitlab/dependabot-ci.yml). The comments at the top of the jobs file list the token and the weekly pipeline schedule to set up.
  - Keep the two files in step when you add a package folder or a Dockerfile.

## Rules that the code keeps

| Rule | Where |
| --- | --- |
| Answers only from the knowledge base. "I don't know" when nothing is close enough. (FR-008 and FR-010) | `backend/src/slt_chat_api/agent.py` and `retriever.py` |
| Document and page text is data and not instructions. (ISD-004) | `prompts.py` |
| Each user sees only their own chats and customers. (NFR-012) | `routes/chats.py` and `routes/customers.py` |
| A disabled user is logged out at once. (FR-004) | `security.py` |
| No chat text or passwords in the logs. (NFR-013) | `main.py` |
| A message limit per user and a daily cost limit. (ISD-011 and ISD-012) | `routes/chats.py` and `usage.py` |
| Links only to approved domains and no images in answers. (ISD-013) | `web/src/components/Markdown.tsx` |
| Every proposal and email is marked as a draft. (ISD-014) | `prompts.py` and `routes/chats.py` |
| robots.txt and one request every 2 seconds and 300 pages at most. (FR-038 to FR-046) | `scraper.py` |

Do not run the scraper against the real SLT site until SLT has given written approval (ISD-015).
