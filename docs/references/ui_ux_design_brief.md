# SLT Sales Chat Web App: UI/UX Design

- **Weeks:** 11-14 (design in week 11)
- **Source:** `docs/requirements.md` (sections 3.2 and 3.3 and 3.9.2)
- **Device:** Responsive web app. Sales persons use it mostly on a phone during customer meetings.

## Users

| User | What they do |
| --- | --- |
| Sales person | Asks product questions. Keeps chats and customer notes. |
| Sales manager | Reads the usage reports. |
| Admin | Manages product documents and user accounts. |

## Screens to design

| Screen | Purpose | Priority | Screenshot |
| --- | --- | --- | --- |
| Login | Sign in and reset password | Must | 10 |
| Chat | Ask questions and read answers with sources | Must | 8 (mockup) and 11 (built app) |
| Chat history | Search and rename and delete old chats | Must | |
| Customer notes | Link chats to customers and add notes | Should | |
| Admin: knowledge base | Upload and replace and remove product documents | Must | |
| Admin: users | Create and disable accounts | Must | |
| Reports | Chats per user per week and LLM cost per day | Should | |

## Design requirements

**Chat screen**

- Put the chat input at the bottom where the thumb can reach it on a phone.
- Show a warning above the input: "Do not enter customer ID numbers or bank details." (FR-012)
- Show a typing indicator while the agent writes. (FR-013)
- Each answer shows a source link with the "last updated" date of its document. (FR-009 and FR-033)
- Keep answers short. Show long details in a table or a "Show more" section.
- A package comparison shows as a table. The table scrolls inside its own box on a phone. (FR-014)
- Each answer has thumbs up and thumbs down buttons and a copy button. (FR-018 and FR-026)
- The empty chat shows quick question buttons such as "Fibre packages" and "Cloud services". (FR-019)
- When the knowledge base has no answer the agent says "I don't know". Show one such answer in the mockup. (FR-010)

**Login**

- Email and password fields and a "Forgot password?" link. (FR-001 and FR-005)
- No default user names or passwords on the page.

**Roles**

- The sales person sees Chat and History and Customers.
- The sales manager also sees Reports.
- The admin also sees Knowledge base and Users. (FR-002)

**General**

- Use SLT style colours on a clean white layout. Use a deep blue as the main colour and a green accent.
- Use the SLTMOBITEL Enterprise logo at the top of the menu and on the login page.
- Every screen works from 360px wide with no side scrolling. (NFR-001)
- A new sales person asks a first question within 2 minutes without training. (NFR-002)

## Sample content

- Question: "What is the monthly rental of the Fibre 100 Mbps business package?"
- Answer: two short sentences and a source link "Fibre Business Packages.pdf (updated 01-08-2026)".
- Comparison question: "Compare Fibre 100 Mbps and Fibre 300 Mbps." The answer is a table with speed and data and monthly rental.
- "I don't know" question: "What is the price of the satellite package?"
- Use sample prices only. Mark them "(sample)" if you need to.

## Prompt

```text
Design high fidelity UI mockups for a web app called "SLT Sales Chat".
It is an internal app for the sales staff of a telecom company.
A chat AI agent answers product questions from the company product documents.
Sales persons use it mostly on a phone during customer meetings.

Output:
- One HTML file that uses Tailwind CSS from the CDN.
- Show each screen in its own frame with a small label above it like a Figma frame.
- Use phone frames of 390 x 844 for the sales person screens.
- Use laptop frames of 1440 x 900 for the admin and report screens.
- Put the colours in CSS variables at the top of the file.

Style:
- Clean white layout.
- Main colour is a deep blue. Accent colour is green.
- Show the SLTMOBITEL Enterprise logo at the top of the menu and on the login page.
- Rounded cards and clear spacing. Simple icons.
- Every screen must work from 360px wide without side scrolling.

Screens:
1. Login (phone). Email and password and a "Forgot password?" link. No default user names on the page.
2. Chat, empty state (phone). A greeting and quick question buttons such as "Fibre packages" and "Cloud services".
3. Chat with answers (phone).
   - The chat input sits at the bottom where the thumb can reach it.
   - Above the input show this warning: "Do not enter customer ID numbers or bank details."
   - Show a question about the Fibre 100 Mbps business package. The answer is two short sentences.
   - Under the answer show a source link "Fibre Business Packages.pdf (updated 01-08-2026)".
   - Each answer has thumbs up and thumbs down and copy buttons.
   - Show a second answer with a comparison table of two packages. The table scrolls inside its own box.
   - Show a third answer that says "I don't know. This product is not in the knowledge base."
   - Show the typing indicator for the next answer.
4. Chat history (phone). A search box and a list of chats. Each chat has rename and delete actions.
5. Customer notes (phone). A customer name and the chats linked to it and a notes box.
6. Admin knowledge base (laptop). A table of documents with name and type and last updated date. Add upload and replace and remove buttons. Add a "Scrape website now" button with the date and result of the last run.
7. Admin users (laptop). A table of users with email and role and status. Roles are sales person and sales manager and admin. Add create and disable buttons.
8. Reports (laptop). Chats per user per week as a bar chart. LLM cost per day as a line chart. A list of answers with a thumbs down.

Navigation:
- The sales person sees Chat and History and Customers.
- The sales manager also sees Reports.
- The admin also sees Knowledge base and Users.

Use sample data only. Do not use real names or real phone numbers or real prices.
```

## Checklist

- [ ] The chat input is at the bottom on the phone.
- [ ] The privacy warning is visible.
- [ ] Each answer has a source link with a date.
- [ ] The comparison table does not make the page scroll sideways.
- [ ] One answer says "I don't know".
- [ ] The typing indicator is visible.
- [ ] The menus match the three roles.
