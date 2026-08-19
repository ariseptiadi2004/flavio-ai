/**
 * terlaris.js — Halaman Rekomendasi Terlaris (Rating Tertinggi)
 * Requires: api.js loaded before this script
 */
(async function () {
  const container = document.getElementById("rekomendasi-food-container");
  if (!container) return;

  showSpinner(container, "Memuat menu terlaris…");

  try {
    const loc = await getUserLocation();
    const city = loc.city || "purwokerto";

    const resp = await apiFetch("/recommendation", {
      method: "POST",
      body: JSON.stringify({
        city: city,
        sort: "rating",
        limit: 20,
      }),
    });

    const items = resp?.data || [];

    if (items.length === 0) {
      showError(container, "Belum ada data menu terlaris. Backend mungkin sedang memuat data.");
      return;
    }

    container.innerHTML = items.map((item) => buildFoodCard(item, "../")).join("");
  } catch (e) {
    console.error("[Terlaris]", e);
    showError(container, "Gagal memuat data. Pastikan backend berjalan.");
  }
})();
