/**
 * menu_hemat.js — Halaman Rekomendasi Menu Hemat (Termurah)
 * Requires: api.js loaded before this script
 */
(async function () {
  const container = document.getElementById("rekomendasi-food-container");
  if (!container) return;

  showSpinner(container, "Mencari menu paling hemat…");

  try {
    const loc = await getUserLocation();
    const city = loc.city || "purwokerto";

    const resp = await apiFetch("/recommendation", {
      method: "POST",
      body: JSON.stringify({
        city: city,
        sort: "price_asc",
        limit: 20,
      }),
    });

    const items = resp?.data || [];

    if (items.length === 0) {
      showError(container, "Belum ada data menu hemat. Backend mungkin sedang memuat data.");
      return;
    }

    container.innerHTML = items.map((item) => buildFoodCard(item, "../")).join("");
  } catch (e) {
    console.error("[MenuHemat]", e);
    showError(container, "Gagal memuat data. Pastikan backend berjalan.");
  }
})();
