# Documents

| File | What it is |
| --- | --- |
| [requirements.md](requirements.md) | The SRS (ISO/IEC/IEEE 29148). Requirement IDs `FR-*` and `NFR-*` and test cases `TC-*`. |
| [industry_scope.md](industry_scope.md) | The Industry Scoping Document (ISD). The MUST and MUST NOT rules `ISD-*` and the scope of this release. |
| [how_to_run_and_test.md](how_to_run_and_test.md) | Local run and the automated tests. Which test case each test covers. |
| [deployment_guide.md](deployment_guide.md) | Manual deployment on a cloud VPS with Docker Compose and HTTPS. Backups and updates. |
| [data_security.md](data_security.md) | How the app protects customer data and business data. Known gaps and routine checks. |

## Team guides (copies)

The SRS and the ISD refer to these Cybergate guides. They are copied into `references/` so this repo stands alone.

| File | Used for |
| --- | --- |
| [references/how_to_build_achat_ai_agent.md](references/how_to_build_achat_ai_agent.md) | The build guide for chat AI agents. The table and the load steps of the knowledge base come from sections 3.3 and 3.4. |
| [references/chat-ai-agent-security.md](references/chat-ai-agent-security.md) | Prompt injection and data leaks. The ISD cites it. |
| [references/ui_ux_design_brief.md](references/ui_ux_design_brief.md) | The design brief of the screens. |
| [references/cybergate_best_practices.md](references/cybergate_best_practices.md) | Git branch and tag names (REF-05). |
| [references/Release_Readiness_Guide.md](references/Release_Readiness_Guide.md) | How to decide if a release is ready (REF-06). |
| [references/Software_Requirements_Document_Guide.md](references/Software_Requirements_Document_Guide.md) | The SRS format. |
| [references/Software_QA_Document_Guide.md](references/Software_QA_Document_Guide.md) | The QA plan and test report formats (REF-03 and REF-04). |
| [references/agile_scrum_kanban_practices.md](references/agile_scrum_kanban_practices.md) | How the team works in one-week sprints. |

## Differences between the SRS and the code

- The SRS proposes OpenAI for the LLM. The code uses two OpenAI models. A small model sorts each message and a larger one writes the answer. Both names are settings.
- The ISD lists some rules as "Gap" (not in the SRS yet). The code already covers ISD-004 (document text is data) and ISD-012 (message limit) and ISD-013 (approved link domains) and ISD-014 (drafts are marked). Add them to the SRS in its next version.
- The app also has a daily cost limit (`DAILY_COST_LIMIT_USD`). It is a second guard next to the spend limit in the OpenAI dashboard (ISD-011).
- Chat export as PDF (FR-027) is not built. The ISD puts it in the "Skip" group of this release.
- The RAG Knowledge Base Sync workflow (week 19) later adds Google Drive fields to the `documents` table. This repo is the week 11-14 release without them.
