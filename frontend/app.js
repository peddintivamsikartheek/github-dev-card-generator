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
  button.innerHTML = "Creating your card <span>…</span>";
  result.classList.add("hidden");
  showStatus("Fetching GitHub profile and creating your developer card…");

  try {
    const response = await fetch("/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username })
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail || "Something went wrong.");

    currentCardUrl = `${window.location.origin}${payload.card_url}`;
    preview.src = `${payload.card_url}?t=${Date.now()}`;
    openCard.href = payload.card_url;
    githubLink.href = payload.github_url;
    document.querySelector("#result-title").textContent = `${payload.profile.name}'s card is ready.`;
    result.classList.remove("hidden");
    showStatus("Your card has been generated successfully.");
    result.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    showStatus(error.message || "Unable to generate card. Please try again.", "error");
  } finally {
    button.disabled = false;
    button.innerHTML = 'Generate card <span>↗</span>';
  }
});

copyButton.addEventListener("click", async () => {
  if (!currentCardUrl) return;
  try {
    await navigator.clipboard.writeText(currentCardUrl);
    copyButton.textContent = "Copied!";
    setTimeout(() => { copyButton.textContent = "Copy card link"; }, 1800);
  } catch {
    showStatus("Clipboard access was blocked. Copy the card URL from the address bar.", "error");
  }
});
