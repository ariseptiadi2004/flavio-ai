/**
 * terdekat.js — Halaman Rekomendasi Terdekat
 * Requires: api.js loaded before this script
 */
(async function () {
  const container = document.getElementById("rekomendasi-food-container");
  if (!container) return;

  showSpinner(container, "Mencari restoran terdekat…");

  try {
    // Get user location from cache or resolve
    const loc = await getUserLocation();
    const city = loc.city || "purwokerto";

    const resp = await apiFetch("/recommendation", {
      method: "POST",
      body: JSON.stringify({
        city: city,
        latitude: loc.latitude,
        longitude: loc.longitude,
        sort: "popular",
        limit: 20,
      }),
    });

    const items = resp?.data || [];
    items.sort((a, b) => {
      const da = a.distance_km || 9999;
      const db = b.distance_km || 9999;
      return da - db;
    });

    if (items.length === 0) {
      showError(
        container,
        "Belum ada data restoran terdekat. Backend mungkin sedang memuat data.",
      );
      return;
    }

    const userLocation = JSON.parse(
      sessionStorage.getItem("flavio_user_location") || "{}",
    );

    if (userLocation.latitude && userLocation.longitude) {
      items.forEach((item) => {
        item.distance_km = Number(
          calculateDistance(
            userLocation.latitude,
            userLocation.longitude,
            item.latitude,
            item.longitude,
          ) || 9999,
        );
      });

      items.sort((a, b) => a.distance_km - b.distance_km);
    }

    container.innerHTML = items
      .map((item) => buildFoodCard(item, "../"))
      .join("");
  } catch (e) {
    console.error("[Terdekat]", e);
    showError(container, "Gagal memuat data. Pastikan backend berjalan.");
  }
})();
