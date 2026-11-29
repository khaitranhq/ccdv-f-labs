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

async function sendChatMessage(text, images, onEvent) {
  const sessionIdKey = "shopassist_session_id";
  let sessionId = sessionStorage.getItem(sessionIdKey);
  if (!sessionId) {
    sessionId = await fetchSessionId();
    sessionStorage.setItem(sessionIdKey, sessionId);
  }

  const response = await fetch("/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, text, images }),
  });
  if (!response.ok) throw new Error((await response.text()) || "Failed to send message");
  if (!response.body) throw new Error("Streaming is not supported by this browser");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let done = false;
  while (true) {
    const { value, done: ended } = await reader.read();
    buffer += decoder.decode(value || new Uint8Array(), { stream: !ended });
    const lines = buffer.split("\n");
    buffer = lines.pop();
    if (ended && buffer) lines.push(buffer);
    for (const line of lines) {
      if (!line) continue;
      const event = JSON.parse(line);
      if (event.type === "error") throw new Error(event.message);
      if (event.type === "done") done = true;
      onEvent(event);
    }
    if (ended) break;
  }
  if (!done) throw new Error("Reply stream ended unexpectedly");
}

const imageInput = select("#images");
const allowedTypes = ["image/jpeg", "image/png", "image/gif", "image/webp"];

function renderImages(container, sources) {
  container.replaceChildren();
  for (const source of sources) {
    const img = document.createElement("img");
    img.src = source;
    img.alt = "Attached image";
    container.appendChild(img);
  }
}

let previewUrls = [];
function clearPreview() {
  select("#preview").replaceChildren();
  previewUrls.forEach((url) => URL.revokeObjectURL(url));
  previewUrls = [];
}

imageInput.addEventListener("change", () => {
  clearPreview();
  previewUrls = Array.from(imageInput.files, (file) => URL.createObjectURL(file));
  renderImages(select("#preview"), previewUrls);
});

function readImage(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error("Could not read image"));
    reader.readAsDataURL(file);
  });
}

function showReply() {
  animateMessageTravel(2, "reply", true);
  setTimeout(() => {
    highlightNode("#n-server");
    animateMessageTravel(1, "stream", true);
    setTimeout(() => highlightNode("#n-browser"), 900);
  }, 900);
}

select("#f").addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = select("#box").value.trim();
  const files = Array.from(imageInput.files);
  if (!text && !files.length) return;
  const button = select("#f button");
  button.disabled = true;
  try {
    if (files.some((file) => !allowedTypes.includes(file.type) || file.size > 5 * 1024 * 1024)) {
      throw new Error("Use JPEG, PNG, GIF or WebP images no larger than 5 MB each.");
    }
    const sources = await Promise.all(files.map(readImage));
    const images = sources.map((source, index) => ({
      media_type: files[index].type,
      data: source.split(",", 2)[1],
    }));
    showOutboundRequest();
    select("#box").value = "";
    imageInput.value = "";
    clearPreview();
    const message = addMessage("user", text);
    const attachments = document.createElement("div");
    attachments.className = "attachments";
    renderImages(attachments, sources);
    message.appendChild(attachments);
    let replyMessage;
    await sendChatMessage(text, images, (event) => {
      if (!replyMessage) {
        showReply();
        replyMessage = addMessage("assistant", "");
      }
      if (event.type === "text") {
        replyMessage.textContent += event.text;
        select("#chat").scrollTop = 1e9;
      } else if (event.type === "done") {
        const detail = document.createElement("small");
        detail.textContent = "input tokens: " + event.input_tokens;
        replyMessage.appendChild(detail);
      }
    });
  } catch (error) {
    addMessage("assistant", error.message);
  } finally {
    button.disabled = false;
  }
});
