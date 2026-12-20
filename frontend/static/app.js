const state = {
  interviewId: null,
  question: null,
  mode: null,
  questionCount: 8,
  submitting: false,
  videoSyncTimer: null,
  hostedAgentId: null,
  modeSelectionInProgress: false,
};
const screens = [...document.querySelectorAll(".screen")];
const modeCards = [...document.querySelectorAll(".mode-card")];
const $ = (selector) => document.querySelector(selector);
function showScreen(id) {
  screens.forEach((screen) => screen.classList.toggle("active", screen.id === id));
}
let toastTimer;
function toast(message) {
  const element = $("#toast");
  element.textContent = message;
  element.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => element.classList.remove("show"), 3800);
}
async function api(url, options = {}) {
  const response = await fetch(url, options);
  const body = response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) throw new Error(body?.detail || "Something went wrong. Please try again.");
  return body;
}
function setBusy(form, busy) {
  form.classList.toggle("loading", busy);
  form.querySelectorAll("button").forEach((button) => { button.disabled = busy; });
}
function escapeHtml(value = "") {
  return String(value).replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[char]));
}
$("#start-button").addEventListener("click", () => showScreen("details"));
$("#sign-out-button").addEventListener("click", async () => {
  try {
    await api("/api/auth/logout", { method: "POST" });
    window.location.assign("/");
  } catch (error) { toast(error.message); }
});
$("#details-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  setBusy(form, true);
  try {
    const data = Object.fromEntries(new FormData(form));
    const created = await api("/api/interviews", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
    state.interviewId = created.interview_id;
    showScreen("resume");
  } catch (error) { toast(error.message); }
  finally { setBusy(form, false); }
});
$("#resume-file").addEventListener("change", (event) => {
  const file = event.target.files[0];
  const target = $("#selected-file");
  if (!file) { target.hidden = true; return; }
  target.textContent = `${file.name} · ${(file.size / 1024 / 1024).toFixed(2)} MB`;
  target.hidden = false;
});
$("#resume-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget, file = $("#resume-file").files[0];
  if (!file) return toast("Choose a PDF resume to continue.");
  if (file.type !== "application/pdf" && !file.name.toLowerCase().endsWith(".pdf")) return toast("Please choose a PDF file.");
  if (file.size > 5 * 1024 * 1024) return toast("That PDF is over the 5 MB limit.");
  setBusy(form, true);
  const button = form.querySelector("button");
  const original = button.innerHTML;
  button.textContent = "Reading your resume…";
  try {
    const data = await api(`/api/interviews/${state.interviewId}/resume`, { method: "POST", body: new FormData(form) });
    renderSummary(data.resume_summary);
    showScreen("summary");
  } catch (error) { toast(error.message); }
  finally { button.innerHTML = original; setBusy(form, false); }
});
function renderSummary(summary) {
  const skills = summary.skills || [], projects = summary.projects || [], experience = summary.experience || [];
  $("#summary-content").innerHTML = `
    <h3>A quick introduction</h3><p>${escapeHtml(summary.candidate_summary || "No summary was available.")}</p>
    <div class="summary-section"><h4>Skills mentioned</h4><div class="chips">${skills.length ? skills.map((skill) => `<span class="chip">${escapeHtml(skill)}</span>`).join("") : "<span class='privacy-consent'>No specific skills were identified.</span>"}</div></div>
    ${projects.length ? `<div class="summary-section"><h4>Projects</h4><ul class="summary-list">${projects.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul></div>` : ""}
    ${experience.length ? `<div class="summary-section"><h4>Experience</h4><ul class="summary-list">${experience.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul></div>` : ""}`;
}
$("#summary-continue").addEventListener("click", () => showScreen("mode"));
modeCards.forEach((button) => button.addEventListener("click", async () => {
  if (state.modeSelectionInProgress) return;
  const mode = button.dataset.mode;
  if (mode === "video") {
    if (!window.confirm("Video practice sends your name, role, prepared interview questions, and spoken answers to Beyond Presence and its configured AI provider. The provider hosts the call and transcript; this app does not record video. Free hosted sessions are limited to 3 minutes. Continue?")) return;
  }
  state.modeSelectionInProgress = true;
  modeCards.forEach((card) => { card.disabled = true; });
  button.classList.add("loading");
  try {
    await api(`/api/interviews/${state.interviewId}/mode`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ mode }) });
    const started = await api(`/api/interviews/${state.interviewId}/start`, { method: "POST" });
    state.questionCount = started.question.total_questions;
    state.question = started.question;
    state.mode = mode;
    if (mode === "video") {
      await startVideoInterview();
      return;
    }
    $("#chat-history").innerHTML = "";
    addBubble("interviewer", `Welcome, ${$("#candidate-name").value.trim()}! I’ll ask one question at a time for your ${$("#target-role").value.trim()} practice. Take your time—let’s begin.`);
    renderQuestion(state.question);
    showScreen("interview");
  } catch (error) { toast(error.message); }
  finally {
    button.classList.remove("loading");
    modeCards.forEach((card) => { card.disabled = false; });
    state.modeSelectionInProgress = false;
  }
}));
function setVideoStatus(message, stateName = "") {
  const status = $("#video-status");
  status.className = `video-live-status ${stateName}`;
  status.querySelector("span").textContent = message;
}
function setVideoError(message) {
  $("#video-error").textContent = message;
  $("#video-error").hidden = false;
  $("#video-to-text").hidden = false;
  $("#retry-video").hidden = false;
  setVideoStatus("Connection needs attention", "error");
}
function clearVideoError() {
  $("#video-error").hidden = true;
  $("#retry-video").hidden = true;
}
async function startVideoInterview() {
  showScreen("video-interview");
  clearVideoError();
  setVideoStatus("Preparing your hosted interview");
  $("#hosted-video-placeholder").hidden = false;
  $("#hosted-video-frame").hidden = true;
  try {
    const hosted = await api(`/api/interviews/${state.interviewId}/hosted-video-session`, { method: "POST" });
    state.hostedAgentId = hosted.agent_id;
    $("#hosted-video-frame").src = hosted.hosted_url;
    $("#hosted-video-frame").hidden = false;
    $("#hosted-video-placeholder").hidden = true;
    $("#video-progress-label").textContent = "Join the call below. End it in the player, then choose Finish interview for your report.";
    setVideoStatus("Hosted interviewer ready", "connected");
    stopVideoSync();
    state.videoSyncTimer = setInterval(syncVideoProgress, 10000);
    await syncVideoProgress();
  } catch (error) {
    setVideoError(error.message);
  }
}
async function syncVideoProgress() {
  if (!state.interviewId || state.mode !== "video") return;
  try {
    const result = await api(`/api/interviews/${state.interviewId}/hosted-video-session/sync`, { method: "POST" });
    if (!result.conversation_found) {
      $("#video-progress-label").textContent = "Waiting for you to join the hosted call…";
      return;
    }
    const count = Math.min(result.saved_user_messages, state.questionCount);
    $("#video-progress-label").textContent = `${count} of ${state.questionCount} spoken answers transcribed`;
    $("#video-progress-bar").style.width = `${Math.max(4, count / state.questionCount * 100)}%`;
  } catch (error) {
    $("#video-progress-label").textContent = error.message;
  }
}
function stopVideoSync() {
  if (state.videoSyncTimer) clearInterval(state.videoSyncTimer);
  state.videoSyncTimer = null;
}
async function stopHostedVideo() {
  stopVideoSync();
  state.hostedAgentId = null;
  $("#hosted-video-frame").src = "about:blank";
  $("#hosted-video-frame").hidden = true;
  $("#hosted-video-placeholder").hidden = false;
}
$("#retry-video").addEventListener("click", async () => {
  $("#retry-video").disabled = true;
  try {
    if (state.hostedAgentId) {
      $("#hosted-video-frame").src = `https://bey.chat/${state.hostedAgentId}`;
      clearVideoError();
      setVideoStatus("Hosted interviewer ready", "connected");
    } else {
      await startVideoInterview();
    }
  } catch (error) { setVideoError(error.message); }
  finally { $("#retry-video").disabled = false; }
});
$("#video-to-text").addEventListener("click", async () => {
  const button = $("#video-to-text");
  button.disabled = true;
  try {
    await stopHostedVideo();
    await api(`/api/interviews/${state.interviewId}/mode`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode: "text" }),
    });
    state.mode = "text";
    const current = await api(`/api/interviews/${state.interviewId}/question`);
    $("#chat-history").innerHTML = "";
    addBubble("interviewer", "We’ll continue in text mode. Your saved spoken answers are kept.");
    renderQuestion(current.question);
    showScreen("interview");
  } catch (error) {
    setVideoError(error.message);
  } finally { button.disabled = false; }
});
function addBubble(kind, text) {
  const bubble = document.createElement("div");
  bubble.className = `bubble ${kind === "user" ? "user" : ""}`;
  bubble.textContent = text;
  $("#chat-history").appendChild(bubble);
  bubble.scrollIntoView({ behavior: "smooth", block: "nearest" });
}
function renderQuestion(question) {
  state.question = question;
  if (!question) {
    $("#answer-form").hidden = true;
    $("#progress-label").textContent = "ALL QUESTIONS COMPLETE";
    $("#progress-bar").style.width = "100%";
    addBubble("interviewer", "That’s all the questions I have. When you’re ready, finish the interview and I’ll prepare your feedback.");
    $("#end-interview").textContent = "View my feedback";
    return;
  }
  $("#answer-form").hidden = false;
  const num = question.sequence_number;
  $("#progress-label").textContent = `QUESTION ${num} OF ${question.total_questions}`;
  $("#progress-bar").style.width = `${Math.max(8, (num - 1) / question.total_questions * 100)}%`;
  addBubble("interviewer", question.question_text);
  $("#answer-input").value = "";
  $("#answer-input").focus({ preventScroll: true });
}
$("#answer-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (state.submitting || !state.question) return;
  const form = event.currentTarget, answer = $("#answer-input").value.trim();
  if (!answer) return toast("Share a response before sending.");
  state.submitting = true; setBusy(form, true);
  addBubble("user", answer);
  try {
    const result = await api(`/api/interviews/${state.interviewId}/answer`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question_id: state.question.question_id, answer_text: answer, is_follow_up: state.question.is_follow_up === true })
    });
    renderQuestion(result.follow_up || result.next_question);
  } catch (error) { toast(error.message); }
  finally { state.submitting = false; setBusy(form, false); }
});
async function finishInterview() {
  if (!window.confirm("Finish this practice now? Your submitted answers will be evaluated.")) return;
  const buttons = [$("#end-interview"), $("#finish-video")].filter(Boolean);
  buttons.forEach((button) => { button.disabled = true; });
  try {
    const result = await api(`/api/interviews/${state.interviewId}/complete`, { method: "POST" });
    if (state.mode === "video") await stopHostedVideo();
    renderResults(result);
    showScreen("results");
  } catch (error) { toast(error.message); }
  finally { buttons.forEach((button) => { button.disabled = false; }); }
}
$("#end-interview").addEventListener("click", finishInterview);
$("#finish-video").addEventListener("click", finishInterview);
function renderResults(result) {
  const scoreLabels = { technical: "Technical / role knowledge", relevance: "Relevance & completeness", communication: "Communication & clarity", problem_solving: "Problem-solving & reasoning", resume_explanation: "Resume / project explanation" };
  const scores = Object.entries(result.scores);
  const list = (items) => items.map((item) => `<li>${escapeHtml(item)}</li>`).join("");
  $("#results-content").innerHTML = `
    <h2 class="results-title">Look how far you’ve come.</h2>
    <p class="results-subtitle">${escapeHtml(result.candidate_name)} · ${escapeHtml(result.target_role)} · ${new Date(result.interview_date).toLocaleDateString()}</p>
    <div class="score-card"><div class="score-circle" style="--score:${result.overall_score}%"><b>${result.overall_score}</b><small>OUT OF 100</small></div><div class="score-copy"><b>${escapeHtml(result.score_interpretation)}</b><p>${escapeHtml(result.final_summary)}</p></div></div>
    <div class="scores-grid">${scores.map(([key, value]) => `<div class="score-row"><div class="score-row-head"><b>${scoreLabels[key]}</b><span>${value}/100</span></div><div class="mini-track"><i style="width:${value}%"></i></div><p class="category-note">${escapeHtml(result.category_feedback[`${key}_score`])}</p></div>`).join("")}</div>
    <div class="feedback-grid"><div class="feedback-card"><h3>What you did well</h3><ul>${list(result.strengths)}</ul></div><div class="feedback-card"><h3>Room to grow</h3><ul>${list(result.improvements)}</ul></div></div>
    <div class="question-feedback"><h3>Question-by-question notes</h3>${result.question_feedback.map((item, index) => `<div class="feedback-item"><b>${index + 1}. ${escapeHtml(item.question)}</b><p>${escapeHtml(item.feedback)}</p><span>${item.score}/100 ${item.answer === "[Unanswered]" ? "· Unanswered" : ""}</span></div>`).join("")}</div>
    ${result.practice_topics.length ? `<div class="practice-card"><h3>Good topics to explore next</h3><div class="chips">${result.practice_topics.map((item) => `<span class="chip">${escapeHtml(item)}</span>`).join("")}</div></div>` : ""}
    <p class="disclaimer">${escapeHtml(result.disclaimer)} · Rubric ${escapeHtml(result.rubric_version)}</p>`;
}
$("#start-again").addEventListener("click", async () => {
  await stopHostedVideo();
  state.interviewId = null; state.question = null; state.mode = null;
  $("#video-progress-bar").style.width = "0";
  $("#video-progress-label").textContent = "Getting your interview ready";
  $("#details-form").reset(); $("#resume-form").reset(); $("#selected-file").hidden = true;
  showScreen("welcome");
});
$("#delete-session").addEventListener("click", async () => {
  if (!window.confirm("Permanently delete this interview, resume text, answers, and report?")) return;
  const button = $("#delete-session");
  button.disabled = true;
  try {
    await api(`/api/interviews/${state.interviewId}`, { method: "DELETE" });
    await stopHostedVideo();
    state.interviewId = null; state.question = null; state.mode = null;
    $("#details-form").reset(); $("#resume-form").reset(); $("#selected-file").hidden = true;
    showScreen("welcome");
    toast("Your session data has been deleted.");
  } catch (error) {
    toast(error.message);
  } finally { button.disabled = false; }
});
