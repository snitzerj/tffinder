import { Group } from '../types';

interface Props {
  group: Group;
}

const formatPrice = (price: number | null, fallback?: string | null) => {
  if (price === null) return fallback ?? 'N/A';
  return `$${price.toFixed(2)}`;
};

export function GroupCard({ group }: Props) {
  const cheapest = group.cheapest;
  return (
    <div className="group-card">
      <div className="group-header">
        <div className="group-title">{group.canonical_name}</div>
        {cheapest && (
          <div className="group-subtitle">
            Cheapest at <strong>{cheapest.retailer}</strong> for {formatPrice(cheapest.price, cheapest.raw_price)}
          </div>
        )}
        {!cheapest && <div className="group-subtitle">No price data provided</div>}
        {group.aggregated_rating && (
          <div className="group-subtitle">
            Avg rating {group.aggregated_rating.toFixed(2)} across {group.total_reviews} reviews
          </div>
        )}
      </div>
      <div>
        {group.listings.map((listing) => (
          <div key={`${group.canonical_name}-${listing.retailer}-${listing.url}`} className="offer-row">
            <div>
              <div className="offer-retailer">{listing.retailer}</div>
              <a href={listing.url} target="_blank" rel="noreferrer">
                Visit product page
              </a>
            </div>
            <div>
              <div className="offer-price">{formatPrice(listing.price, listing.raw_price)}</div>
              {listing.rating && (
                <div className="offer-rating">
                  ⭐ {listing.rating.toFixed(1)} · {listing.reviews_count ?? 0} reviews
                </div>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
