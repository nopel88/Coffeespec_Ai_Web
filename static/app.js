const menuToggle = document.getElementById("menuToggle");
const sidebar = document.getElementById("sidebar");
if (menuToggle && sidebar) {
  menuToggle.addEventListener("click", () => sidebar.classList.toggle("open"));
  document.addEventListener("click", (event) => {
    if (window.innerWidth <= 760 && sidebar.classList.contains("open") &&
        !sidebar.contains(event.target) && !menuToggle.contains(event.target)) {
      sidebar.classList.remove("open");
    }
  });
}

const input = document.getElementById("imageInput");
const preview = document.getElementById("preview");
const dropzone = document.getElementById("dropzone");
if (input && preview) {
  input.addEventListener("change", () => {
    const file = input.files && input.files[0];
    if (!file) return;
    if (file.size > 10 * 1024 * 1024) {
      alert("Ukuran gambar maksimal 10 MB.");
      input.value = "";
      preview.hidden = true;
      return;
    }
    preview.src = URL.createObjectURL(file);
    preview.hidden = false;
    const title = dropzone.querySelector("h3");
    if (title) title.textContent = file.name;
    const subtitle = dropzone.querySelector("p");
    if (subtitle) subtitle.textContent = "Foto siap dianalisis";
  });
  if (dropzone) {
    ["dragenter", "dragover"].forEach(name => dropzone.addEventListener(name, e => {
      e.preventDefault(); dropzone.classList.add("dragover");
    }));
    ["dragleave", "drop"].forEach(name => dropzone.addEventListener(name, e => {
      e.preventDefault(); dropzone.classList.remove("dragover");
    }));
    dropzone.addEventListener("drop", e => {
      const files = e.dataTransfer.files;
      if (files.length) {
        input.files = files;
        input.dispatchEvent(new Event("change"));
      }
    });
  }
}
const confidence = document.getElementById("confidence");
const confidenceValue = document.getElementById("confidenceValue");
if (confidence && confidenceValue) {
  confidence.addEventListener("input", () => confidenceValue.value = `${confidence.value}%`);
}
const scanForm = document.querySelector(".scan-panel");
const submitScan = document.getElementById("submitScan");
if (scanForm && submitScan) {
  scanForm.addEventListener("submit", () => {
    submitScan.disabled = true;
    submitScan.textContent = "Sedang menganalisis...";
  });
}