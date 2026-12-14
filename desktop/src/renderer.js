const apiBase = window.damaruk.apiBase;
const conversations = document.querySelector("#conversations");
const messages = document.querySelector("#messages");
const composer = document.querySelector("#composer");
const promptInput = document.querySelector("#prompt");
const sendButton = document.querySelector("#send");
const errorBox = document.querySelector("#error");
const statusText = document.querySelector("#status");
const statusDot = document.querySelector("#status-dot");

let activeConversation = null;

async function api(path, options = {}) {
  const response = await fetch(`${apiBase}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...options.headers },
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body.detail || `Request failed (${response.status})`);
  return body;
}

function appendMessage(role, content) {
  document.querySelector(".welcome")?.remove();
  const item = document.createElement("article");
  item.className = `message ${role}`;
  item.textContent = content;
  messages.appendChild(item);
  messages.scrollTop = messages.scrollHeight;
}

function showError(error) {
  errorBox.textContent = error instanceof Error ? error.message : String(error);
}

async function loadConversations() {
  const list = await api("/api/v1/conversations");
  conversations.replaceChildren();
  for (const conversation of list) {
    const button = document.createElement("button");
    button.className = `conversation${conversation.id === activeConversation ? " active" : ""}`;
    button.type = "button";
    button.textContent = conversation.title;
    button.addEventListener("click", () => openConversation(conversation.id));
    conversations.appendChild(button);
  }
}

async function openConversation(id) {
  const conversation = await api(`/api/v1/conversations/${id}`);
  activeConversation = id;
  messages.replaceChildren();
  for (const message of conversation.messages) {
    appendMessage(message.role, message.content);
  }
  await loadConversations();
}

async function healthCheck() {
  try {
    await api("/health");
    statusText.textContent = "API ready";
    statusDot.classList.add("online");
  } catch {
    statusText.textContent = "Start the backend";
    statusDot.classList.remove("online");
  }
}

composer.addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = promptInput.value.trim();
  if (!text) return;
  errorBox.textContent = "";
  appendMessage("user", text);
  promptInput.value = "";
  sendButton.disabled = true;
  try {
    const result = await api("/api/v1/chat", {
      method: "POST",
      body: JSON.stringify({ message: text, conversation_id: activeConversation }),
    });
    activeConversation = result.conversation_id;
    appendMessage(result.message.role, result.message.content);
    await loadConversations();
  } catch (error) {
    showError(error);
  } finally {
    sendButton.disabled = false;
    promptInput.focus();
  }
});

promptInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    composer.requestSubmit();
  }
});

document.querySelector("#new-chat").addEventListener("click", () => {
  activeConversation = null;
  messages.innerHTML = "";
  appendMessage("assistant", "New conversation started. What would you like to solve?");
  loadConversations().catch(showError);
});

healthCheck();
loadConversations().catch(showError);
setInterval(healthCheck, 15000);
