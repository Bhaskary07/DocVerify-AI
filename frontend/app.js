const API_BASE = "http://localhost:8000";
let currentUser = null;
let selectedDocId = null;

function updateAuthUI() {
  document.getElementById("auth-section").classList.add("hidden");
  document.getElementById("applicant-section").classList.add("hidden");
  document.getElementById("reviewer-section").classList.add("hidden");
  document.getElementById("admin-section").classList.add("hidden");

  if (!currentUser) {
    document.getElementById("auth-section").classList.remove("hidden");
    return;
  }
  if (currentUser.role === "Reviewer") {
    document.getElementById("reviewer-section").classList.remove("hidden");
    document.getElementById("reviewer-bar").innerText = `Reviewer: ${currentUser.email}`;
    loadReviewerQueue();
  } else if (currentUser.role === "Admin") {
    document.getElementById("admin-section").classList.remove("hidden");
    document.getElementById("admin-bar").innerText = `Admin: ${currentUser.email}`;
    loadAdminUsers();
  } else {
    document.getElementById("applicant-section").classList.remove("hidden");
    document.getElementById("applicant-bar").innerText = `Applicant: ${currentUser.email}`;
    loadApplicantDocs();
  }
}

async function login() {
  const email = document.getElementById("email").value.trim();
  const password = document.getElementById("password").value;
  const res = await fetch(`${API_BASE}/api/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password })
  });
  const data = await res.json();
  if (!res.ok) {
    document.getElementById("auth-msg").innerText = data.detail || "Login failed.";
    return;
  }
  currentUser = data;
  updateAuthUI();
}

async function register() {
  const email = document.getElementById("email").value.trim();
  const password = document.getElementById("password").value;
  const role = document.getElementById("role").value;
  const res = await fetch(`${API_BASE}/api/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password, role })
  });
  const data = await res.json();
  if (!res.ok) {
    document.getElementById("auth-msg").innerText = data.detail || "Registration failed.";
    return;
  }
  currentUser = { email: data.email, role: data.role };
  updateAuthUI();
}

function logout() {
  currentUser = null;
  selectedDocId = null;
  updateAuthUI();
}

async function uploadDocument() {
  const fileInput = document.getElementById("file-input");
  const docType = document.getElementById("doc-type").value;
  const msgEl = document.getElementById("upload-msg");
  if (!fileInput.files.length) return;

  const formData = new FormData();
  formData.append("applicant_email", currentUser.email);
  formData.append("doc_type", docType);
  formData.append("file", fileInput.files[0]);

  const res = await fetch(`${API_BASE}/api/documents/upload`, {
    method: "POST",
    body: formData
  });
  const data = await res.json();
  if (!res.ok) {
    msgEl.innerText = `Error: ${data.detail}`;
    return;
  }
  const pct = Math.round((data.confidence || 0) * 100);
  msgEl.innerText = `Uploaded — Legibility: ${data.legibility} (${pct}% confidence)`;
  loadApplicantDocs();
}

async function loadApplicantDocs() {
  const res = await fetch(`${API_BASE}/api/documents?applicant_email=${encodeURIComponent(currentUser.email)}`);
  const docs = await res.json();
  document.getElementById("applicant-docs").innerHTML = docs.map(d => {
    const f = d.extracted_fields || {};
    return `<div class="doc-item">
      <div><strong>${d.doc_type}</strong> — ${d.filename} (${d.status})<br/>
      <small>Legibility: ${d.legibility} | Name: ${f.candidate_name || "-"} | Note: ${d.reviewer_note || "None"}</small></div>
    </div>`;
  }).join("") || "<p>No documents yet.</p>";
}

async function loadReviewerQueue() {
  const res = await fetch(`${API_BASE}/api/documents`);
  const docs = await res.json();
  document.getElementById("reviewer-queue").innerHTML = docs.map(d => {
    const encoded = encodeURIComponent(JSON.stringify(d));
    return `<div class="doc-item">
      <div><strong>[${d.id}] ${d.doc_type}</strong> — ${d.applicant_email} (${d.status})</div>
      <button onclick="openWorkspace('${encoded}')">Open Split-Screen</button>
    </div>`;
  }).join("") || "<p>No documents in queue.</p>";
}

function openWorkspace(encoded) {
  const doc = JSON.parse(decodeURIComponent(encoded));
  selectedDocId = doc.id;
  document.getElementById("split-workspace").classList.remove("hidden");
  document.getElementById("doc-preview").src = `${API_BASE}${doc.file_url}`;
  const pct = Math.round((doc.confidence || 0) * 100);
  document.getElementById("legibility-banner").innerText = `${doc.legibility} (${pct}%)`;
  document.getElementById("edit-name").value = doc.extracted_fields.candidate_name || "";
  document.getElementById("edit-docnum").value = doc.extracted_fields.document_number || "";
  document.getElementById("edit-note").value = doc.reviewer_note || "";
}

async function submitReview(status) {
  if (!selectedDocId) return;
  await fetch(`${API_BASE}/api/documents/${selectedDocId}/review`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      status,
      edited_name: document.getElementById("edit-name").value,
      edited_doc_number: document.getElementById("edit-docnum").value,
      reviewer_note: document.getElementById("edit-note").value
    })
  });
  loadReviewerQueue();
}

async function loadAdminUsers() {
  const res = await fetch(`${API_BASE}/api/admin/users`);
  const users = await res.json();
  document.getElementById("admin-users").innerHTML = users.map(u => `
    <tr>
      <td>${u.email}</td>
      <td>${u.role}</td>
      <td>
        <button onclick="changeRole('${u.email}', 'Reviewer')">Make Reviewer</button>
        <button onclick="changeRole('${u.email}', 'Applicant')">Make Applicant</button>
      </td>
    </tr>
  `).join("");
}

async function changeRole(email, role) {
  await fetch(`${API_BASE}/api/admin/users/${encodeURIComponent(email)}/role`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ role })
  });
  loadAdminUsers();
}


async function runAIVerification() {
  const resultEl = document.getElementById("ai-verify-result");
  const textVal = document.getElementById("ai-verify-text").value || "";
  const fileInput = document.getElementById("ai-verify-file");
  const fileObj = fileInput && fileInput.files ? fileInput.files[0] : null;

  if (resultEl) {
    resultEl.innerHTML = "<p>Running grounded verification...</p>";
  }

  const formData = new FormData();
  formData.append("text", textVal);
  if (fileObj) {
    formData.append("file", fileObj);
  }

  try {
    const res = await fetch(`${API_BASE}/api/ai/verify`, {
      method: "POST",
      body: formData
    });
    const data = await res.json();
    if (!res.ok) {
      if (resultEl) {
        resultEl.innerHTML = `<p>Verification error: ${data.detail || res.status}</p>`;
      }
      return;
    }

    const sources = Array.isArray(data.sources) && data.sources.length
      ? `<ul>${data.sources.map(s => `<li>${s}</li>`).join("")}</ul>`
      : "<p>No knowledge base sources cited.</p>";

    if (resultEl) {
      resultEl.innerHTML = `
        <p><strong>Status:</strong> ${data.status} (Confidence: ${data.confidence})</p>
        <p><strong>Explanation:</strong> ${data.explanation}</p>
        <p><strong>Cited Sources:</strong></p>
        ${sources}
      `;
    }
  } catch (err) {
    if (resultEl) {
      resultEl.innerHTML = `<p>Request failed: ${err.message}</p>`;
    }
  }
}


(function attachAdvancedWorkflowHandlers() {
  const baseUrl = typeof API_BASE !== "undefined" ? API_BASE : "http://localhost:8000";
  const outEl = () => document.getElementById("advanced-workflow-output");

  const triageBtn = document.getElementById("btn-load-triage");
  if (triageBtn) {
    triageBtn.addEventListener("click", async () => {
      const risk = document.getElementById("triage-risk-filter")?.value || "all";
      const q = risk !== "all" ? `?risk_level=${encodeURIComponent(risk)}` : "";
      const res = await fetch(`${baseUrl}/api/triage/queue${q}`);
      const data = await res.json();
      if (outEl()) outEl().textContent = JSON.stringify(data, null, 2);
    });
  }

  const tamperBtn = document.getElementById("btn-run-tamper");
  if (tamperBtn) {
    tamperBtn.addEventListener("click", async () => {
      const docId = typeof selectedDocId !== "undefined" && selectedDocId ? selectedDocId : "sample-doc";
      const text = document.getElementById("ai-verify-text")?.value || "";
      const docType = document.getElementById("doc-type")?.value || "Document";
      const params = new URLSearchParams({ extracted_text: text, doc_type: docType });
      const res = await fetch(`${baseUrl}/api/documents/${encodeURIComponent(docId)}/tamper-check?${params.toString()}`, {
        method: "POST",
      });
      const data = await res.json();
      if (outEl()) outEl().textContent = JSON.stringify(data, null, 2);
    });
  }

  const reuploadBtn = document.getElementById("btn-request-reupload");
  if (reuploadBtn) {
    reuploadBtn.addEventListener("click", async () => {
      const docId = typeof selectedDocId !== "undefined" && selectedDocId ? selectedDocId : "sample-doc";
      const reason = document.getElementById("reupload-reason")?.value || "Blurry Passport";
      const note = document.getElementById("edit-note")?.value || "";
      const res = await fetch(`${baseUrl}/api/documents/${encodeURIComponent(docId)}/request-reupload`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reason, note }),
      });
      const data = await res.json();
      if (outEl()) outEl().textContent = JSON.stringify(data, null, 2);
    });
  }
})();

/* ADV_WORKFLOW_V3 */
(() => {
  const api = (typeof API_BASE !== "undefined" && API_BASE) ? API_BASE : "http://127.0.0.1:8000";
  const writeOut = (val) => {
    const el = document.getElementById("advanced-workflow-output");
    if (!el) return;
    el.textContent = typeof val === "string" ? val : JSON.stringify(val, null, 2);
  };
  const runReq = async (url, opts) => {
    writeOut("Loading...");
    try {
      const res = await fetch(url, opts);
      const text = await res.text();
      try { writeOut(JSON.parse(text)); } catch { writeOut("HTTP " + res.status + ": " + text); }
    } catch (err) {
      writeOut("Error: " + (err && err.message ? err.message : String(err)));
    }
  };
  document.getElementById("btn-load-triage")?.addEventListener("click", () => {
    const risk = document.getElementById("triage-risk-filter")?.value || "all";
    const q = risk !== "all" ? "?risk_level=" + encodeURIComponent(risk) : "";
    runReq(api + "/api/triage/queue" + q);
  });
  document.getElementById("btn-run-tamper")?.addEventListener("click", () => {
    const id = (typeof selectedDocId !== "undefined" && selectedDocId) ? selectedDocId : "2d6f7bcf";
    runReq(api + "/api/documents/" + encodeURIComponent(id) + "/tamper-check", { method: "POST" });
  });
  document.getElementById("btn-request-reupload")?.addEventListener("click", () => {
    const id = (typeof selectedDocId !== "undefined" && selectedDocId) ? selectedDocId : "2d6f7bcf";
    const reason = document.getElementById("reupload-reason")?.value || "Blurry Passport";
    runReq(api + "/api/documents/" + encodeURIComponent(id) + "/request-reupload", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reason })
    });
  });
})();

/* ADV_WORKFLOW_DOM_READY */
document.addEventListener("DOMContentLoaded", () => {
  const api = (typeof API_BASE !== "undefined" && API_BASE) ? API_BASE : "http://127.0.0.1:8000";
  const showOut = (val) => {
    const el = document.getElementById("advanced-workflow-output");
    if (!el) return;
    el.textContent = typeof val === "string" ? val : JSON.stringify(val, null, 2);
  };
  const runReq = async (url, opts) => {
    showOut("Loading...");
    try {
      const res = await fetch(url, opts);
      const text = await res.text();
      try { showOut(JSON.parse(text)); } catch { showOut("HTTP " + res.status + ": " + text); }
    } catch (err) {
      showOut("Error: " + (err && err.message ? err.message : String(err)));
    }
  };
  document.getElementById("btn-load-triage")?.addEventListener("click", () => {
    const risk = document.getElementById("triage-risk-filter")?.value || "all";
    const q = risk !== "all" ? "?risk_level=" + encodeURIComponent(risk) : "";
    runReq(api + "/api/triage/queue" + q);
  });
  document.getElementById("btn-run-tamper")?.addEventListener("click", () => {
    const id = (typeof selectedDocId !== "undefined" && selectedDocId) ? selectedDocId : "2d6f7bcf";
    runReq(api + "/api/documents/" + encodeURIComponent(id) + "/tamper-check", { method: "POST" });
  });
  document.getElementById("btn-request-reupload")?.addEventListener("click", () => {
    const id = (typeof selectedDocId !== "undefined" && selectedDocId) ? selectedDocId : "2d6f7bcf";
    const reason = document.getElementById("reupload-reason")?.value || "Blurry Passport";
    runReq(api + "/api/documents/" + encodeURIComponent(id) + "/request-reupload", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reason })
    });
  });
});
