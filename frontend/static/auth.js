async function submitJson(url, payload) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    throw new Error(Array.isArray(detail) ? detail.map((item) => item.msg).join(" ") : detail || "Something went wrong. Please try again.");
  }
  return data;
}

function showAuthError(message) {
  const error = document.querySelector("#form-error");
  if (error) {
    error.textContent = message;
    error.hidden = false;
    return;
  }
  const notice = document.querySelector(".auth-message");
  if (notice) {
    notice.textContent = message;
    notice.classList.add("visible");
    window.setTimeout(() => notice.classList.remove("visible"), 4000);
  }
}

document.querySelector("#login-form")?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const button = form.querySelector("button[type=submit]");
  button.disabled = true;
  try {
    await submitJson("/api/auth/login", Object.fromEntries(new FormData(form)));
    const destination = form.dataset.next;
    window.location.assign(destination && destination.startsWith("/") && !destination.startsWith("//") && !destination.includes("\\") ? destination : "/practice");
  } catch (error) {
    showAuthError(error.message);
  } finally {
    button.disabled = false;
  }
});

document.querySelector("#signup-form")?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const values = Object.fromEntries(new FormData(form));
  if (values.password !== values.confirm_password) {
    showAuthError("Those passwords don’t match.");
    return;
  }
  delete values.confirm_password;
  const button = form.querySelector("button[type=submit]");
  button.disabled = true;
  try {
    await submitJson("/api/auth/signup", values);
    window.location.assign("/practice");
  } catch (error) {
    showAuthError(error.message);
  } finally {
    button.disabled = false;
  }
});

document.querySelectorAll("[data-demo]").forEach((button) => {
  button.addEventListener("click", async () => {
    button.disabled = true;
    try {
      await submitJson("/api/auth/demo", {});
      window.location.assign("/practice");
    } catch (error) {
      showAuthError(error.message);
      button.disabled = false;
    }
  });
});
