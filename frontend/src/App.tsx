import { FormEvent, useEffect, useState } from 'react';
import { GroupCard } from './components/GroupCard';
import { RecommendedGrid } from './components/RecommendedGrid';
import { ApiError, Recommendation, SearchResponse } from './types';

const initialQuery = 'Legacy United Optimus Prime';

export default function App() {
  const [query, setQuery] = useState(initialQuery);
  const [data, setData] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [recommendations, setRecommendations] = useState<Recommendation[]>([]);

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!query.trim()) {
      setError('Please enter a figure name.');
      return;
    }
    try {
      setError(null);
      setLoading(true);
      const response = await fetch(`/api/search?query=${encodeURIComponent(query)}`);
      if (!response.ok) {
        throw new Error('Failed to load listings');
      }
      const payload: SearchResponse = await response.json();
      setData(payload);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  };

  const hasGroups = data && data.groups.length > 0;

  useEffect(() => {
    fetch('/api/recommendations')
      .then((res) => res.json())
      .then((payload: Recommendation[]) => setRecommendations(payload))
      .catch(() => {});
  }, []);

  return (
    <div className="app-shell">
      <header>
        <div className="hero-title">TFFinder</div>
        <p className="hero-subtitle">
          Compare prices, see ratings, and track down the best deal on any Transformers figure without hammering the
          shops.
        </p>
      </header>

      <form className="search-form" onSubmit={onSubmit}>
        <input
          className="search-input"
          placeholder="Search for a figure (e.g. MP-52 Starscream)"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
        <button className="search-button" type="submit" disabled={loading}>
          {loading ? 'Scanning…' : 'Scan'}
        </button>
      </form>

      {data && (
        <div className="status-pill">
          {data.cached ? 'Showing cached data' : 'Fresh scan ran'} · {data.groups.length} match(es)
        </div>
      )}

      {error && <div className="error-callout">{error}</div>}

      {data && data.errors.length > 0 && (
        <div className="error-callout">
          <strong>Some retailers failed to respond:</strong>
          <ul>
            {data.errors.map((err: ApiError) => (
              <li key={err.retailer}>
                {err.retailer}: {err.message}
              </li>
            ))}
          </ul>
        </div>
      )}

      {hasGroups ? (
        <div className="card-grid">
          {data?.groups.map((group) => (
            <GroupCard key={group.canonical_name} group={group} />
          ))}
        </div>
      ) : (
        <div className="empty-state">
          {loading ? 'Ping-ing retailers…' : 'No data yet. Run a scan to see pricing intel.'}
        </div>
      )}

      <RecommendedGrid recommendations={recommendations} />
    </div>
  );
}
