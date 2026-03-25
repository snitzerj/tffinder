import { Recommendation } from '../types';

interface Props {
  recommendations: Recommendation[];
}

const colors = [
  'linear-gradient(135deg, #ff512f, #dd2476)',
  'linear-gradient(135deg, #1CB5E0, #000851)',
  'linear-gradient(135deg, #43CBFF, #9708CC)',
  'linear-gradient(135deg, #FFE53B, #FF2525)',
];

export function RecommendedGrid({ recommendations }: Props) {
  if (!recommendations.length) {
    return null;
  }
  return (
    <section className="recommended">
      <div className="recommended-header">
        <h2>Energon-Powered Picks</h2>
        <p>Handpicked mash-ups from every retailer, refreshed after each harvest.</p>
      </div>
      <div className="recommended-grid">
        {recommendations.map((rec, index) => (
          <article
            key={rec.product_id}
            className="recommended-card"
            style={{ background: colors[index % colors.length] }}
          >
            <div className="card-headline">
              <div>
                <h3>{rec.name}</h3>
                <span>{rec.listings.length} retailer matches</span>
              </div>
            </div>
            {rec.hero_image ? (
              <img src={rec.hero_image} alt={rec.name} className="recommended-image" />
            ) : (
              <div className="recommended-image placeholder">No image yet</div>
            )}
            <ul className="listing-links">
              {rec.listings.slice(0, 3).map((listing) => (
                <li key={listing.retailer}>
                  <span>{listing.retailer}</span>
                  <a href={listing.url} target="_blank" rel="noreferrer">
                    {listing.price ? `$${listing.price.toFixed(2)}` : 'See price'} →
                  </a>
                </li>
              ))}
            </ul>
            <p className="card-footnote">Aggregated from {rec.listings.length} live listings.</p>
          </article>
        ))}
      </div>
    </section>
  );
}
