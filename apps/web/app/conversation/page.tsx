import type { Metadata } from "next";

import { IntakeChat } from "@/components/chat/intake-chat";
import { FixtureNotice } from "@/components/fixture-notice";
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
        title="A conversation, not a long form."
      />
      <FixtureNotice>
        Messages and profile values stay in browser memory for this preview. No
        conversation, profile, or correction API is called.
      </FixtureNotice>
      <IntakeChat />
    </div>
  );
}
