"use strict";
(() => {
  const form = document.getElementById("catalogue-filter");
  const grid = document.getElementById("catalogue-products");
  if (!form || !grid) return;

  const search = document.getElementById("catalogue-search");
  const category = document.getElementById("catalogue-category");
  const count = document.getElementById("catalogue-count");
  let debounceTimer;
  let activeController;

  const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[char]);

  function card(product) {
    const image = product.image
      ? `<img src="${escapeHtml(product.image)}" alt="${escapeHtml(product.alt)}" loading="lazy">`
      : `<div class="product-image-placeholder"><span>AutoLuxe</span></div>`;
    const price = product.price_visible
      ? `KES ${Number(product.price).toLocaleString("en-KE")}`
      : "Price on enquiry";
    return `<article class="product-card">
      <a href="/product/${encodeURIComponent(product.slug)}" class="product-image-wrap">${image}${product.featured ? '<span class="product-ribbon">Featured</span>' : ""}</a>
      <div class="product-card-body"><p class="eyebrow">${escapeHtml(product.category)}</p>
      <h3><a href="/product/${encodeURIComponent(product.slug)}">${escapeHtml(product.name)}</a></h3>
      <p class="product-description">${escapeHtml(product.description)}</p>
      <div class="product-card-bottom"><strong>${price}</strong><a href="/product/${encodeURIComponent(product.slug)}">View details ↗</a></div></div></article>`;
  }

  async function refresh() {
    if (activeController) activeController.abort();
    activeController = new AbortController();
    const params = new URLSearchParams();
    if (search.value.trim()) params.set("q", search.value.trim());
    if (category.value) params.set("category", category.value);
    grid.setAttribute("aria-busy", "true");
    try {
      const response = await fetch(`/catalogue/search?${params.toString()}`, {
        headers: { "Accept": "application/json", "X-Requested-With": "XMLHttpRequest" },
        signal: activeController.signal,
        credentials: "same-origin"
      });
      if (!response.ok) throw new Error("Catalogue request failed");
      const data = await response.json();
      grid.innerHTML = data.products.length
        ? data.products.map(card).join("")
        : '<div class="empty-state"><h2>No products found</h2><p>Try another search or contact our team for assistance.</p></div>';
      count.textContent = `${data.count} product${data.count === 1 ? "" : "s"}`;
      const url = new URL(window.location.href);
      params.has("q") ? url.searchParams.set("q", params.get("q")) : url.searchParams.delete("q");
      params.has("category") ? url.searchParams.set("category", params.get("category")) : url.searchParams.delete("category");
      window.history.replaceState({}, "", url);
    } catch (error) {
      if (error.name !== "AbortError") form.submit();
    } finally {
      grid.removeAttribute("aria-busy");
    }
  }

  search.addEventListener("input", () => {
    window.clearTimeout(debounceTimer);
    debounceTimer = window.setTimeout(refresh, 280);
  });
  category.addEventListener("change", refresh);
  form.addEventListener("submit", (event) => { event.preventDefault(); refresh(); });
})();
