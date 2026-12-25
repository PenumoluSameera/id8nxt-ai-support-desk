(() => {
  "use strict";

  const STORAGE_KEY = "id8nxt-support-dashboard-v1";
  const state = {
    data: null,
    emails: [],
    validation: {},
    selectedId: null,
    view: "overview",
    filters: { query: "", intent: "all", urgency: "all", review: "all" },
    local: readLocalState(),
  };

  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];

  function readLocalState() {
    try {
      const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
      return { drafts: parsed.drafts || {}, approvals: parsed.approvals || {} };
    } catch (_error) {
      return { drafts: {}, approvals: {} };
    }
  }

  function persistLocalState() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state.local));
    } catch (_error) {
      announce("Browser storage is unavailable. Changes remain until this page closes.");
    }
  }

  function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (character) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    })[character]);
  }

  function emailDraft(email) {
    return state.local.drafts[email.id] ?? email.reply_draft ?? "";
  }

  function approvalState(email) {
    return state.local.approvals[email.id] || "pending";
  }

  function announce(message) {
    const toast = $("#toast");
    toast.textContent = message;
    toast.classList.add("visible");
    clearTimeout(announce.timer);
    announce.timer = setTimeout(() => toast.classList.remove("visible"), 2800);
  }

  function urgencyLabel(email) {
    return email.urgency || "normal";
  }

  function urgencyClass(email) {
    return `urgency-${escapeHtml(urgencyLabel(email).toLowerCase())}`;
  }

  function ticketLabel(email) {
    return (email.ticket_matches || []).join(", ") || "No ticket matched";
  }

  function ticketStatus(email) {
    const ticket = (email.matched_ticket_details || [])[0];
    return ticket ? ticket.status || "Status unavailable" : "No matched ticket";
  }

  function localDate(value) {
    if (!value) return "Time not provided";
    const parts = String(value).split("T");
    return parts.length > 1 ? `${parts[0]} · ${parts[1].slice(0, 5)}` : String(value).slice(0, 19);
  }

  async function loadData() {
    $("#loading-state").hidden = false;
    $("#error-state").hidden = true;
    $("#dashboard-content").hidden = true;
    try {
      const response = await fetch("/api/dashboard-data", { headers: { Accept: "application/json" } });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || "Could not read processed output.");
      if (!payload || !Array.isArray(payload.emails) || !payload.overview) throw new Error("The output JSON has an unexpected structure.");
      state.data = payload;
      state.emails = payload.emails;
      state.validation = payload.validation_report || {};
      state.selectedId = state.selectedId && state.emails.some((email) => email.id === state.selectedId)
        ? state.selectedId : (state.emails[0]?.id || null);
      renderAll();
      $("#dashboard-content").hidden = false;
    } catch (error) {
      $("#error-message").textContent = error.message || "The processed output could not be loaded.";
      $("#error-state").hidden = false;
    } finally {
      $("#loading-state").hidden = true;
    }
  }

  function statCard(value, label, detail, tone = "") {
    return `<article class="stat-card ${tone}"><div class="stat-top"><span>${escapeHtml(label)}</span><span class="stat-mark" aria-hidden="true">${tone === "tone-danger" ? "!" : "↗"}</span></div><strong>${escapeHtml(value)}</strong><small>${escapeHtml(detail)}</small></article>`;
  }

  function renderStats() {
    const overview = state.data.overview;
    const stats = [
      statCard(overview.total_emails, "Total emails", "Received in this sample", "tone-violet"),
      statCard(overview.processed_emails, "Processed", `${overview.processed_emails} records with results`, "tone-blue"),
      statCard(overview.urgent_emails, "Urgent or high", "Priority messages", "tone-amber"),
      statCard(overview.safety_escalations, "Safety escalations", "Agent-only handoffs", "tone-danger"),
      statCard(overview.pending_reviews, "Pending reviews", "Flagged for human review", "tone-green"),
    ];
    $("#stats-grid").innerHTML = stats.join("");
    $("#nav-inbox-count").textContent = overview.processed_emails;
    $("#nav-safety-count").textContent = overview.safety_escalations;
    $("#inbox-heading-count").textContent = overview.processed_emails;
    $("#safety-heading-count").textContent = overview.safety_escalations;
    $("#report-stats").innerHTML = [
      statCard(overview.total_emails, "Input emails", "From inbox data", "tone-violet"),
      statCard(overview.processed_emails, "Processed", "Available in dashboard", "tone-blue"),
      statCard(overview.pending_reviews, "Review flags", "Special human routing", "tone-amber"),
      statCard(overview.safety_escalations, "Safety", "Agent-only handoffs", "tone-danger"),
    ].join("");
  }

  function intentCounts(emails) {
    return emails.reduce((counts, email) => {
      const intent = email.intent || "other";
      counts[intent] = (counts[intent] || 0) + 1;
      return counts;
    }, {});
  }

  function renderIntentBreakdown(target, emails) {
    const counts = intentCounts(emails);
    const max = Math.max(1, ...Object.values(counts));
    const html = Object.entries(counts).sort((a, b) => b[1] - a[1]).map(([intent, count]) => {
      const percent = Math.round((count / max) * 100);
      return `<div class="intent-row"><div class="intent-label"><span>${escapeHtml(intent.replaceAll("_", " "))}</span><b>${count}</b></div><div class="bar-track"><span style="width:${percent}%"></span></div></div>`;
    }).join("");
    $(target).innerHTML = html || `<div class="empty-small">No classification data available.</div>`;
  }

  function priorityEmails() {
    return [...state.emails].filter((email) => email.review_required || email.urgency === "urgent" || email.urgency === "high")
      .sort((a, b) => {
        const rank = (email) => email.urgency === "urgent" ? 0 : email.urgency === "high" ? 1 : 2;
        return rank(a) - rank(b) || String(a.received).localeCompare(String(b.received));
      });
  }

  function emailRow(email, selected = false) {
    const safety = email.intent === "safety_issue";
    const ticket = (email.ticket_matches || [])[0];
    const reason = safety ? "Safety handoff" : (email.review_required ? "Human review" : "Draft ready for approval");
    return `<button class="email-row ${selected ? "selected" : ""} ${safety ? "email-row-safety" : ""}" type="button" data-open-email="${escapeHtml(email.id)}">
      <span class="email-row-top"><span class="email-id">${escapeHtml(email.id)}</span><span class="urgency-pill ${urgencyClass(email)}">${escapeHtml(urgencyLabel(email))}</span></span>
      <strong>${escapeHtml(email.subject || "No subject")}</strong>
      <span class="email-row-body">${escapeHtml(email.body || "No message body")}</span>
      <span class="email-row-bottom"><span>${escapeHtml(ticket || email.intent || "Unclassified")}</span><span class="review-mini ${safety ? "review-danger" : ""}">${escapeHtml(reason)}</span></span>
    </button>`;
  }

  function renderOverview() {
    renderStats();
    const attention = priorityEmails().slice(0, 5);
    $("#attention-list").innerHTML = attention.length ? attention.map((email) => `
      <button class="attention-row" type="button" data-open-email="${escapeHtml(email.id)}" data-open-view="inbox">
        <span class="attention-icon ${email.intent === "safety_issue" ? "attention-danger" : ""}">${email.intent === "safety_issue" ? "!" : "↗"}</span>
        <span class="attention-copy"><b>${escapeHtml(email.subject || "No subject")}</b><small>${escapeHtml(email.id)} · ${escapeHtml(email.intent.replaceAll("_", " "))}</small></span>
        <span class="urgency-pill ${urgencyClass(email)}">${escapeHtml(urgencyLabel(email))}</span>
      </button>`).join("") : `<div class="empty-small">No items need attention.</div>`;
    renderIntentBreakdown("#intent-breakdown", state.emails);
  }

  function populateIntentFilter() {
    const select = $("#intent-filter");
    const current = select.value || "all";
    const intents = [...new Set(state.emails.map((email) => email.intent).filter(Boolean))].sort();
    select.innerHTML = `<option value="all">All intents</option>${intents.map((intent) => `<option value="${escapeHtml(intent)}">${escapeHtml(intent.replaceAll("_", " "))}</option>`).join("")}`;
    if (intents.includes(current)) select.value = current;
  }

  function filteredEmails() {
    const query = state.filters.query.trim().toLowerCase();
    return state.emails.filter((email) => {
      const haystack = [email.id, email.subject, email.body, email.intent, ...(email.ticket_matches || [])].join(" ").toLowerCase();
      if (query && !haystack.includes(query)) return false;
      if (state.filters.intent !== "all" && email.intent !== state.filters.intent) return false;
      if (state.filters.urgency !== "all" && email.urgency !== state.filters.urgency) return false;
      if (state.filters.review === "review" && !email.review_required) return false;
      if (state.filters.review === "standard" && email.review_required) return false;
      if (state.filters.review === "safety" && email.intent !== "safety_issue") return false;
      return true;
    });
  }

  function renderInbox() {
    populateIntentFilter();
    const visible = filteredEmails();
    $("#visible-count").textContent = `${visible.length} ${visible.length === 1 ? "message" : "messages"}`;
    $("#email-list").innerHTML = visible.map((email) => emailRow(email, email.id === state.selectedId)).join("");
    $("#empty-results").hidden = visible.length !== 0;
    if (state.selectedId && !visible.some((email) => email.id === state.selectedId)) state.selectedId = visible[0]?.id || null;
    $("#email-list").innerHTML = visible.map((email) => emailRow(email, email.id === state.selectedId)).join("");
    renderEmailDetail();
  }

  function reasonsMarkup(email) {
    const reasons = email.review_reasons || [];
    return reasons.length ? reasons.map((reason) => `<span class="reason-chip ${reason.includes("safety") ? "reason-danger" : ""}">${escapeHtml(reason.replaceAll("_", " "))}</span>`).join("") : `<span class="no-reason">No special routing flags</span>`;
  }

  function renderEmailDetail() {
    const email = state.emails.find((item) => item.id === state.selectedId);
    const target = $("#email-detail");
    if (!email) {
      target.innerHTML = `<div class="detail-empty"><span>✉</span><h2>Select a message</h2><p>Choose an email from the inbox list to review its details.</p></div>`;
      return;
    }
    const ticket = (email.matched_ticket_details || [])[0];
    const status = approvalState(email);
    const isSafety = email.intent === "safety_issue";
    const related = email.related_email_ids || [];
    target.innerHTML = `
      <div class="detail-header"><div><div class="detail-id-line"><span class="email-id">${escapeHtml(email.id)}</span><span class="urgency-pill ${urgencyClass(email)}">${escapeHtml(urgencyLabel(email))} priority</span>${isSafety ? `<span class="agent-only-pill">Agent-only</span>` : ""}</div><h2>${escapeHtml(email.subject || "No subject")}</h2><p class="detail-time">Received ${escapeHtml(localDate(email.received))}</p></div><button class="icon-button close-detail" type="button" aria-label="Close email details" title="Close details">×</button></div>
      <div class="detail-scroll">
        <div class="info-grid"><div class="info-cell"><span>Sender</span><b>Not provided in sample</b></div><div class="info-cell"><span>Email ID</span><b>${escapeHtml(email.id)}</b></div><div class="info-cell"><span>Intent</span><b class="capitalize">${escapeHtml((email.intent || "other").replaceAll("_", " "))}</b></div><div class="info-cell"><span>Classification</span><b><span class="classification-dot"></span> Rule-based · ${escapeHtml(email.urgency || "normal")}</b></div></div>
        <section class="detail-section"><div class="section-title"><h3>Ticket information</h3><span class="reference-state">${escapeHtml((email.ticket_reference_status || "no_reference").replaceAll("_", " "))}</span></div>${ticket ? `<div class="ticket-card"><div><span>Matched ticket</span><b>${escapeHtml(ticket.ticket)}</b></div><div><span>Product</span><b>${escapeHtml(ticket.product || "Not provided")}</b></div><div><span>Status</span><b class="status-text">${escapeHtml(ticket.status || "Not provided")}</b></div>${ticket.visit_date ? `<div><span>Visit</span><b>${escapeHtml(ticket.visit_date)}${ticket.slot ? ` · ${escapeHtml(ticket.slot)}` : ""}</b></div>` : ""}</div>` : `<div class="no-ticket"><span>i</span><span>No exact ticket match is available in the supplied export.</span></div>`}</section>
        <section class="detail-section"><div class="section-title"><h3>Review reasons</h3><span class="reason-count">${(email.review_reasons || []).length}</span></div><div class="reason-list">${reasonsMarkup(email)}</div></section>
        <section class="detail-section message-body-section"><div class="section-title"><h3>Message</h3><span class="redacted-label">Privacy-filtered</span></div><p class="message-body">${escapeHtml(email.body || "No message body")}</p></section>
        ${related.length ? `<section class="detail-section related-section"><div class="section-title"><h3>Likely related messages</h3><span class="reference-state">Shared ticket ID</span></div><p class="related-note">These may be related; the source has no thread or customer ID to confirm a conversation.</p><div class="related-links">${related.map((id) => `<button class="related-link" type="button" data-open-email="${escapeHtml(id)}">${escapeHtml(id)} <span>↗</span></button>`).join("")}</div></section>` : ""}
        <section class="draft-section ${isSafety ? "draft-safety" : ""}"><div class="draft-heading"><div><div class="draft-title"><h3>${isSafety ? "Agent handoff" : "Suggested reply"}</h3><span class="draft-state ${status === "approved" ? "draft-approved" : ""}">${status === "approved" ? (isSafety ? "Reviewed · not sent" : "Approved · not sent") : (isSafety ? "Agent review required" : "Pending approval")}</span></div><p>${isSafety ? "Internal handoff only. Do not send this text to the customer." : "Edit and approve locally. Approval does not send an email."}</p></div></div><label class="sr-only" for="draft-editor">${isSafety ? "Agent handoff draft" : "Suggested reply draft"}</label><textarea id="draft-editor" spellcheck="true">${escapeHtml(emailDraft(email))}</textarea><div class="draft-actions"><span class="save-indicator" id="draft-save-state">Saved in this browser</span><button id="approve-draft" class="button ${status === "approved" ? "approved-button" : "primary"}" type="button">${status === "approved" ? "✓ " + (isSafety ? "Handoff reviewed" : "Approved") : (isSafety ? "Mark handoff reviewed" : "Approve draft")}</button></div><div class="no-send-note"><span>↗</span> No email is sent from this dashboard.</div></section>
      </div>`;
    const editor = $("#draft-editor", target);
    editor.addEventListener("input", () => {
      state.local.drafts[email.id] = editor.value;
      if (approvalState(email) === "approved") delete state.local.approvals[email.id];
      persistLocalState();
      const saveState = $("#draft-save-state", target);
      if (saveState) saveState.textContent = "Saved in this browser";
      if (approvalState(email) !== "approved") {
        const label = $(".draft-state", target);
        const button = $("#approve-draft", target);
        if (label) {
          label.textContent = isSafety ? "Agent review required" : "Pending approval";
          label.classList.remove("draft-approved");
        }
        if (button) {
          button.textContent = isSafety ? "Mark handoff reviewed" : "Approve draft";
          button.classList.remove("approved-button");
          button.classList.add("primary");
        }
      }
    });
    $("#approve-draft", target).addEventListener("click", () => {
      state.local.approvals[email.id] = "approved";
      persistLocalState();
      renderEmailDetail();
      announce(isSafety ? "Handoff reviewed locally. No email was sent." : "Draft approved locally. No email was sent.");
    });
    $(".close-detail", target).addEventListener("click", () => {
      state.selectedId = null;
      renderInbox();
    });
  }

  function renderSafety() {
    const safetyEmails = state.emails.filter((email) => email.intent === "safety_issue" || (email.review_reasons || []).includes("safety_escalation"));
    $("#no-safety").hidden = safetyEmails.length > 0;
    $("#safety-list").innerHTML = safetyEmails.map((email) => `
      <article class="safety-card"><div class="safety-card-top"><div class="safety-severity"><span>!</span> URGENT SAFETY ESCALATION</div><span class="email-id">${escapeHtml(email.id)}</span></div><h2>${escapeHtml(email.subject || "Safety case")}</h2><p class="safety-message">${escapeHtml(email.body || "No message body")}</p><div class="safety-reasons">${reasonsMarkup(email)}</div><div class="safety-handoff"><span class="handoff-icon">↗</span><div><b>Agent-only handoff</b><p>${escapeHtml(email.reply_draft || "No handoff text available.")}</p></div></div><div class="safety-card-bottom"><span class="safety-approval">${approvalState(email) === "approved" ? "Handoff reviewed · not sent" : "Handoff review pending"}</span><button class="button outline" type="button" data-open-email="${escapeHtml(email.id)}" data-open-view="inbox">Open details</button></div></article>`).join("");
  }

  function renderReports() {
    const report = state.validation || {};
    const status = report.status || "unavailable";
    const tag = $("#validation-status");
    tag.textContent = status.replaceAll("_", " ");
    tag.className = `status-tag ${status === "ok" ? "status-good" : status.includes("rejection") ? "status-warn" : "status-neutral"}`;
    const rows = [
      ["Email records received", report.input_email_count],
      ["Emails accepted", report.accepted_email_count],
      ["Emails rejected", report.rejected_email_count],
      ["Ticket records received", report.input_ticket_count],
      ["Tickets accepted", report.accepted_ticket_count],
      ["Tickets rejected", report.rejected_ticket_count],
    ];
    $("#validation-details").innerHTML = rows.map(([label, value]) => `<div class="validation-row"><span>${escapeHtml(label)}</span><b>${value === undefined ? "—" : escapeHtml(value)}</b></div>`).join("");
    const rejectedEmails = report.rejected_emails || [];
    const rejectedTickets = report.rejected_tickets || [];
    if (rejectedEmails.length || rejectedTickets.length) {
      $("#validation-details").insertAdjacentHTML("beforeend", `<div class="rejected-list"><b>Rejected records</b>${[...rejectedEmails.map((row) => `Email record ${Number(row.index) + 1}: ${escapeHtml(row.reason)}`), ...rejectedTickets.map((row) => `Ticket record ${Number(row.index) + 1}: ${escapeHtml(row.reason)}`)].map((item) => `<span>${item}</span>`).join("")}</div>`);
    }
    renderIntentBreakdown("#report-intents", state.emails);
  }

  function renderAll() {
    renderOverview();
    renderInbox();
    renderSafety();
    renderReports();
  }

  function setView(view) {
    state.view = view;
    $$("[data-panel]").forEach((panel) => { panel.hidden = panel.dataset.panel !== view; });
    $$(".nav-item[data-view]").forEach((button) => button.classList.toggle("active", button.dataset.view === view));
    $$(".mobile-nav-item[data-view]").forEach((button) => button.classList.toggle("active", button.dataset.view === view));
    const labels = { overview: "Overview", inbox: "Inbox", safety: "Safety queue", reports: "Reports" };
    $("#breadcrumb-view").textContent = labels[view] || "Overview";
    if (view === "inbox") renderInbox();
    if (view === "safety") renderSafety();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function openEmail(emailId, view = "inbox") {
    state.selectedId = emailId;
    setView(view);
    renderInbox();
  }

  function syncFiltersFromControls() {
    state.filters.query = $("#inbox-search").value;
    state.filters.intent = $("#intent-filter").value;
    state.filters.urgency = $("#urgency-filter").value;
    state.filters.review = $("#review-filter").value;
    renderInbox();
  }

  document.addEventListener("click", (event) => {
    const viewButton = event.target.closest("[data-view]");
    if (viewButton) {
      setView(viewButton.dataset.view);
      return;
    }
    const viewLink = event.target.closest("[data-view-link]");
    if (viewLink) {
      event.preventDefault();
      setView(viewLink.dataset.viewLink);
      return;
    }
    const emailButton = event.target.closest("[data-open-email]");
    if (emailButton) openEmail(emailButton.dataset.openEmail, emailButton.dataset.openView || "inbox");
  });

  $("#inbox-search").addEventListener("input", syncFiltersFromControls);
  $("#intent-filter").addEventListener("change", syncFiltersFromControls);
  $("#urgency-filter").addEventListener("change", syncFiltersFromControls);
  $("#review-filter").addEventListener("change", syncFiltersFromControls);
  $("#clear-filters").addEventListener("click", () => {
    $("#inbox-search").value = "";
    $("#intent-filter").value = "all";
    $("#urgency-filter").value = "all";
    $("#review-filter").value = "all";
    syncFiltersFromControls();
  });
  $("#global-search").addEventListener("input", (event) => {
    $("#inbox-search").value = event.target.value;
    state.filters.query = event.target.value;
    setView("inbox");
    renderInbox();
  });
  $("#retry-load").addEventListener("click", loadData);
  document.addEventListener("keydown", (event) => {
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      $("#global-search").focus();
    }
  });

  loadData();
})();
