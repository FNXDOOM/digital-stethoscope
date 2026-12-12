import { ApplicationShell } from "@/components/layout/application-shell";

export default function WorkspaceLayout({ children }: { children: React.ReactNode }) {
  return <ApplicationShell>{children}</ApplicationShell>;
}
