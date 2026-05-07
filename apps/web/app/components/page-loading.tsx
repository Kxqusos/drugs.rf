export default function PageLoading() {
  return (
    <div className="page-loading" role="status" aria-live="polite">
      <span className="page-loading-mark" aria-hidden="true" />
      <span>Загружаем страницу</span>
    </div>
  );
}
