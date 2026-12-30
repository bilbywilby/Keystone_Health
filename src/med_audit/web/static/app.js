(() => {
  const state = {
    samples: [],
    sampleCsv: "",
    sampleBlackbox: null,
    currentClaim: null,
    currentReport: null,
    currentLetters: {},
    activeTemplateId: null,
    batchResults: [],
  };

  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => Array.from(document.querySelectorAll(sel));

  function showToast(msg) {
    const el = $("#toast");
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => el.classList.add("hidden"), 3400);
  }

  function switchTab(tabName) {
    $$(".tab-btn").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabName));
    $$(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
  }

  function todayIso() {
    return new Date().toISOString().slice(0, 10);
  }

  function formToClaimObject() {
    const form = $("#claimForm");
    const obj = {};
    Array.from(form.elements).forEach((el) => {
      if (!el.name) return;
      if (el.type === "checkbox") {
        obj[el.name] = el.checked;
      } else {
        obj[el.name] = el.value;
      }
    });
    return obj;
  }

  function populateForm(claim) {
    const form = $("#claimForm");
    Array.from(form.elements).forEach((el) => {
      if (!el.name) return;
      if (el.type === "checkbox") {
        const defaultVal = el.name === "fap_policy_disclosed" || el.name === "qpa_disclosed" || el.name === "notice_and_consent_voluntary" || el.name === "notice_language_top_15_available" || el.name === "medical_necessity_criteria_cited" || el.name === "abn_on_file";
        el.checked = claim[el.name] !== undefined ? Boolean(claim[el.name]) : defaultVal;
      } else if (claim[el.name] !== undefined && claim[el.name] !== null) {
        el.value = String(claim[el.name]);
      } else if (el.name === "audit_date") {
        el.value = todayIso();
      } else if (el.tagName === "SELECT") {
        el.selectedIndex = 0;
      } else if (el.name.endsWith("_amount") || el.name.endsWith("_charges") || el.name.endsWith("_share") || el.name.endsWith("_credited")) {
        el.value = "0.00";
      } else if (el.name === "notice_and_consent_hours_prior") {
        el.value = "72";
      } else if (el.name === "idr_batch_line_item_count") {
        el.value = "1";
      } else {
        el.value = "";
      }
    });
  }

  function renderReport(report, letters) {
    state.currentReport = report;
    state.currentLetters = {};
    (letters || []).forEach((l) => {
      state.currentLetters[l.template_id] = l;
    });

    $("#reportEmpty").classList.add("hidden");
    $("#reportView").classList.remove("hidden");

    const banner = $("#riskBanner");
    banner.innerHTML = "";
    const left = document.createElement("div");
    left.innerHTML = `
      <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
        <span class="badge badge-${report.risk_band}">${report.risk_band} RISK</span>
        <strong>Case ${escapeHtml(report.case_id)}</strong>
        <span class="hint" style="margin:0;">Audit Date: ${escapeHtml(report.audit_date)}</span>
      </div>
      <div class="hint" style="margin-top:6px;">${escapeHtml(report.risk_action)}</div>
    `;
    const right = document.createElement("div");
    right.innerHTML = `<div class="kpi-label">Composite Score</div><div class="kpi-value">${report.risk_score} / 100</div>`;
    banner.append(left, right);

    const iroFinding = (report.findings || []).find((f) => f.rule_id === "pa_iro_external_review_window");
    const act68Finding = (report.findings || []).find((f) => f.rule_id === "pa_act68_co50_n130_violation");
    const erisaFinding = (report.findings || []).find((f) => f.rule_id === "pa_iro_ask_employer_erisa" || f.rule_id === "pa_iro_erisa_self_funded_exclusion");
    const iroBanner = $("#paIroBanner");
    if (iroFinding || act68Finding) {
      const ev = (iroFinding && iroFinding.evidence) || {};
      const deadlineText = ev.iro_deadline
        ? `4-Month IRO Deadline: <strong>${escapeHtml(ev.iro_deadline)}</strong> (${ev.days_remaining} days left)`
        : "PA Act 68 (CO-50 / N130) Medical Necessity Challenge";
      const erisaNote = erisaFinding ? `<div class="hint" style="margin-top:6px;">${escapeHtml(erisaFinding.title)}: ${escapeHtml(erisaFinding.description)}</div>` : "";
      iroBanner.innerHTML = `
        <div class="risk-banner">
          <div>
            <h2 style="margin-bottom:4px;">PA External Review (IRO) &amp; 2025 TiC Signal</h2>
            <div>${deadlineText}</div>
            <div class="hint" style="margin:4px 0 0;">2025 PID TiC Report: Insurers overturned <strong>35.7%</strong> internally vs. <strong>48.0%</strong> externally (12.3-pt spread).</div>
            ${erisaNote}
          </div>
          <div>
            <a class="btn btn-primary" href="${escapeHtml(ev.iro_portal_url || "https://www.pa.gov/reviewmyclaim")}" target="_blank" rel="noopener noreferrer" style="text-decoration:none;">File IRO (pa.gov/reviewmyclaim)</a>
          </div>
        </div>
      `;
      iroBanner.classList.remove("hidden");
    } else {
      iroBanner.classList.add("hidden");
    }

    const fin = report.financial_summary || {};
    const kpis = [
      ["Billed Amount", `$${fin.billed_amount || "0.00"}`],
      ["Allowed / QPA", `$${fin.allowed_or_qpa_amount || "0.00"}`],
      ["Insurance Paid", `$${fin.insurance_paid_amount || "0.00"}`],
      ["Payments Credited", `$${fin.payments_credited || "0.00"}`],
      ["In-Net Cost Share", `$${fin.in_network_cost_share || "0.00"}`],
      ["AGB Cap (501r)", `$${fin.agb_cap_amount || "0.00"}`],
      ["Demanded Balance", `$${fin.demanded_amount || "0.00"}`],
      ["Est. Overcharge", `$${fin.estimated_disputable_overcharge || "0.00"}`],
    ];
    $("#financialGrid").innerHTML = kpis
      .map(([lbl, val]) => `<div class="kpi"><div class="kpi-label">${lbl}</div><div class="kpi-value">${val}</div></div>`)
      .join("");

    const findings = report.findings || [];
    $("#findingsCount").textContent = String(findings.length);
    const list = $("#findingsList");
    if (findings.length === 0) {
      list.innerHTML = `<div class="hint">No statutory violations or billing variances detected under active rules.</div>`;
    } else {
      list.innerHTML = findings
        .map((f) => {
          const tpl = f.recommended_template ? `<span class="badge badge-LOW">Template ${escapeHtml(f.recommended_template)}</span>` : "";
          const ov = Number(f.potential_overcharge) > 0 ? `<span class="badge badge-HIGH">Overcharge: $${escapeHtml(f.potential_overcharge)}</span>` : "";
          return `
            <div class="finding-item sev-${escapeHtml(f.severity)}">
              <div class="finding-head">
                <strong>${escapeHtml(f.title)}</strong>
                <div style="display:flex;gap:6px;flex-wrap:wrap;">
                  <span class="badge badge-${f.severity.toUpperCase()}">${escapeHtml(f.severity)}</span>
                  ${ov}
                  ${tpl}
                </div>
              </div>
              <div class="citation">${escapeHtml(f.citation)} · ${escapeHtml(f.category)}</div>
              <p style="margin:6px 0;">${escapeHtml(f.description)}</p>
              <div class="hint" style="margin:0;">Recommended Action: ${escapeHtml(f.recommended_action)}</div>
            </div>
          `;
        })
        .join("");
    }

    $("#tokenLogBody").innerHTML = (report.token_audit_log || [])
      .map(
        (t) => `
          <tr>
            <td><code>${escapeHtml(t.field)}</code></td>
            <td><code>${escapeHtml(t.masked_input)}</code></td>
            <td><code>${escapeHtml(t.token)}</code></td>
            <td>${escapeHtml(t.algorithm)}</td>
          </tr>
        `
      )
      .join("");

    // Update template pills
    const recSet = new Set(report.recommended_templates || []);
    $$("#templateSelectorRow .pill-btn").forEach((btn) => {
      btn.classList.toggle("recommended", recSet.has(btn.dataset.tid));
    });
    const firstTid = (report.recommended_templates && report.recommended_templates[0]) || "A-1";
    selectLetterTemplate(firstTid);
  }

  async function selectLetterTemplate(tid) {
    state.activeTemplateId = tid;
    $$("#templateSelectorRow .pill-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.tid === tid);
    });

    if (state.currentLetters[tid]) {
      displayLetter(state.currentLetters[tid]);
      return;
    }

    const claim = state.currentClaim || formToClaimObject();
    try {
      const res = await fetch("/api/letters", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ claim, template_id: tid }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Failed to generate letter");
      state.currentLetters[tid] = data.letter;
      displayLetter(data.letter);
    } catch (err) {
      showToast(`Error generating letter: ${err.message}`);
    }
  }

  function displayLetter(letter) {
    $("#letterMeta").textContent = `${letter.title} · Statutes: ${letter.statutes} · Recipient: ${letter.target_recipient}`;
    $("#letterEditor").value = letter.text;
  }

  async function runSingleAudit(claimObj) {
    state.currentClaim = claimObj;
    try {
      const res = await fetch("/api/audit", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ claim: claimObj }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Audit failed");
      renderReport(data.report, data.letters);
      switchTab("report");
      showToast(`Audit complete: ${data.report.case_id} (${data.report.risk_band})`);
    } catch (err) {
      showToast(`Audit error: ${err.message}`);
    }
  }

  async function runBatchAudit() {
    const fmt = $("#batchFormat").value;
    const content = $("#batchContent").value.trim();
    if (!content) {
      showToast("Paste CSV/JSON data or load a sample batch first.");
      return;
    }
    try {
      const res = await fetch("/api/audit/batch", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ format: fmt, content }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Batch audit failed");

      state.batchResults = data.results || [];
      $("#batchResultsContainer").classList.remove("hidden");
      const counts = data.risk_band_counts || {};
      $("#batchSummaryBadges").innerHTML = `
        <span class="badge badge-LOW">Total: ${data.total_cases}</span>
        <span class="badge badge-CRITICAL">Critical: ${counts.CRITICAL || 0}</span>
        <span class="badge badge-HIGH">High: ${counts.HIGH || 0}</span>
        <span class="badge badge-MEDIUM">Medium: ${counts.MEDIUM || 0}</span>
        <span class="badge badge-LOW">Low: ${counts.LOW || 0}</span>
      `;
      $("#batchTableBody").innerHTML = state.batchResults
        .map((item, idx) => {
          const r = item.report;
          const fin = r.financial_summary || {};
          return `
            <tr>
              <td><strong>${escapeHtml(r.case_id)}</strong></td>
              <td><span class="badge badge-${r.risk_band}">${r.risk_band}</span></td>
              <td>${r.risk_score}</td>
              <td>$${escapeHtml(fin.demanded_amount || "0.00")}</td>
              <td>$${escapeHtml(fin.estimated_disputable_overcharge || "0.00")}</td>
              <td>${(r.findings || []).length}</td>
              <td>${(r.recommended_templates || []).map((t) => escapeHtml(t)).join(", ")}</td>
              <td><button type="button" class="btn btn-secondary inspect-batch-btn" data-idx="${idx}">Inspect</button></td>
            </tr>
          `;
        })
        .join("");

      $$(".inspect-batch-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
          const item = state.batchResults[Number(btn.dataset.idx)];
          if (!item) return;
          renderReport(item.report, item.letters);
          switchTab("report");
        });
      });
      showToast(`Audited ${data.total_cases} cases.`);
    } catch (err) {
      showToast(`Batch error: ${err.message}`);
    }
  }

  function downloadFile(filename, content, mime) {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  async function init() {
    $("#auditDateInput").value = todayIso();

    $$(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    $("#claimForm").addEventListener("submit", (e) => {
      e.preventDefault();
      runSingleAudit(formToClaimObject());
    });

    $("#resetFormBtn").addEventListener("click", () => {
      populateForm({ case_id: "CASE-2026-001", state: "PA", audit_date: todayIso() });
      showToast("Form reset.");
    });

    $$("#templateSelectorRow .pill-btn").forEach((btn) => {
      btn.addEventListener("click", () => selectLetterTemplate(btn.dataset.tid));
    });

    $("#copyLetterBtn").addEventListener("click", async () => {
      const text = $("#letterEditor").value;
      if (!text) return;
      try {
        await navigator.clipboard.writeText(text);
        showToast("Dispute letter copied to clipboard.");
      } catch {
        showToast("Clipboard unavailable; select and copy from the editor.");
      }
    });

    $("#downloadMdBtn").addEventListener("click", () => {
      const tid = state.activeTemplateId || "letter";
      const letter = state.currentLetters[tid];
      const content = letter ? letter.markdown : $("#letterEditor").value;
      downloadFile(`dispute-${tid}.md`, content, "text/markdown;charset=utf-8");
    });

    $("#downloadTxtBtn").addEventListener("click", () => {
      const tid = state.activeTemplateId || "letter";
      downloadFile(`dispute-${tid}.txt`, $("#letterEditor").value, "text/plain;charset=utf-8");
    });

    $("#downloadHtmlBtn").addEventListener("click", () => {
      const tid = state.activeTemplateId || "letter";
      const letter = state.currentLetters[tid];
      if (!letter) return;
      downloadFile(`dispute-${tid}.html`, letter.html, "text/html;charset=utf-8");
    });

    $("#batchFileInput").addEventListener("change", async (e) => {
      const file = e.target.files && e.target.files[0];
      if (!file) return;
      const text = await file.text();
      $("#batchContent").value = text;
      $("#batchFormat").value = file.name.toLowerCase().endsWith(".json") ? "json" : "csv";
      showToast(`Loaded ${file.name}`);
    });

    $("#loadSampleCsvBtn").addEventListener("click", () => {
      $("#batchFormat").value = "csv";
      $("#batchContent").value = state.sampleCsv;
      showToast("Loaded sample CSV rows.");
    });

    $("#loadSampleJsonBtn").addEventListener("click", () => {
      $("#batchFormat").value = "json";
      $("#batchContent").value = JSON.stringify(state.samples, null, 2);
      showToast("Loaded 5 sample JSON cases.");
    });

    $("#runBatchBtn").addEventListener("click", runBatchAudit);

    $("#optInTelemetryBtn").addEventListener("click", async () => {
      if (!state.currentClaim || !state.currentReport) {
        showToast("Run an audit first before contributing telemetry.");
        return;
      }
      const c = state.currentClaim;
      const r = state.currentReport;
      const stratFinding = (r.findings || []).find((f) => f.evidence && f.evidence.strategic_score !== undefined);
      const vagueHit = (r.findings || []).some((f) => f.rule_id === "rationale_vague_placeholder");
      try {
        const res = await fetch("/api/telemetry", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            opt_in: true,
            payer_name: c.creditor_name || c.provider_name || "UNKNOWN_PAYER",
            state: c.state || "PA",
            carc_code: c.carc_code || "",
            rarc_code: c.rarc_code || "",
            cpt_code: c.cpt_code || "",
            strategic_score: stratFinding ? stratFinding.evidence.strategic_score : 0,
            vague_rationale: vagueHit,
          }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Telemetry submission failed");
        $("#telemetryStatus").textContent = `Recorded anonymized event. Total events: ${data.summary.total_events}, published cohorts (k>=${data.summary.k_threshold}): ${data.summary.published_cohorts.length}.`;
        showToast("Anonymized telemetry recorded.");
      } catch (err) {
        showToast(`Telemetry error: ${err.message}`);
      }
    });

    $("#loadSampleBtn").addEventListener("click", () => {
      const idx = $("#sampleSelector").value;
      if (idx === "") return;
      const sample = state.samples[Number(idx)];
      if (!sample) return;
      populateForm(sample);
      runSingleAudit(sample);
    });

    $("#countyLookupBtn").addEventListener("click", async () => {
      const q = $("#countyLookupInput").value.trim();
      try {
        const res = await fetch(`/api/lookup/county?q=${encodeURIComponent(q)}`);
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Lookup failed");
        const box = $("#countyLookupResult");
        if (!data.found) {
          box.innerHTML = `<span class="badge badge-MEDIUM">${escapeHtml(data.rating_area)}</span> ${escapeHtml(data.label)}`;
        } else {
          const systems = (data.major_systems || [])
            .map((s) => `${escapeHtml(s.name)} (${s.tax_exempt_501c3 ? "501(c)(3)" : "For-Profit"})`)
            .join("; ");
          box.innerHTML = `<span class="badge badge-LOW">${escapeHtml(data.rating_area)}</span> <strong>${escapeHtml(data.county)}</strong> (FIPS ${escapeHtml(data.county_fips)}) — ${escapeHtml(data.label)}<div style="margin-top:4px;">Systems: ${systems}</div>`;
        }
      } catch (err) {
        showToast(`County lookup error: ${err.message}`);
      }
    });

    $("#fplCalcBtn").addEventListener("click", async () => {
      const hh = $("#fplHouseholdInput").value || "1";
      const inc = $("#fplIncomeInput").value || "0";
      try {
        const res = await fetch(`/api/lookup/fpl?household_size=${encodeURIComponent(hh)}&annual_income_usd=${encodeURIComponent(inc)}`);
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "FPL lookup failed");
        $("#fplCalcResult").innerHTML = `<strong>${escapeHtml(data.pct_of_fpl)}% FPL</strong> (100% FPL for ${data.household_size}: $${escapeHtml(data.fpl_100_pct_usd)}) · <span class="badge badge-LOW">${escapeHtml(data.tier)}</span><div style="margin-top:4px;">${escapeHtml(data.guidance)}</div>`;
      } catch (err) {
        showToast(`FPL lookup error: ${err.message}`);
      }
    });

    $("#loadSampleBlackboxBtn").addEventListener("click", () => {
      if (!state.sampleBlackbox) {
        showToast("No sample BLACKBOX timeline loaded.");
        return;
      }
      $("#blackboxInput").value = JSON.stringify(state.sampleBlackbox, null, 2);
      showToast("Loaded sample fragmented timeline.");
    });

    $("#runBlackboxBtn").addEventListener("click", async () => {
      const raw = $("#blackboxInput").value.trim();
      if (!raw) {
        showToast("Paste a BLACKBOX JSON payload or load the sample timeline.");
        return;
      }
      try {
        const parsed = JSON.parse(raw);
        const res = await fetch("/api/blackbox", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(parsed),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "BLACKBOX reconstruction failed");
        $("#blackboxResults").classList.remove("hidden");
        $("#bbConfidence").textContent = String(data.confidence_score);
        $("#bbGuardrail").textContent = data.guardrail || "";
        $("#bbContradictions").innerHTML = (data.contradictions || []).map(
          (c) => `<div class="finding-item sev-high"><div class="finding-head"><strong>${escapeHtml(c.finding_type)}</strong><span class="citation">${escapeHtml(c.citation)}</span></div><div>${escapeHtml(c.description)}</div></div>`
        ).join("");
        $("#bbMissing").innerHTML = (data.missing_records || []).map(
          (m) => `<div class="finding-item sev-medium"><div class="finding-head"><strong>Missing: ${escapeHtml(m.missing_doc_type)}</strong><span class="citation">${escapeHtml(m.citation)}</span></div><div>${escapeHtml(m.reason)}</div></div>`
        ).join("");
        $("#bbTimelineBody").innerHTML = (data.timeline || []).map(
          (t) => `<tr><td>${escapeHtml(t.event_date)}</td><td><code>${escapeHtml(t.doc_id)}</code></td><td>${escapeHtml(t.doc_type)}</td><td>${t.stated_balance ? "$" + escapeHtml(t.stated_balance) : "—"}</td><td>$${escapeHtml(t.payment_amount)}</td><td>${escapeHtml(t.carc_code || "—")}</td><td>${escapeHtml(t.citation)}</td></tr>`
        ).join("");
        showToast(`Reconstructed ${data.timeline.length} timeline events.`);
      } catch (err) {
        showToast(`BLACKBOX error: ${err.message}`);
      }
    });

    // Fetch samples, config & reference datasets
    try {
      const [samplesRes, cfgRes, refRes] = await Promise.all([
        fetch("/api/samples"),
        fetch("/api/config"),
        fetch("/api/reference"),
      ]);
      if (refRes.ok) {
        const refData = await refRes.json();
        const resObj = refData.regulatory_resources || {};
        const allRes = [...(resObj.pennsylvania_resources || []), ...(resObj.federal_resources || [])];
        $("#resourcesList").innerHTML = allRes
          .map(
            (r) => `
              <div class="finding-item sev-low">
                <div class="finding-head">
                  <strong>${escapeHtml(r.name)}</strong>
                  <span class="citation">${escapeHtml(r.statute || "")}</span>
                </div>
                <p style="margin:4px 0;">${escapeHtml(r.purpose || "")}</p>
                <a href="${escapeHtml(r.url)}" target="_blank" rel="noopener noreferrer" style="color:var(--accent);font-size:0.84rem;">${escapeHtml(r.url)}</a>
              </div>
            `
          )
          .join("");

        const areas = (refData.pa_rating_areas && refData.pa_rating_areas.rating_areas) || {};
        $("#ratingAreasList").innerHTML = Object.entries(areas)
          .map(
            ([ra, info]) => `
              <div class="finding-item sev-low">
                <div class="finding-head">
                  <strong>${escapeHtml(ra)}: ${escapeHtml(info.label)}</strong>
                  <span class="citation">${(info.counties || []).length} counties</span>
                </div>
                <div class="hint" style="margin:4px 0;">${(info.counties || []).map(escapeHtml).join(", ")}</div>
              </div>
            `
          )
          .join("");

        const carcs = (refData.carc_rarc && refData.carc_rarc.carc_codes) || {};
        $("#carcRefList").innerHTML = Object.entries(carcs)
          .map(
            ([code, info]) => `
              <div class="finding-item sev-medium">
                <div class="finding-head">
                  <strong>${escapeHtml(code)}</strong>
                  <span class="citation">${escapeHtml(info.strategic_risk || "")}</span>
                </div>
                <div>${escapeHtml(info.label || "")}</div>
                <div class="hint" style="margin:4px 0 0;">${escapeHtml(info.guidance || "")}</div>
              </div>
            `
          )
          .join("");

        const mpfs = (refData.mpfs_benchmarks && refData.mpfs_benchmarks.codes) || {};
        $("#mpfsRefList").innerHTML = Object.entries(mpfs)
          .map(
            ([cpt, info]) => `
              <div class="finding-item sev-low">
                <div class="finding-head">
                  <strong>CPT ${escapeHtml(cpt)}</strong>
                  <span class="citation">$${escapeHtml(info.mpfs_usd)}</span>
                </div>
                <div class="hint" style="margin:0;">${escapeHtml(info.description || "")} (${escapeHtml(info.category || "")})</div>
              </div>
            `
          )
          .join("");
      }
      if (samplesRes.ok) {
        const sData = await samplesRes.json();
        state.samples = sData.cases || [];
        state.sampleCsv = sData.csv || "";
        state.sampleBlackbox = sData.blackbox || null;
        const sel = $("#sampleSelector");
        state.samples.forEach((c, idx) => {
          const opt = document.createElement("option");
          opt.value = String(idx);
          opt.textContent = `${c.case_id}: ${c.label || ""}`;
          sel.appendChild(opt);
        });
      }
      if (cfgRes.ok) {
        const cData = await cfgRes.json();
        $("#yamlConfigView").textContent = JSON.stringify(cData.config, null, 2);
        $("#registeredRulesList").innerHTML = (cData.rules || [])
          .map(
            (r) => `
              <div class="finding-item sev-low">
                <div class="finding-head">
                  <strong>${escapeHtml(r.rule_id)}</strong>
                  <span class="citation">Order #${r.order}</span>
                </div>
                <div class="hint" style="margin:2px 0;">${escapeHtml(r.category)}</div>
                <div>${escapeHtml(r.description)}</div>
              </div>
            `
          )
          .join("");
      }
    } catch (err) {
      showToast(`Startup fetch error: ${err.message}`);
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
