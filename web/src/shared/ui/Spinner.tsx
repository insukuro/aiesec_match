export function Spinner({ label = "Загрузка" }: { label?: string }) {
  return <div className="ui-spinner" role="status" aria-label={label} />;
}
