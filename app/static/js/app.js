"use strict";
document.addEventListener("DOMContentLoaded", () => {
  const toggle = document.querySelector(".mobile-menu-button");
  const menu = document.getElementById("primary-menu");
  if (toggle && menu) {
    toggle.addEventListener("click", () => {
      const expanded = toggle.getAttribute("aria-expanded") === "true";
      toggle.setAttribute("aria-expanded", String(!expanded));
      menu.classList.toggle("is-open", !expanded);
      toggle.setAttribute("aria-label", expanded ? "Open navigation" : "Close navigation");
    });
  }

  // Executive dashboard counters animate once when the KPI cards enter view.
  const counters = document.querySelectorAll(".count-up[data-count]");
  if (counters.length && "IntersectionObserver" in window) {
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        const el = entry.target;
        const target = Number(el.dataset.count || 0);
        const duration = 850;
        const start = performance.now();
        const tick = (now) => {
          const progress = Math.min((now - start) / duration, 1);
          const eased = 1 - Math.pow(1 - progress, 3);
          el.textContent = Math.round(target * eased).toLocaleString();
          if (progress < 1) requestAnimationFrame(tick);
        };
        requestAnimationFrame(tick);
        observer.unobserve(el);
      });
    }, { threshold: 0.35 });
    counters.forEach((el) => observer.observe(el));
  }

  // Subtle reveal effect; content remains visible if reduced motion is requested.
  if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches && "IntersectionObserver" in window) {
    const revealItems = document.querySelectorAll(".product-card,.category-tile,.admin-stat-card,.admin-action-card");
    revealItems.forEach((item) => item.classList.add("motion-ready"));
    const revealObserver = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("motion-visible");
          revealObserver.unobserve(entry.target);
        }
      });
    }, { threshold: 0.08 });
    revealItems.forEach((item) => revealObserver.observe(item));
  }
});
