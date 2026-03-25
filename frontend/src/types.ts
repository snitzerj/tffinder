export interface Listing {
  retailer: string;
  title: string;
  price: number | null;
  currency: string;
  url: string;
  rating: number | null;
  reviews_count: number | null;
  raw_price: string | null;
}

export interface Group {
  canonical_name: string;
  cheapest: Listing | null;
  aggregated_rating: number | null;
  total_reviews: number;
  listings: Listing[];
}

export interface ApiError {
  retailer: string;
  message: string;
}

export interface SearchResponse {
  query: string;
  cached: boolean;
  groups: Group[];
  errors: ApiError[];
}
