import { ButtonLink, EmptyState } from "@/components/ui";

export default function NotFound() {
  return (
    <EmptyState title="Page not found">
      <p>That page doesn&apos;t exist. It may be a run that was deleted.</p>
      <div className="mt-4">
        <ButtonLink href="/">Back to runs</ButtonLink>
      </div>
    </EmptyState>
  );
}
