import type { Metadata } from "next";

import { IntakeChat } from "@/components/chat/intake-chat";
import { PageHeader } from "@/components/page-header";

export const metadata: Metadata = {
  title: "Farmer intake",
};

export default function ConversationPage() {
  return (
    <div className="page">
      <PageHeader
        description="Start with an ordinary sentence. The advisor confirms what it knows, shows what is missing, and asks one useful follow-up at a time."
        eyebrow="Step 1 · Farmer intake"
        title="From an incomplete request to a sourced farm plan."
      />
      <IntakeChat />
    </div>
  );
}
