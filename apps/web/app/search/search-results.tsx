import { MapPin, Route, ShoppingCart } from "lucide-react";
import type { Offer } from "../flow-model";

export const fallbackOffers: Offer[] = [
  {
    offer_id: "demo-offer-1",
    medicine: { name: "Цетрин", dosage: "10 мг", form: "таблетки" },
    pharmacy: {
      id: "demo-pharmacy-1",
      name: "Аптека №1",
      address: "Тверская ул., 7",
      distance_meters: 420,
      is_verified: true
    },
    availability: "in_stock",
    price_kopeks: 31200
  },
  {
    offer_id: "demo-offer-2",
    medicine: { name: "Цетрин", dosage: "10 мг", form: "таблетки" },
    pharmacy: {
      id: "demo-pharmacy-2",
      name: "Планета Здоровья",
      address: "Большая Дмитровка, 12",
      distance_meters: 710,
      is_verified: true
    },
    availability: "low_stock",
    price_kopeks: 28900
  },
  {
    offer_id: "demo-offer-3",
    medicine: { name: "Цетрин", dosage: "10 мг", form: "таблетки" },
    pharmacy: {
      id: "demo-pharmacy-3",
      name: "Горздрав",
      address: "Страстной б-р, 4",
      distance_meters: 1100,
      is_verified: true
    },
    availability: "in_stock",
    price_kopeks: 34500
  }
];

type SearchResultsProps = {
  offers?: Offer[];
  cartCount?: number;
  routeMessage?: string;
  yandexApiKey?: string;
  onAddCartItem?: (offer: Offer) => void;
  onBuildRoute?: (offer: Offer) => void;
};

export default function SearchResults({
  offers = fallbackOffers,
  cartCount = 0,
  routeMessage = "Выберите аптеку, чтобы построить маршрут.",
  yandexApiKey,
  onAddCartItem,
  onBuildRoute
}: SearchResultsProps) {
  return (
    <section className="search-results" aria-labelledby="nearby-title">
      <div className="section-title">
        <h2 id="nearby-title">Аптеки рядом</h2>
        <span>{`Корзина: ${cartCount} позиций`}</span>
      </div>

      <div className="search-results-grid">
        <div className="pharmacy-list">
          {offers.map((offer) => (
            <article className="pharmacy-row interactive-lift" key={offer.offer_id}>
              <span className="pharmacy-logo health" aria-hidden="true">
                +
              </span>
              <span className="pharmacy-info">
                <strong>{offer.pharmacy.name}</strong>
                <span>
                  <MapPin aria-hidden="true" size={15} />
                  {formatDistance(offer.pharmacy.distance_meters)} · {offer.pharmacy.address}
                </span>
              </span>
              <span className="availability">{offer.availability === "low_stock" ? "Мало" : "В наличии"}</span>
              <span className="price">{formatPrice(offer.price_kopeks)}</span>
              <span className="row-actions">
                <button type="button" onClick={() => onAddCartItem?.(offer)}>
                  <ShoppingCart aria-hidden="true" size={15} />
                  В корзину
                </button>
                <button type="button" onClick={() => onBuildRoute?.(offer)}>
                  <Route aria-hidden="true" size={15} />
                  Построить маршрут
                </button>
              </span>
            </article>
          ))}
        </div>

        <div className="map-panel search-map-panel" aria-label="Карта ближайших аптек">
          <div className="map-grid" />
          <span className="map-pin pin-a">✚</span>
          <span className="map-pin pin-b">✚</span>
          <span className="map-pin pin-c">✚</span>
          <span className="user-pin" />
          <span className="route-status">
            Ключ карт {yandexApiKey ? "настроен" : "не задан"} · {routeMessage}
          </span>
        </div>
      </div>
    </section>
  );
}

function formatPrice(priceKopeks: number) {
  return `от ${Math.round(priceKopeks / 100)} ₽`;
}

function formatDistance(distanceMeters: number) {
  return distanceMeters >= 1000 ? `${(distanceMeters / 1000).toFixed(1).replace(".", ",")} км` : `${distanceMeters} м`;
}
