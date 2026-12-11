(() => {
  "use strict";

  const data = Array.isArray(window.MY_BRUTALIST_MAP_DATA)
    ? window.MY_BRUTALIST_MAP_DATA
    : [];

  const elements = {
    search: document.querySelector("#search"),
    continent: document.querySelector("#continent"),
    country: document.querySelector("#country"),
    condition: document.querySelector("#condition"),
    type: document.querySelector("#type"),
    reset: document.querySelector("#reset-filters"),
    count: document.querySelector("#count"),
    results: document.querySelector("#results"),
    errorBanner: document.querySelector("[data-error-banner]"),
  };

  const state = {
    map: null,
    layerGroup: null,
    markers: [],
    filtered: [],
    tileErrorCount: 0,
  };

  const collator = new Intl.Collator("en", { sensitivity: "base", numeric: true });

  function showError(message) {
    if (!elements.errorBanner) return;
    elements.errorBanner.textContent = message;
    elements.errorBanner.hidden = false;
  }

  function hideError() {
    if (!elements.errorBanner) return;
    elements.errorBanner.hidden = true;
    elements.errorBanner.textContent = "";
  }

  function normalise(value) {
    return String(value ?? "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLocaleLowerCase("en")
      .trim();
  }

  function escapeHtml(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#039;");
  }

  function formatLabel(value) {
    return String(value ?? "").replaceAll("-", " / ");
  }

  function uniqueSorted(values) {
    return [...new Set(values.filter(Boolean))].sort(collator.compare);
  }

  function fillSelect(select, values, firstLabel, selectedValue = "") {
    if (!select) return;
    select.replaceChildren();
    const firstOption = new Option(firstLabel, "");
    select.add(firstOption);
    values.forEach((value) => select.add(new Option(formatLabel(value), value)));
    select.value = values.includes(selectedValue) ? selectedValue : "";
  }

  function populateFilters() {
    fillSelect(
      elements.continent,
      uniqueSorted(data.map((building) => building.continent)),
      "All continents",
      elements.continent?.value
    );
    populateCountries();
    fillSelect(
      elements.condition,
      uniqueSorted(data.map((building) => building.condition)),
      "All conditions",
      elements.condition?.value
    );
    fillSelect(
      elements.type,
      uniqueSorted(data.map((building) => building.type)),
      "All types",
      elements.type?.value
    );
  }

  function populateCountries() {
    const selectedContinent = elements.continent?.value ?? "";
    const currentCountry = elements.country?.value ?? "";
    const countries = uniqueSorted(
      data
        .filter((building) => !selectedContinent || building.continent === selectedContinent)
        .map((building) => building.country)
    );
    fillSelect(elements.country, countries, "All countries", currentCountry);
  }

  function getFilteredData() {
    const query = normalise(elements.search?.value);
    const continent = elements.continent?.value ?? "";
    const country = elements.country?.value ?? "";
    const condition = elements.condition?.value ?? "";
    const type = elements.type?.value ?? "";

    return data.filter((building) => {
      if (continent && building.continent !== continent) return false;
      if (country && building.country !== country) return false;
      if (condition && building.condition !== condition) return false;
      if (type && building.type !== type) return false;
      if (!query) return true;

      const searchable = normalise([
        building.id,
        building.name,
        building.city,
        building.country,
        building.year,
        building.architects,
        building.type,
        building.condition,
      ].join(" "));
      return searchable.includes(query);
    });
  }

  function makeMarkerIcon() {
    return L.divIcon({
      className: "brutalist-marker",
      iconSize: [24, 33],
      iconAnchor: [12, 31],
      popupAnchor: [0, -27],
      html: `
        <svg width="24" height="33" viewBox="0 0 24 33" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
          <path d="M12 1C5.92 1 1 5.92 1 12c0 8.25 11 19 11 19s11-10.75 11-19C23 5.92 18.08 1 12 1Z" fill="#ffd400" stroke="#111" stroke-width="2"/>
          <circle cx="12" cy="12" r="3.5" fill="#111"/>
        </svg>`,
    });
  }

  function mediaBadges(building) {
    const media = building.media ?? {};
    const labels = [];
    if (media.pictures) labels.push("Photos");
    if (media.plans) labels.push("Plans");
    if (media.sections) labels.push("Sections");
    if (!labels.length) return "";
    return `<div class="media-badges">${labels
      .map((label) => `<span class="media-badge">${escapeHtml(label)}</span>`)
      .join("")}</div>`;
  }

  function popupHtml(building) {
    const pageAction = building.hasPage && building.pageUrl
      ? `<a class="popup-action" href="${escapeHtml(building.pageUrl)}" target="_blank" rel="noopener noreferrer">Explore this building</a>`
      : '<span class="popup-pending">Building page in preparation</span>';

    return `
      <article>
        <h2 class="popup-title">${escapeHtml(building.name)}</h2>
        <p class="popup-location">${escapeHtml(building.city)}, ${escapeHtml(building.country)}</p>
        <dl class="popup-details">
          <dt>Year</dt><dd>${escapeHtml(building.year)}</dd>
          <dt>Architect</dt><dd>${escapeHtml(building.architects)}</dd>
          <dt>Type</dt><dd>${escapeHtml(formatLabel(building.type))}</dd>
          <dt>Condition</dt><dd>${escapeHtml(formatLabel(building.condition))}</dd>
        </dl>
        ${mediaBadges(building)}
        ${pageAction}
      </article>`;
  }

  function setHighlight(index, highlighted) {
    const marker = state.markers[index];
    if (marker?._icon) marker._icon.classList.toggle("is-highlighted", highlighted);
    const result = elements.results?.querySelector(`[data-result-index="${index}"]`);
    if (result) result.classList.toggle("is-highlighted", highlighted);
  }

  function renderMarkers(buildings) {
    state.layerGroup.clearLayers();
    state.markers = buildings.map((building, index) => {
      const marker = L.marker(building.coords, {
        icon: makeMarkerIcon(),
        title: building.name,
        alt: building.name,
        riseOnHover: true,
      });
      marker.bindPopup(popupHtml(building), { maxWidth: 310 });
      marker.on("mouseover", () => setHighlight(index, true));
      marker.on("mouseout", () => setHighlight(index, false));
      marker.addTo(state.layerGroup);
      return marker;
    });
  }

  function renderResults(buildings) {
    if (!elements.results) return;
    elements.results.replaceChildren();

    if (!buildings.length) {
      const empty = document.createElement("li");
      empty.className = "empty-results";
      empty.textContent = "No buildings match those filters. Try broadening your search.";
      elements.results.append(empty);
      return;
    }

    const fragment = document.createDocumentFragment();
    buildings.forEach((building, index) => {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.className = "result-item";
      button.dataset.resultIndex = String(index);
      button.title = `Show ${building.name} on the map`;
      button.setAttribute("aria-label", `Show ${building.name}, ${building.city}, on the map`);

      const dot = document.createElement("span");
      dot.className = "result-dot";
      dot.setAttribute("aria-hidden", "true");

      const copy = document.createElement("span");
      copy.className = "result-copy";
      const name = document.createElement("span");
      name.className = "result-name";
      name.textContent = building.name;
      const location = document.createElement("span");
      location.className = "result-location";
      location.textContent = `${building.city} · ${building.country}`;
      copy.append(name, location);

      const year = document.createElement("span");
      year.className = "result-year";
      year.textContent = String(building.year);

      button.append(dot, copy, year);
      button.addEventListener("click", () => focusBuilding(index));
      button.addEventListener("mouseenter", () => setHighlight(index, true));
      button.addEventListener("mouseleave", () => setHighlight(index, false));
      button.addEventListener("focus", () => setHighlight(index, true));
      button.addEventListener("blur", () => setHighlight(index, false));
      item.append(button);
      fragment.append(item);
    });
    elements.results.append(fragment);
  }

  function focusBuilding(index) {
    const building = state.filtered[index];
    const marker = state.markers[index];
    if (!building || !marker) return;
    state.map.flyTo(building.coords, Math.max(state.map.getZoom(), 13), { duration: .65 });
    marker.openPopup();
  }

  function updateMapView(buildings) {
    if (!buildings.length) return;
    if (buildings.length === 1) {
      state.map.flyTo(buildings[0].coords, 13, { duration: .55 });
      return;
    }
    const bounds = L.latLngBounds(buildings.map((building) => building.coords));
    state.map.fitBounds(bounds.pad(.08), { padding: [28, 28], maxZoom: 8, animate: false });
  }

  function refresh({ updateView = true } = {}) {
    state.filtered = getFilteredData();
    renderMarkers(state.filtered);
    renderResults(state.filtered);
    if (elements.count) {
      elements.count.textContent = `${state.filtered.length} of ${data.length} buildings visible`;
    }
    if (updateView) updateMapView(state.filtered);
  }

  function resetFilters() {
    if (elements.search) elements.search.value = "";
    if (elements.continent) elements.continent.value = "";
    populateCountries();
    if (elements.country) elements.country.value = "";
    if (elements.condition) elements.condition.value = "";
    if (elements.type) elements.type.value = "";
    refresh();
    elements.search?.focus();
  }

  function addOpenStreetMapLayer(map) {
    const tileUrl = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
    const tileOptions = {
      maxZoom: 19,
      referrerPolicy: "strict-origin-when-cross-origin",
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    };

    if (window.location.protocol !== "file:") {
      return L.tileLayer(tileUrl, tileOptions).addTo(map);
    }

    // A file:// page has no web origin. Fetching the images first avoids the
    // "Access blocked" response that direct image requests can receive.
    const LocalFileTileLayer = L.TileLayer.extend({
      createTile(coords, done) {
        const tile = document.createElement("img");
        const controller = new AbortController();
        tile.alt = "";
        tile.setAttribute("role", "presentation");
        tile.referrerPolicy = "strict-origin-when-cross-origin";
        tile._tileAbortController = controller;

        fetch(this.getTileUrl(coords), {
          mode: "cors",
          cache: "default",
          headers: { "X-Requested-With": "MyBrutalistMap/1.0" },
          signal: controller.signal,
        })
          .then((response) => {
            if (!response.ok) throw new Error(`Map tile request failed (${response.status})`);
            return response.blob();
          })
          .then((blob) => {
            tile._tileObjectUrl = URL.createObjectURL(blob);
            tile.onload = () => done(null, tile);
            tile.onerror = () => done(new Error("Map tile image could not be displayed"), tile);
            tile.src = tile._tileObjectUrl;
          })
          .catch((error) => {
            if (error.name !== "AbortError") done(error, tile);
          });
        return tile;
      },
    });

    const layer = new LocalFileTileLayer(tileUrl, tileOptions);
    layer.on("tileunload", ({ tile }) => {
      tile._tileAbortController?.abort();
      if (tile._tileObjectUrl) URL.revokeObjectURL(tile._tileObjectUrl);
    });
    return layer.addTo(map);
  }

  function initialiseMap() {
    if (typeof window.L === "undefined") {
      throw new Error("The map library could not be loaded. Check your internet connection and reload the page.");
    }
    state.map = L.map("map", {
      scrollWheelZoom: true,
      worldCopyJump: true,
      zoomControl: true,
    }).setView([35, 10], 2);
    state.layerGroup = L.layerGroup().addTo(state.map);

    const tileLayer = addOpenStreetMapLayer(state.map);
    tileLayer.on("tileerror", () => {
      state.tileErrorCount += 1;
      if (state.tileErrorCount === 3) {
        showError("The buildings are loaded, but the background map could not be retrieved. Check your internet connection or open the site through the included local preview.");
      }
    });
    tileLayer.once("tileload", () => {
      if (state.tileErrorCount < 3) hideError();
    });

    requestAnimationFrame(() => state.map.invalidateSize());
    window.addEventListener("load", () => state.map.invalidateSize());
    window.addEventListener("resize", debounce(() => state.map.invalidateSize(), 120));
  }

  function initialiseMenu() {
    const menu = document.querySelector("[data-menu]");
    const toggle = menu?.querySelector(".menu-toggle");
    if (!menu || !toggle) return;

    const close = () => {
      menu.classList.remove("is-open");
      toggle.setAttribute("aria-expanded", "false");
    };
    const open = () => {
      menu.classList.add("is-open");
      toggle.setAttribute("aria-expanded", "true");
    };

    toggle.addEventListener("click", (event) => {
      event.stopPropagation();
      menu.classList.contains("is-open") ? close() : open();
    });
    document.addEventListener("click", (event) => {
      if (!menu.contains(event.target)) close();
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") close();
    });
  }

  function debounce(callback, delay) {
    let timer;
    return (...args) => {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => callback(...args), delay);
    };
  }

  function attachEvents() {
    elements.search?.addEventListener("input", debounce(() => refresh(), 120));
    elements.continent?.addEventListener("change", () => {
      populateCountries();
      refresh();
    });
    elements.country?.addEventListener("change", () => refresh());
    elements.condition?.addEventListener("change", () => refresh());
    elements.type?.addEventListener("change", () => refresh());
    elements.reset?.addEventListener("click", resetFilters);
  }

  function start() {
    initialiseMenu();
    if (!data.length) {
      showError("No building data was found. Run the update script to regenerate assets/data/buildings-data.js.");
      if (elements.count) elements.count.textContent = "0 buildings loaded";
      return;
    }

    try {
      populateFilters();
      initialiseMap();
      attachEvents();
      refresh();
    } catch (error) {
      console.error(error);
      showError(error instanceof Error ? error.message : "The map could not be initialised.");
      if (elements.count) elements.count.textContent = `${data.length} buildings loaded`;
    }
  }

  start();
})();
