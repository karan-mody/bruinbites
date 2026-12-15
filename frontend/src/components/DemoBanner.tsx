/** Shown whenever the menu on screen is sample data rather than a real scraped menu. */
export function DemoBanner({ what }: { what: string }) {
  return (
    <p className="demo-banner" role="status">
      <strong>Demo data.</strong> {what} is a sample menu loaded for testing, not what the dining
      hall is actually serving. Run <code>python -m app.cli daily</code> to load real menus.
    </p>
  );
}
