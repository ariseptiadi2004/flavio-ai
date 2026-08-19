const track = document.querySelector(".carousel_track");
const slides = document.querySelectorAll(".carousel_track img");
const dots = document.querySelectorAll(".dot");

let index = 0;

function updateSlide() {
  track.style.transform = `translateX(-${index * 100}%)`;

  dots.forEach((dot) => dot.classList.remove("active"));
  dots[index].classList.add("active");
}

setInterval(() => {
  index = (index + 1) % slides.length;
  updateSlide();
}, 3000);

updateSlide();

// SEARCH
const searchInput = document.getElementById("searchInput");
const searchButton = document.getElementById("searchButton");

if (searchButton) {
  searchButton.addEventListener("click", () => {
    const keyword = searchInput.value.trim();

    if (keyword !== "") {
      window.location.href = `search.html?query=${encodeURIComponent(keyword)}`;
    }
  });
}

// ENTER KEY
if (searchInput) {
  searchInput.addEventListener("keypress", (e) => {
    if (e.key === "Enter") {
      searchButton.click();
    }
  });
}
