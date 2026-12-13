import { Card } from "../components/ui/Card";
import { StateBlock } from "../components/ui/StateBlock";

export function SettingsPage() {
  return (
    <div className="space-y-6">
      <div>
        <p className="micro-label">Configuration</p>
        <h1 className="mt-1 text-xl font-semibold tracking-tight text-[var(--color-text-primary)]">
          Outlook Connection & Preferences
        </h1>
      </div>

      <StateBlock
        eyebrow="Phase 2 Dependency"
        title="Microsoft Entra ID OAuth pending setup"
        description="MOTION requests only delegated Mail.Read permissions. OAuth tokens are stored encrypted on the backend and never exposed to browser storage."
      />

      <Card>
        <p className="micro-label mb-2">Privacy Controls</p>
        <p className="text-sm text-[var(--color-text-secondary)]">
          Disconnect mailbox and full account deletion workflows will be enabled alongside
          authentication in Phase 2.
        </p>
      </Card>
    </div>
  );
}
