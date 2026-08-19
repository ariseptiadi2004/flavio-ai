/**
 * api.js — Shared API configuration & utilities for Flavio AI frontend
 * All pages should load this script before their own JS.
 *
 * Includes:
 * - API fetch wrapper
 * - Loading spinner
 * - Foursquare Places API helper
 * - Location resolution
 * - Card builders
 */

const API_BASE = "http://localhost:8000/api";
const FSQ_API_KEY = "TEE2IBYX5N5IA4FTHMK0T32E2AO1PYJMEU0D4O00NHTZUQXN";
const FSQ_BASE = "https://api.foursquare.com/v3";

// ── Inject global spinner CSS ─────────────────────────────────
(function injectSpinnerCSS() {
  const style = document.createElement("style");
  style.textContent = `
    .flavio-spinner-wrap {
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      padding: 2.5rem 1rem;
      gap: 0.75rem;
      width: 100%;
    }
    .flavio-spinner {
      width: 44px;
      height: 44px;
      border: 4px solid #f0f0f0;
      border-top-color: #e8521a;
      border-radius: 50%;
      animation: flavio-spin 0.75s linear infinite;
    }
    .flavio-spinner-label {
      font-size: 0.9rem;
      color: #888;
      font-family: 'Poppins', sans-serif;
    }
    @keyframes flavio-spin {
      to { transform: rotate(360deg); }
    }
    .flavio-notice {
      background: #fff8f0;
      border: 1px solid #f0b080;
      border-radius: 8px;
      padding: 0.65rem 1rem;
      font-size: 0.8rem;
      color: #a06020;
      font-family: 'Poppins', sans-serif;
      margin-top: 0.5rem;
      max-width: 480px;
      text-align: center;
    }
    .loading-skeleton {
      background: linear-gradient(90deg, #f0f0f0 25%, #e6e6e6 50%, #f0f0f0 75%);
      background-size: 200% 100%;
      animation: shimmer 1.5s infinite;
      border-radius: 12px;
      height: 220px;
      flex: 1;
      min-width: 150px;
    }
    .loading-cards {
      display: flex;
      gap: 1rem;
      width: 100%;
    }
    @keyframes shimmer {
      0%   { background-position: 200% 0; }
      100% { background-position: -200% 0; }
    }
    .error-msg {
      color: #999;
      padding: 1rem;
      font-family: 'Poppins', sans-serif;
      font-size: 0.9rem;
    }
  `;
  document.head.appendChild(style);
})();

// ─────────────────────────────────────────────────────────────
// Spinner helpers
// ─────────────────────────────────────────────────────────────

/**
 * Show a loading spinner inside a container element.
 * @param {HTMLElement|null} container
 * @param {string} [label]
 * @param {boolean} [showNotice] - show scraping notice
 */
function showSpinner(container, label = "Memuat data…", showNotice = false) {
  if (!container) return;
  container.innerHTML = `
    <div class="flavio-spinner-wrap">
      <div class="flavio-spinner"></div>
      <span class="flavio-spinner-label">${label}</span>
      ${showNotice ? `<div class="flavio-notice">⏳ Jika data belum ada di database, sistem akan mengambil data terbaru. Mohon tunggu sejenak.</div>` : ""}
    </div>`;
}

/**
 * Show 3 skeleton cards in a container.
 * @param {HTMLElement|null} container
 */
function showSkeletons(container, count = 3) {
  if (!container) return;
  container.innerHTML = `
    <div class="loading-cards">
      ${Array.from({ length: count }, () => `<div class="loading-skeleton"></div>`).join("")}
    </div>`;
}

/**
 * Show error message in a container.
 * @param {HTMLElement|null} container
 * @param {string} [msg]
 */
function showError(container, msg = "Gagal memuat data.") {
  if (!container) return;
  container.innerHTML = `<p class="error-msg">${msg}</p>`;
}

// ─────────────────────────────────────────────────────────────
// API fetch wrapper
// ─────────────────────────────────────────────────────────────

/**
 * Generic fetch wrapper with error handling.
 * @param {string} path - API path (e.g. '/home/popular')
 * @param {RequestInit} [options]
 * @returns {Promise<any|null>}
 */
async function apiFetch(path, options = {}) {
  const url = `${API_BASE}${path}`;
  try {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    if (!res.ok) {
      console.warn(`[API] ${res.status} for ${url}`);
      return null;
    }
    return await res.json();
  } catch (err) {
    console.error(`[API] Network error for ${url}:`, err);
    return null;
  }
}

// ─────────────────────────────────────────────────────────────
// Foursquare Places API helper
// ─────────────────────────────────────────────────────────────

/**
 * Search for a venue on Foursquare by coordinates and name.
 * @param {number} lat
 * @param {number} lng
 * @param {string} name
 * @returns {Promise<object|null>}
 */
async function fsqSearchVenue(lat, lng, name) {
  if (!lat || !lng) return null;
  try {
    const url = `${FSQ_BASE}/places/search?ll=${lat},${lng}&radius=500&limit=3&query=${encodeURIComponent(name)}`;
    const res = await fetch(url, {
      headers: {
        Authorization: FSQ_API_KEY,
        Accept: "application/json",
      },
    });
    if (!res.ok) return null;
    const data = await res.json();
    return data.results?.[0] || null;
  } catch (err) {
    console.warn("[FSQ] Search error:", err);
    return null;
  }
}

/**
 * Get Foursquare venue photos.
 * @param {string} fsqId - Foursquare place ID
 * @returns {Promise<string|null>} first photo URL
 */
async function fsqGetPhoto(fsqId) {
  if (!fsqId) return null;
  try {
    const url = `${FSQ_BASE}/places/${fsqId}/photos?limit=1`;
    const res = await fetch(url, {
      headers: {
        Authorization: FSQ_API_KEY,
        Accept: "application/json",
      },
    });
    if (!res.ok) return null;
    const data = await res.json();
    const photo = data[0];
    if (photo) return `${photo.prefix}original${photo.suffix}`;
    return null;
  } catch (err) {
    console.warn("[FSQ] Photo error:", err);
    return null;
  }
}

// ─────────────────────────────────────────────────────────────
// Location helpers
// ─────────────────────────────────────────────────────────────

/**
 * Get or resolve user location.
 * Checks sessionStorage cache, then navigator.geolocation.
 * @returns {Promise<{city: string, latitude: number|null, longitude: number|null}>}
 */
async function getUserLocation() {
  return new Promise((resolve) => {
    const cached = sessionStorage.getItem("flavio_user_location");
    if (cached) {
      resolve(JSON.parse(cached));
      return;
    }
    if (!navigator.geolocation) {
      resolve({ city: "purwokerto", latitude: null, longitude: null });
      return;
    }
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const lat = pos.coords.latitude;
        const lon = pos.coords.longitude;
        const resp = await apiFetch("/location", {
          method: "POST",
          body: JSON.stringify({ latitude: lat, longitude: lon }),
        });
        const city = resp?.city || "purwokerto";
        const result = { city, latitude: lat, longitude: lon };
        sessionStorage.setItem("flavio_user_location", JSON.stringify(result));
        resolve(result);
      },
      () => {
        const saved =
          localStorage.getItem("flavio_selected_city") || "purwokerto";
        resolve({ city: saved, latitude: null, longitude: null });
      },
      { timeout: 6000 },
    );
  });
}

// ─────────────────────────────────────────────────────────────
// Formatting helpers
// ─────────────────────────────────────────────────────────────

/**
 * Format price to Indonesian Rupiah string.
 * @param {number|null} price
 * @returns {string}
 */
function formatRupiah(price) {
  if (price == null || price === 0) return "Harga tidak tersedia";
  return `Mulai dari Rp ${price.toLocaleString("id-ID")}`;
}

/**
 * Format rating to star string.
 * @param {number|null} rating
 * @returns {string}
 */
function formatRating(rating) {
  if (rating == null) return "";
  return `⭐ ${Number(rating).toFixed(1)}`;
}

// ─────────────────────────────────────────────────────────────
// Card builder helpers
// ─────────────────────────────────────────────────────────────

/**
 * Build a food card HTML from a menu item object.
 * Matches the existing card design in beranda.html.
 * @param {object} item
 * @param {string} [linkPrefix='']
 * @returns {string}
 */

function calculateDistance(lat1, lon1, lat2, lon2) {
  if (!lat1 || !lon1 || !lat2 || !lon2) return null;

  const R = 6371;

  const dLat = ((lat2 - lat1) * Math.PI) / 180;
  const dLon = ((lon2 - lon1) * Math.PI) / 180;

  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos((lat1 * Math.PI) / 180) *
      Math.cos((lat2 * Math.PI) / 180) *
      Math.sin(dLon / 2) ** 2;

  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));

  return (R * c).toFixed(1);
}

function buildFoodCard(item, linkPrefix = "") {
  const imgSrc = item.image_url || `${linkPrefix}img/produk/fore coffe.jpg`;
  const rating = formatRating(item.rating);
  const price = formatRupiah(item.price);
  const name = item.menu_name || item.restaurant_name || "-";
  const category = item.category || "-";
  let locationText = item.city || "";

  const userLocation = JSON.parse(
    sessionStorage.getItem("flavio_user_location") || "{}",
  );

  if (
    userLocation.latitude &&
    userLocation.longitude &&
    item.latitude &&
    item.longitude
  ) {
    const km = calculateDistance(
      userLocation.latitude,
      userLocation.longitude,
      item.latitude,
      item.longitude,
    );

    locationText = `${km} km`;
  }

  return `
    <a class="food-item" href="${linkPrefix}detail page/detail_page.html?id=${encodeURIComponent(item.restaurant_id)}">
      <div class="food-img">
        <img
          src="${imgSrc}"
          alt="${name}"
          onerror="this.src='${linkPrefix}img/produk/fore coffe.jpg'"
          loading="lazy"
        />
      </div>
      <h3>${name}</h3>
      <p class="kategori">${category}</p>
      <div class="info">
        <span class="jarak">
          <img src="${linkPrefix}img/icon/location.png" class="icon-lokasi" alt="" />
          ${locationText}
        </span>
        <span class="harga">${price}${rating ? "&nbsp;&nbsp;" + rating : ""}</span>
      </div>
    </a>`;
}

/**
 * Build a search result card HTML.
 * @param {object} item
 * @param {string} [linkPrefix='']
 * @returns {string}
 */
function buildSearchCard(item, linkPrefix = "") {
  const imgSrc = item.image_url || `${linkPrefix}img/logo/foto produk.jpg`;
  const rating = formatRating(item.rating);
  const price = formatRupiah(item.price);
  const name = item.restaurant_name || "-";
  const menuName = item.menu_name || "-";
  const category = item.category || "-";
  let locationText = item.city || "";

  const userLocation = JSON.parse(
    sessionStorage.getItem("flavio_user_location") || "{}",
  );

  if (
    userLocation.latitude &&
    userLocation.longitude &&
    item.latitude &&
    item.longitude
  ) {
    const km = calculateDistance(
      userLocation.latitude,
      userLocation.longitude,
      item.latitude,
      item.longitude,
    );

    locationText = `${km} km`;
  }

  return `
    <a class="search-item" href="${linkPrefix}detail page/detail_page.html?id=${encodeURIComponent(item.restaurant_id)}">
      <img
        src="${imgSrc}"
        class="search-image"
        alt="${name}"
        onerror="this.src='${linkPrefix}img/logo/foto produk.jpg'"
        loading="lazy"
      />
      <div class="search-content">
        <h3>${name}</h3>
        <p class="kategori">${category}</p>
        <p>${menuName}</p>

        <div class="search-info-bottom">
          <span class="jarak">
            <img src="${linkPrefix}img/icon/location.png"
                class="icon-lokasi"
                alt="" />
            ${locationText}
          </span>

          <span class="harga">
            ${price}${rating ? "&nbsp;&nbsp;" + rating : ""}
          </span>
        </div>
      </div>
    </a>`;
}
