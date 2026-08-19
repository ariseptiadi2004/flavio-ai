/**
 * beranda.js — Homepage logic for Flavio AI
 * Requires: api.js loaded before this script
 */

(async function () {
  // ── Element references ──────────────────────────────────────
  const nearestContainer = document.getElementById("box_card_terdekat");
  const cheapestContainer = document.getElementById("box_card_hemat");
  const popularContainer = document.getElementById("box_card_terlaris");
  const locationBadge = document.getElementById("location_badge");

  // ── Loading helper ──────────────────────────────────────────
  function showLoading(container) {
    if (!container) return;
    container.innerHTML = `
      <div class="loading-cards">
        <div class="loading-skeleton"></div>
        <div class="loading-skeleton"></div>
        <div class="loading-skeleton"></div>
      </div>`;
  }

  function showError(container, msg = "Gagal memuat data.") {
    if (!container) return;
    container.innerHTML = `<p class="error-msg">${msg}</p>`;
  }

  // ── Resolve user location ───────────────────────────────────
  let userCity = "purwokerto";
  try {
    showLoading(nearestContainer);
    showLoading(cheapestContainer);
    showLoading(popularContainer);

    const loc = await getUserLocation();
    userCity = loc.city || "purwokerto";

    if (locationBadge) {
      locationBadge.textContent = `📍 ${userCity.charAt(0).toUpperCase() + userCity.slice(1)}`;
    }
  } catch (e) {
    console.warn("[Beranda] Could not resolve location:", e);
  }

  // ── Helper: render up to 3 cards ───────────────────────────
  function renderCards(container, items, limit = 3) {
    if (!container) return;
    if (!items || items.length === 0) {
      showError(
        container,
        "Data belum tersedia. Backend mungkin sedang memuat.",
      );
      return;
    }
    container.innerHTML = items
      .slice(0, limit)
      .map((item) => buildFoodCard(item, ""))
      .join("");
  }

  // ── Fetch Terdekat (popular by location) ───────────────────
  const fetchTerdekat = async () => {
    try {
      const loc = await getUserLocation();

      const resp = await apiFetch(`/recommendation`, {
        method: "POST",
        body: JSON.stringify({
          city: userCity,
          latitude: loc.latitude,
          longitude: loc.longitude,
          sort: "popular",
          limit: 20,
        }),
      });

      const items = resp?.data || [];

      items.forEach((item) => {
        item.distance_km = Number(
          calculateDistance(
            loc.latitude,
            loc.longitude,
            item.latitude,
            item.longitude,
          ) || 9999,
        );
      });

      items.sort((a, b) => a.distance_km - b.distance_km);

      renderCards(nearestContainer, items, 3);
    } catch (e) {
      showError(nearestContainer, "Gagal memuat data terdekat.");
    }
  };

  // ── Fetch Menu Hemat (cheapest) ────────────────────────────
  const fetchMenuHemat = async () => {
    try {
      const resp = await apiFetch(`/recommendation`, {
        method: "POST",
        body: JSON.stringify({
          city: userCity,
          sort: "price_asc",
          limit: 6,
        }),
      });
      renderCards(cheapestContainer, resp?.data, 3);
    } catch (e) {
      showError(cheapestContainer, "Gagal memuat menu hemat.");
    }
  };

  // ── Fetch Terlaris (top rated) ────────────────────────────
  const fetchTerlaris = async () => {
    try {
      const resp = await apiFetch(`/recommendation`, {
        method: "POST",
        body: JSON.stringify({
          city: userCity,
          sort: "rating",
          limit: 6,
        }),
      });
      renderCards(popularContainer, resp?.data, 3);
    } catch (e) {
      showError(popularContainer, "Gagal memuat data terlaris.");
    }
  };

  // ── Run all fetches in parallel ────────────────────────────
  await Promise.all([fetchTerdekat(), fetchMenuHemat(), fetchTerlaris()]);
})();
