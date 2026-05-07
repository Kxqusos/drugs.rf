export default function PageLoading() {
  return (
    <div className="page-loading page-transition" role="status" aria-live="polite">
      <span className="page-loading-mark" aria-hidden="true" />
      <span>Загружаем страницу</span>
      <span className="skeleton-line" aria-hidden="true" />
      <span className="skeleton-line short" aria-hidden="true" />
    </div>
  );
}
