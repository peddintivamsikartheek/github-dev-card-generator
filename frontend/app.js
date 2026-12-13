
const API_BASE = "https://github-dev-card-generator-8fx0.onrender.com";

const form = document.querySelector("#generate-form");
const usernameInput = document.querySelector("#username");
const button = document.querySelector("#generate-button");
const statusBox = document.querySelector("#status");
const result = document.querySelector("#result");
const preview = document.querySelector("#card-preview");
const openCard = document.querySelector("#open-card");
const githubLink = document.querySelector("#github-link");
const copyButton = document.querySelector("#copy-link");

let currentCardUrl = "";

function showStatus(message, type = "") {
  statusBox.textContent = message;
  statusBox.className = `status ${type}`;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const username = usernameInput.value.trim();
  if (!username) return;

  button.disabled = true;
  button.textContent = "Creating your card...";
  result.classList.add("hidden");
  showStatus("Fetching GitHub profile and creating your developer card...");

  try {
    const response = await fetch(`${API_BASE}/generate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username })
    });

    const payload = await response.json();

    if (!response.ok) {
      throw new Error(payload.detail || "Something went wrong.");
    }

    const cardUrl = `${API_BASE}/card/${encodeURIComponent(username)}`;

    currentCardUrl = cardUrl;
    preview.src = `${cardUrl}?t=${Date.now()}`;
    openCard.href = cardUrl;
    githubLink.href = `https://github.com/${encodeURIComponent(username)}`;

    document.querySelector("#result-title").textContent =
      `${username}'s card is ready.`;

    result.classList.remove("hidden");
    showStatus("Your card has been generated successfully.");
    result.scrollIntoView({ behavior: "smooth", block: "start" });

  } catch (error) {
    showStatus(error.message || "Unable to generate card. Please try again.", "error");
  } finally {
    button.disabled = false;
    button.textContent = "Generate card";
  }
});

copyButton.addEventListener("click", async () => {
  if (!currentCardUrl) return;

  try {
    await navigator.clipboard.writeText(currentCardUrl);
    copyButton.textContent = "Copied!";

    setTimeout(() => {
      copyButton.textContent = "Copy card link";
    }, 1800);

  } catch {
    showStatus(
      "Clipboard access was blocked. Copy the card URL from the address bar.",
      "error"
    );
  }
});
