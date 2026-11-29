function select(selector) {
  return document.querySelector(selector);
}
async function fetchSessionId() {
  const response = await fetch("/chat/initialize", { method: "POST" });
  if (!response.ok) throw new Error("Failed to initialize chat session");

  const { session_id: sessionId } = await response.json();
  if (!sessionId) throw new Error("Chat initialization returned no session_id");
  return sessionId;
}

function highlightNode(selector) {
  document.querySelectorAll(".node").forEach((node) => node.classList.remove("on"));
  if (selector) select(selector).classList.add("on");
}

function animateMessageTravel(linkNumber, label, isReturning) {
  const dot = select("#d" + linkNumber);
  const caption = select("#t" + linkNumber);
  dot.className = "dot" + (isReturning ? " back" : "");
  void dot.offsetWidth;
  dot.classList.add(isReturning ? "ret" : "go");
  caption.textContent = label;
  caption.classList.add("show");
  setTimeout(() => caption.classList.remove("show"), 2200);
}

function addMessage(role, text, note) {
  const message = document.createElement("div");
  message.className = "msg " + role;
  message.textContent = text;
  if (note) {
    const detail = document.createElement("small");
    detail.textContent = note;
    message.appendChild(detail);
  }
  select("#chat").appendChild(message);
  select("#chat").scrollTop = 1e9;
  return message;
}

function showOutboundRequest() {
  highlightNode("#n-browser");
  animateMessageTravel(1, "POST /chat", false);
  setTimeout(() => {
    highlightNode("#n-server");
    animateMessageTravel(2, "POST /v1/messages", false);
    setTimeout(() => highlightNode("#n-claude"), 900);
  }, 900);
}

async function sendChatMessage(text) {
  const sessionIdKey = "shopassist_session_id";
  let sessionId = sessionStorage.getItem(sessionIdKey);
  if (!sessionId) {
    sessionId = await fetchSessionId();
    sessionStorage.setItem(sessionIdKey, sessionId);
  }

  const response = await fetch("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, text }),
  });
  return response.json();
}

function showReply(chatResponse) {
  animateMessageTravel(2, "reply", true);
  setTimeout(() => {
    highlightNode("#n-server");
    animateMessageTravel(1, "JSON", true);
    setTimeout(() => {
      highlightNode("#n-browser");
      addMessage("assistant", chatResponse.reply, "input tokens: " + chatResponse.input_tokens);
    }, 900);
  }, 900);
}

select("#f").addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = select("#box").value.trim();
  if (!text) return;
  select("#box").value = "";
  addMessage("user", text);
  showOutboundRequest();
  const chatResponse = await sendChatMessage(text);
  showReply(chatResponse);
});
