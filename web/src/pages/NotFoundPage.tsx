import { Link } from "react-router";

import AuthCard from "@/components/AuthCard";

export default function NotFoundPage() {
  return (
    <AuthCard title="Page not found">
      <p className="text-sm text-muted">This page does not exist.</p>
      <Link to="/chat" className="mt-4 block text-center text-sm text-brand hover:underline">
        Go to the chat
      </Link>
    </AuthCard>
  );
}
