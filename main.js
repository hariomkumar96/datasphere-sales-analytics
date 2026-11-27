// Shared helpers: password show/hide and strength meter (auth pages).
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".pw-toggle").forEach(btn => {
    btn.addEventListener("click", () => {
      const input = document.querySelector(btn.dataset.toggle);
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.textContent = show ? "Hide" : "Show";
    });
  });

  const pw = document.getElementById("pw1");
  const bar = document.getElementById("strength-bar");
  if (pw && bar) {
    pw.addEventListener("input", () => {
      const v = pw.value;
      let score = 0;
      if (v.length >= 8) score++;
      if (/[A-Z]/.test(v) && /[a-z]/.test(v)) score++;
      if (/\d/.test(v)) score++;
      if (/[^A-Za-z0-9]/.test(v)) score++;
      bar.style.width = (score / 4 * 100) + "%";
    });
  }
});
