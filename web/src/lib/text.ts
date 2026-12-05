// Messages for the error codes of the API. Plain English for sales persons.

const MESSAGES: Record<string, string> = {
  wrong_email_or_password: "The email or the password is wrong.",
  account_disabled: "This account is disabled. Ask the admin for help.",
  too_many_tries: "Too many tries. Wait a minute and try again.",
  session_expired: "You were logged out after 30 minutes without activity.",
  not_logged_in: "Please log in.",
  not_allowed: "Your role cannot open this page.",
  reset_link_expired: "This reset link has expired or was already used. Ask for a new one.",
  chat_not_found: "This chat does not exist or belongs to another user.",
  customer_not_found: "This customer does not exist.",
  too_many_messages: "You sent many messages in one minute. Wait a moment and try again.",
  daily_budget_reached: "The agent reached its daily cost limit. Please try again tomorrow or tell the admin.",
  answer_failed: "The agent could not answer right now. Your question is saved. Try again.",
  email_exists: "A user with this email already exists.",
  cannot_change_own_admin_account: "You cannot disable your own admin account or remove your own admin role.",
  unsupported_file_type: "Upload a PDF or a text file (.pdf or .txt or .md).",
  no_text_in_file: "The file has no text. A scanned PDF needs a text version.",
  unreadable_pdf: "The PDF could not be read.",
  not_utf8_text: "The text file must use UTF-8.",
  file_too_large: "The file is too large.",
  embedding_service_unavailable: "The embedding service did not answer. The old version stays in place. Try again later.",
  document_not_found: "This document no longer exists.",
  scrape_already_running: "A scrape is already running.",
  invalid_input: "Please check the form. Some values are not valid.",
  network_error: "No connection to the server. Check your network.",
};

export function errorText(code: string, status = 0): string {
  return MESSAGES[code] ?? (status >= 500 ? "Something went wrong on the server. Try again." : "Something went wrong. Try again.");
}

export const ROLE_NAMES: Record<string, string> = {
  sales_person: "Sales person",
  sales_manager: "Sales manager",
  admin: "Admin",
};

// Quick question buttons on the empty chat (FR-019). The survey of sales persons gave the topics.
export const QUICK_QUESTIONS = [
  { label: "Fibre packages", text: "Which fibre packages are there for small businesses?" },
  { label: "Cloud services", text: "Which cloud services does SLT offer to businesses?" },
  { label: "IP VPN", text: "What is IP VPN and who is it for?" },
  { label: "Cyber security", text: "Which cyber security services can a business get?" },
];

// Links in answers only go to these domains (ISD-013). Images are never shown.
export const ALLOWED_LINK_DOMAINS = (import.meta.env.VITE_ALLOWED_LINK_DOMAINS ?? "slt.lk")
  .split(",")
  .map((d) => d.trim().toLowerCase())
  .filter(Boolean);

export const IDLE_MINUTES = 30; // FR-006. The server has the same limit.
