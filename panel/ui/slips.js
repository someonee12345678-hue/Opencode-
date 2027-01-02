(function () {
  "use strict";

  var PRIVACY_OPTIONS = [
    { value: "public", label: "Public" },
    { value: "private", label: "Private" },
    { value: "family", label: "Family" },
    { value: "legal", label: "Legal" }
  ];

  var MISSING_LABELS = {
    goal: "What it will be",
    will_do: "It will do",
    done_when: "It's done when",
    examples: "Example"
  };

  var MAX_EXAMPLES = 10;
  var mountCounter = 0;

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (typeof text === "string") {
      node.textContent = text;
    }
    return node;
  }

  function clearNode(node) {
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function linesFromText(text) {
    var raw = text.split("\n");
    var out = [];
    for (var i = 0; i < raw.length; i += 1) {
      var trimmed = raw[i].trim();
      if (trimmed.length > 0) {
        out.push(trimmed);
      }
    }
    return out;
  }

  function cloneExample(example) {
    var givenRows = [];
    var expectRows = [];
    var gKeys = Object.keys(example.given || {});
    for (var i = 0; i < gKeys.length; i += 1) {
      givenRows.push({ key: gKeys[i], value: String(example.given[gKeys[i]]) });
    }
    var eKeys = Object.keys(example.expect || {});
    for (var j = 0; j < eKeys.length; j += 1) {
      expectRows.push({ key: eKeys[j], value: String(example.expect[eKeys[j]]) });
    }
    if (givenRows.length === 0) {
      givenRows.push({ key: "", value: "" });
    }
    if (expectRows.length === 0) {
      expectRows.push({ key: "", value: "" });
    }
    return {
      given: givenRows,
      press: typeof example.press === "string" ? example.press : "",
      expect: expectRows
    };
  }

  function emptyExampleDraft() {
    return {
      given: [{ key: "", value: "" }],
      press: "",
      expect: [{ key: "", value: "" }]
    };
  }

  function formatLimits(limits) {
    var usd = typeof limits.usd === "number" ? limits.usd.toFixed(2) : "0.25";
    var mins = limits.minutes;
    var rounds = limits.repair_rounds;
    var roundWord = rounds === 1 ? "repair round" : "repair rounds";
    var minWord = mins === 1 ? "minute" : "minutes";
    return "$" + usd + " · " + mins + " " + minWord + " · " + rounds + " " + roundWord;
  }

  function summarizeSlip(slip) {
    var text = slip.goal && slip.goal.trim() ? slip.goal : slip.owner_words;
    var oneLine = String(text || "").replace(/\s+/g, " ").trim();
    if (oneLine.length > 72) {
      return oneLine.slice(0, 69) + "...";
    }
    return oneLine;
  }

  function slipStatusInfo(slip) {
    if (slip.agreed_at) {
      return { text: "Agreed", cls: "status-ok" };
    }
    if (slip.missing && slip.missing.length > 0) {
      return { text: "Needs details", cls: "status-attention" };
    }
    return { text: "Ready to agree", cls: "status-attention" };
  }

  function mount(container, options) {
    if (!container || !options || typeof options.request !== "function") {
      throw new Error("PanelSlips.mount needs a container and a request function.");
    }

    mountCounter += 1;
    var idPrefix = "slip-" + mountCounter + "-";
    var request = options.request;

    var state = {
      busy: false,
      slips: [],
      currentSlip: null,
      currentFingerprint: null,
      currentHistory: [],
      editing: false,
      focusCard: false,
      draft: null,
      createError: "",
      cardMessage: "",
      cardMessageClass: "",
      editError: "",
      listError: ""
    };

    clearNode(container);
    // Stays on the page, so a screen reader hears each change.
    var announce = el("p", "slip-announce");
    announce.setAttribute("role", "status");
    container.appendChild(announce);
    var root = el("div", "slip-root");
    container.appendChild(root);

    // 1. Create form card
    var createCard = el("section", "card slip-create-card");
    var createForm = el("form", "slip-form");
    createForm.noValidate = true;

    var wordsId = idPrefix + "owner-words";
    var wordsLabel = el("label", "slip-label", "What do you want to make?");
    wordsLabel.htmlFor = wordsId;

    var wordsInput = el("textarea", "slip-textarea");
    wordsInput.id = wordsId;
    wordsInput.name = "owner_words";
    wordsInput.rows = 4;

    var privacyFieldset = el("fieldset", "slip-fieldset");
    var privacyLegend = el("legend", "slip-legend", "Who can see this?");
    privacyFieldset.appendChild(privacyLegend);

    var radioGroup = el("div", "slip-radio-group");
    var radioInputs = [];
    for (var i = 0; i < PRIVACY_OPTIONS.length; i += 1) {
      var opt = PRIVACY_OPTIONS[i];
      var optId = idPrefix + "privacy-" + opt.value;
      var radioLabel = el("label", "slip-radio-option");
      radioLabel.htmlFor = optId;

      var radio = el("input", "slip-radio-input");
      radio.type = "radio";
      radio.name = idPrefix + "privacy";
      radio.id = optId;
      radio.value = opt.value;
      radioInputs.push(radio);

      var radioText = el("span", "slip-radio-text", opt.label);
      radioLabel.appendChild(radio);
      radioLabel.appendChild(radioText);
      radioGroup.appendChild(radioLabel);
    }
    privacyFieldset.appendChild(radioGroup);

    var publicNote = el(
      "p",
      "slip-public-note",
      "Jobs made here are public. Anyone can see them."
    );

    var createErrorBox = el("p", "error slip-status");
    createErrorBox.setAttribute("role", "status");
    createErrorBox.setAttribute("aria-live", "polite");
    createErrorBox.hidden = true;

    var createActions = el("div", "actions slip-actions");
    var submitCreateBtn = el("button", "slip-btn-primary", "Make slip");
    submitCreateBtn.type = "submit";
    createActions.appendChild(submitCreateBtn);

    createForm.appendChild(wordsLabel);
    createForm.appendChild(wordsInput);
    createForm.appendChild(privacyFieldset);
    createForm.appendChild(publicNote);
    createForm.appendChild(createErrorBox);
    createForm.appendChild(createActions);
    createCard.appendChild(createForm);
    root.appendChild(createCard);

    // 2. Active slip card container
    var detailMount = el("div", "slip-detail-mount");
    root.appendChild(detailMount);

    // 3. Newest slips list container
    var listSection = el("section", "card slip-list-card");
    var listHeading = el("h2", "slip-section-heading", "Recent slips");
    var listErrorBox = el("p", "error slip-status");
    listErrorBox.setAttribute("role", "status");
    listErrorBox.setAttribute("aria-live", "polite");
    listErrorBox.hidden = true;
    var listItemsBox = el("div", "slip-list");
    listSection.appendChild(listHeading);
    listSection.appendChild(listErrorBox);
    listSection.appendChild(listItemsBox);
    root.appendChild(listSection);

    function getSelectedPrivacy() {
      for (var r = 0; r < radioInputs.length; r += 1) {
        if (radioInputs[r].checked) {
          return radioInputs[r].value;
        }
      }
      return "";
    }

    function clearSelectedPrivacy() {
      for (var r = 0; r < radioInputs.length; r += 1) {
        radioInputs[r].checked = false;
      }
    }

    function isCurrentNewest() {
      if (!state.currentSlip) {
        return false;
      }
      if (!state.currentHistory || state.currentHistory.length === 0) {
        return true;
      }
      var last = state.currentHistory[state.currentHistory.length - 1];
      return last && last.slip && last.slip.job_id === state.currentSlip.job_id;
    }

    function setBusy(flag) {
      state.busy = flag;
      submitCreateBtn.disabled = flag;
      var buttons = root.querySelectorAll("button");
      for (var b = 0; b < buttons.length; b += 1) {
        if (flag) {
          buttons[b].disabled = true;
        }
      }
      if (!flag) {
        // Drawing the card again drops the keyboard's place, so put it back.
        renderDetail(state.focusCard);
        state.focusCard = false;
        renderList();
      }
    }

    function renderCreateFeedback() {
      announce.textContent = "";
      if (state.createError) {
        createErrorBox.textContent = state.createError;
        createErrorBox.hidden = false;
      } else {
        createErrorBox.textContent = "";
        createErrorBox.hidden = true;
      }
      submitCreateBtn.disabled = state.busy;
    }

    function buildDraftFromSlip(slip) {
      var exList = [];
      if (slip.examples && slip.examples.length > 0) {
        for (var i = 0; i < slip.examples.length; i += 1) {
          exList.push(cloneExample(slip.examples[i]));
        }
      } else {
        exList.push(emptyExampleDraft());
      }
      return {
        goal: slip.goal || "",
        will_do: (slip.will_do || []).join("\n"),
        wont_do: (slip.wont_do || []).join("\n"),
        done_when: (slip.done_when || []).join("\n"),
        examples: exList,
        usd: String(slip.limits ? slip.limits.usd : 0.25),
        minutes: String(slip.limits ? slip.limits.minutes : 30),
        repair_rounds: String(slip.limits ? slip.limits.repair_rounds : 2)
      };
    }

    function focusId(id) {
      var node = document.getElementById(idPrefix + id);
      if (node) {
        node.focus();
      }
    }

    function focusError() {
      var node = detailMount.querySelector(".slip-edit-form .slip-status");
      if (node && !node.hidden) {
        node.tabIndex = -1;
        node.focus();
      }
    }

    function renderKvSection(title, rows, keyPlaceholder, valPlaceholder, exIdx, kind) {
      var box = el("div", "slip-kv-section");
      var subHeading = el("h4", "slip-sub-heading", title);
      box.appendChild(subHeading);

      for (var r = 0; r < rows.length; r += 1) {
        (function (rowIndex) {
          var row = rows[rowIndex];
          var rowWrap = el("div", "slip-kv-row");

          var kId = idPrefix + "ex-" + exIdx + "-" + kind + "-k-" + rowIndex;
          var kGroup = el("div", "slip-field");
          var kLabel = el("label", "slip-label", keyPlaceholder);
          kLabel.htmlFor = kId;
          var kInput = el("input", "slip-input");
          kInput.type = "text";
          kInput.id = kId;
          kInput.value = row.key;
          kInput.addEventListener("input", function () {
            row.key = kInput.value;
          });
          kGroup.appendChild(kLabel);
          kGroup.appendChild(kInput);

          var vId = idPrefix + "ex-" + exIdx + "-" + kind + "-v-" + rowIndex;
          var vGroup = el("div", "slip-field");
          var vLabel = el("label", "slip-label", valPlaceholder);
          vLabel.htmlFor = vId;
          var vInput = el("input", "slip-input");
          vInput.type = "text";
          vInput.id = vId;
          vInput.value = row.value;
          vInput.addEventListener("input", function () {
            row.value = vInput.value;
          });
          vGroup.appendChild(vLabel);
          vGroup.appendChild(vInput);

          var rmBtn = el("button", "slip-btn-secondary slip-btn-small", "Remove");
          rmBtn.type = "button";
          rmBtn.disabled = state.busy || rows.length <= 1;
          rmBtn.addEventListener("click", function () {
            if (rows.length > 1) {
              rows.splice(rowIndex, 1);
              renderDetail(false);
              focusId("ex-" + exIdx + "-" + kind + "-k-" + Math.max(0, rowIndex - 1));
            }
          });

          rowWrap.appendChild(kGroup);
          rowWrap.appendChild(vGroup);
          rowWrap.appendChild(rmBtn);
          box.appendChild(rowWrap);
        })(r);
      }

      var addRowBtn = el("button", "slip-btn-secondary slip-btn-small", "Add row");
      addRowBtn.type = "button";
      addRowBtn.disabled = state.busy || rows.length >= 20;
      addRowBtn.addEventListener("click", function () {
        rows.push({ key: "", value: "" });
        renderDetail(false);
        focusId("ex-" + exIdx + "-" + kind + "-k-" + (rows.length - 1));
      });
      box.appendChild(addRowBtn);

      return box;
    }

    function renderChangeForm() {
      var draft = state.draft;
      var form = el("form", "slip-edit-form");
      form.noValidate = true;

      var heading = el("h3", "slip-card-heading", "Change slip");
      form.appendChild(heading);

      var grid = el("div", "slip-form-grid");

      // Goal
      var goalField = el("div", "slip-field slip-field-wide");
      var goalId = idPrefix + "edit-goal";
      var goalLabel = el("label", "slip-label", "What it will be");
      goalLabel.htmlFor = goalId;
      var goalInput = el("input", "slip-input");
      goalInput.type = "text";
      goalInput.id = goalId;
      goalInput.value = draft.goal;
      goalInput.addEventListener("input", function () {
        draft.goal = goalInput.value;
      });
      goalField.appendChild(goalLabel);
      goalField.appendChild(goalInput);
      grid.appendChild(goalField);

      // Lists
      var listDefs = [
        { key: "will_do", label: "It will do (one line per thing)" },
        { key: "wont_do", label: "It won't do (one line per thing)" },
        { key: "done_when", label: "It's done when (one line per thing)" }
      ];
      for (var i = 0; i < listDefs.length; i += 1) {
        (function (def) {
          var field = el("div", "slip-field");
          var fid = idPrefix + "edit-" + def.key;
          var label = el("label", "slip-label", def.label);
          label.htmlFor = fid;
          var area = el("textarea", "slip-textarea");
          area.id = fid;
          area.rows = 4;
          area.value = draft[def.key];
          area.addEventListener("input", function () {
            draft[def.key] = area.value;
          });
          field.appendChild(label);
          field.appendChild(area);
          grid.appendChild(field);
        })(listDefs[i]);
      }

      form.appendChild(grid);

      // Examples
      var exSection = el("div", "slip-examples-editor");
      var exHeader = el("h3", "slip-card-heading", "Examples");
      exSection.appendChild(exHeader);

      for (var e = 0; e < draft.examples.length; e += 1) {
        (function (exIdx) {
          var ex = draft.examples[exIdx];
          var exCard = el("div", "slip-example-box");
          var exTop = el("div", "slip-example-top");
          var exTitle = el("strong", "slip-example-title", "Example " + (exIdx + 1));
          var rmExBtn = el("button", "slip-btn-secondary slip-btn-small", "Remove example");
          rmExBtn.type = "button";
          rmExBtn.disabled = state.busy;
          rmExBtn.addEventListener("click", function () {
            draft.examples.splice(exIdx, 1);
            renderDetail(true);
          });
          exTop.appendChild(exTitle);
          exTop.appendChild(rmExBtn);
          exCard.appendChild(exTop);

          exCard.appendChild(
            renderKvSection(
              "What you type in",
              ex.given,
              "Box label",
              "Value you type",
              exIdx,
              "given"
            )
          );

          var pressField = el("div", "slip-field");
          var pressId = idPrefix + "ex-" + exIdx + "-press";
          var pressLabel = el("label", "slip-label", "The button you press");
          pressLabel.htmlFor = pressId;
          var pressInput = el("input", "slip-input");
          pressInput.type = "text";
          pressInput.id = pressId;
          pressInput.value = ex.press;
          pressInput.addEventListener("input", function () {
            ex.press = pressInput.value;
          });
          pressField.appendChild(pressLabel);
          pressField.appendChild(pressInput);
          exCard.appendChild(pressField);

          exCard.appendChild(
            renderKvSection(
              "What should come out",
              ex.expect,
              "Output label",
              "Expected result",
              exIdx,
              "expect"
            )
          );

          exSection.appendChild(exCard);
        })(e);
      }

      var addExBtn = el("button", "slip-btn-secondary", "Add example");
      addExBtn.type = "button";
      addExBtn.disabled = state.busy || draft.examples.length >= MAX_EXAMPLES;
      addExBtn.addEventListener("click", function () {
        if (draft.examples.length < MAX_EXAMPLES) {
          draft.examples.push(emptyExampleDraft());
          renderDetail(false);
          focusId("ex-" + (draft.examples.length - 1) + "-given-k-0");
        }
      });
      exSection.appendChild(addExBtn);
      form.appendChild(exSection);

      // Limits
      var limitsGrid = el("div", "slip-limits-grid");
      var limitDefs = [
        { key: "usd", label: "Dollar limit (0.01 to 1.00)", step: "0.01" },
        { key: "minutes", label: "Minutes limit (1 to 60)", step: "1" },
        { key: "repair_rounds", label: "Repair rounds (0 to 2)", step: "1" }
      ];
      for (var l = 0; l < limitDefs.length; l += 1) {
        (function (ld) {
          var field = el("div", "slip-field");
          var lid = idPrefix + "limit-" + ld.key;
          var label = el("label", "slip-label", ld.label);
          label.htmlFor = lid;
          var input = el("input", "slip-input");
          input.type = "number";
          input.step = ld.step;
          input.id = lid;
          input.value = draft[ld.key];
          input.addEventListener("input", function () {
            draft[ld.key] = input.value;
          });
          field.appendChild(label);
          field.appendChild(input);
          limitsGrid.appendChild(field);
        })(limitDefs[l]);
      }
      form.appendChild(limitsGrid);

      var editErrorBox = el("p", "error slip-status");
      editErrorBox.setAttribute("role", "status");
      editErrorBox.setAttribute("aria-live", "polite");
      if (state.editError) {
        editErrorBox.textContent = state.editError;
      } else {
        editErrorBox.hidden = true;
      }
      form.appendChild(editErrorBox);

      var editActions = el("div", "actions slip-actions");
      var saveBtn = el("button", "slip-btn-primary", "Save changes");
      saveBtn.type = "submit";
      saveBtn.disabled = state.busy;

      var cancelBtn = el("button", "slip-btn-secondary", "Cancel");
      cancelBtn.type = "button";
      cancelBtn.disabled = state.busy;
      cancelBtn.addEventListener("click", function () {
        state.editing = false;
        state.editError = "";
        renderDetail(true);
      });

      editActions.appendChild(saveBtn);
      editActions.appendChild(cancelBtn);
      form.appendChild(editActions);

      form.addEventListener("submit", function (event) {
        event.preventDefault();
        submitChanges();
      });

      return form;
    }

    function buildChangesPayload() {
      var draft = state.draft;
      var examples = [];
      for (var i = 0; i < draft.examples.length; i += 1) {
        var ex = draft.examples[i];
        var given = Object.create(null);
        var expect = Object.create(null);
        var hasAnyContent = ex.press.trim().length > 0;

        for (var g = 0; g < ex.given.length; g += 1) {
          var gk = ex.given[g].key.trim();
          var gv = ex.given[g].value.trim();
          if (gk || gv) {
            hasAnyContent = true;
          }
          if (gv && !gk) {
            return { error: "Every value you type in needs a box label." };
          }
          if (gk && Object.prototype.hasOwnProperty.call(given, gk)) {
            return { error: "Two boxes in an example have the same label." };
          }
          if (gk) {
            given[gk] = gv;
          }
        }
        for (var e = 0; e < ex.expect.length; e += 1) {
          var ek = ex.expect[e].key.trim();
          var ev = ex.expect[e].value.trim();
          if (ek || ev) {
            hasAnyContent = true;
          }
          if (ev && !ek) {
            return { error: "Every result needs an output label." };
          }
          if (ek && Object.prototype.hasOwnProperty.call(expect, ek)) {
            return { error: "Two results in an example have the same label." };
          }
          if (ek) {
            expect[ek] = ev;
          }
        }

        if (!hasAnyContent) {
          continue;
        }
        if (Object.keys(given).length === 0) {
          return { error: "Each example needs at least one box label under What you type in." };
        }
        if (!ex.press.trim()) {
          return { error: "Each example needs a button name under The button you press." };
        }
        if (Object.keys(expect).length === 0) {
          return { error: "Each example needs at least one row under What should come out." };
        }
        examples.push({
          given: given,
          press: ex.press.trim(),
          expect: expect
        });
      }

      var usd = Number(draft.usd);
      var minutes = Number(draft.minutes);
      var repairRounds = Number(draft.repair_rounds);

      if (!Number.isFinite(usd) || draft.usd.trim() === "") {
        return { error: "Dollar limit must be a number." };
      }
      if (!Number.isInteger(minutes) || draft.minutes.trim() === "") {
        return { error: "Minutes limit must be a whole number." };
      }
      if (!Number.isInteger(repairRounds) || draft.repair_rounds.trim() === "") {
        return { error: "Repair rounds must be a whole number." };
      }

      return {
        changes: {
          goal: draft.goal,
          will_do: linesFromText(draft.will_do),
          wont_do: linesFromText(draft.wont_do),
          done_when: linesFromText(draft.done_when),
          examples: examples,
          limits: {
            usd: usd,
            minutes: minutes,
            repair_rounds: repairRounds
          }
        }
      };
    }

    function submitChanges() {
      if (state.busy || !state.currentSlip) {
        return;
      }
      var built = buildChangesPayload();
      if (built.error) {
        state.editError = built.error;
        renderDetail(false);
        focusError();
        return;
      }

      state.editError = "";
      setBusy(true);
      var targetId = state.currentSlip.job_id;
      request("/v1/slips/" + encodeURIComponent(targetId) + "/change", {
        method: "POST",
        body: { changes: built.changes }
      })
        .then(function (data) {
          state.cardMessage = "";
          state.cardMessageClass = "";
          showSaved(data, state.currentHistory);
          return loadList();
        })
        .catch(function (err) {
          state.editError = err && err.message ? err.message : "Could not save changes.";
        })
        .then(function () {
          setBusy(false);
          focusError();
        });
    }

    function submitAgree() {
      if (state.busy || !state.currentSlip || !state.currentFingerprint) {
        return;
      }
      state.cardMessage = "";
      state.cardMessageClass = "";
      setBusy(true);
      var targetId = state.currentSlip.job_id;
      var seen = state.currentFingerprint;
      request("/v1/slips/" + encodeURIComponent(targetId) + "/agree", {
        method: "POST",
        body: { seen: seen }
      })
        .then(function (data) {
          showSaved(data, state.currentHistory.slice(0, -1));
          announce.textContent = "Agreed. Nothing has been sent or built yet.";
          return loadList();
        })
        .catch(function (err) {
          state.cardMessage = err && err.message ? err.message : "Could not agree to this slip.";
          state.cardMessageClass = "error";
        })
        .then(function () {
          setBusy(false);
        });
    }

    function appendSlipSection(parent, headingText, contentNode) {
      var section = el("div", "slip-block");
      var h = el("h3", "slip-block-heading", headingText);
      section.appendChild(h);
      section.appendChild(contentNode);
      parent.appendChild(section);
    }

    function renderReadList(items, emptyText) {
      if (!items || items.length === 0) {
        return el("p", "slip-empty", emptyText);
      }
      var ul = el("ul", "slip-items");
      for (var i = 0; i < items.length; i += 1) {
        ul.appendChild(el("li", "slip-item", items[i]));
      }
      return ul;
    }

    function renderReadExamples(examples) {
      if (!examples || examples.length === 0) {
        return el("p", "slip-empty", "Not filled in yet.");
      }
      var wrap = el("div", "slip-examples-read");
      for (var i = 0; i < examples.length; i += 1) {
        var ex = examples[i];
        var box = el("div", "slip-example-read");
        var dl = el("dl", "slip-example-dl");

        var gDt = el("dt", "slip-dt", "What you type in");
        var gDd = el("dd", "slip-dd");
        var gKeys = Object.keys(ex.given || {});
        for (var g = 0; g < gKeys.length; g += 1) {
          gDd.appendChild(
            el("div", "slip-kv-line", gKeys[g] + ": " + String(ex.given[gKeys[g]]))
          );
        }
        dl.appendChild(gDt);
        dl.appendChild(gDd);

        dl.appendChild(el("dt", "slip-dt", "The button you press"));
        dl.appendChild(el("dd", "slip-dd", String(ex.press || "")));

        var eDt = el("dt", "slip-dt", "What should come out");
        var eDd = el("dd", "slip-dd");
        var eKeys = Object.keys(ex.expect || {});
        for (var e = 0; e < eKeys.length; e += 1) {
          eDd.appendChild(
            el("div", "slip-kv-line", eKeys[e] + ": " + String(ex.expect[eKeys[e]]))
          );
        }
        dl.appendChild(eDt);
        dl.appendChild(eDd);

        box.appendChild(dl);
        wrap.appendChild(box);
      }
      return wrap;
    }

    function renderDetail(moveFocus) {
      clearNode(detailMount);
      var slip = state.currentSlip;
      if (!slip) {
        return;
      }

      var card = el("section", "card slip-card");
      card.tabIndex = -1;

      var topRow = el("div", "slip-card-top");
      var title = el("h2", "slip-card-title", slip.job_id);
      topRow.appendChild(title);

      var newest = isCurrentNewest();
      if (!newest) {
        var oldBadge = el("span", "status-attention slip-badge", "Earlier version");
        topRow.appendChild(oldBadge);
      }
      card.appendChild(topRow);

      if (!newest && state.currentHistory.length > 0) {
        var newestSlip = state.currentHistory[state.currentHistory.length - 1].slip;
        var banner = el("div", "slip-old-banner");
        banner.appendChild(
          el("p", "slip-old-text", "This slip was replaced by a newer version.")
        );
        var openNewestBtn = el("button", "slip-btn-secondary", "Open newest version");
        openNewestBtn.type = "button";
        openNewestBtn.disabled = state.busy;
        openNewestBtn.addEventListener("click", function () {
          openSlip(newestSlip.job_id);
        });
        banner.appendChild(openNewestBtn);
        card.appendChild(banner);
      }

      if (state.editing && newest) {
        card.appendChild(renderChangeForm());
      } else {
        appendSlipSection(
          card,
          "You said",
          el("p", "slip-verbatim", slip.owner_words)
        );
        appendSlipSection(
          card,
          "What it will be",
          slip.goal ? el("p", "slip-text", slip.goal) : el("p", "slip-empty", "Not filled in yet.")
        );
        appendSlipSection(
          card,
          "It will do",
          renderReadList(slip.will_do, "Not filled in yet.")
        );
        appendSlipSection(
          card,
          "It won't do",
          renderReadList(slip.wont_do, "None listed.")
        );
        appendSlipSection(
          card,
          "It's done when",
          renderReadList(slip.done_when, "Not filled in yet.")
        );
        appendSlipSection(card, "Example", renderReadExamples(slip.examples));
        appendSlipSection(
          card,
          "Limits",
          el("p", "slip-text", formatLimits(slip.limits || {}))
        );

        var missing = slip.missing || [];
        var missingNode;
        if (missing.length === 0) {
          missingNode = el("p", "status-ok slip-text", "Nothing missing.");
        } else {
          var missingNames = [];
          for (var m = 0; m < missing.length; m += 1) {
            missingNames.push(MISSING_LABELS[missing[m]] || missing[m]);
          }
          missingNode = el(
            "p",
            "status-attention slip-text",
            "Still needed: " + missingNames.join(", ") + "."
          );
        }
        appendSlipSection(card, "Still missing", missingNode);

        if (slip.agreed_at) {
          var agreedMsg = el(
            "p",
            "status-ok slip-status",
            "Agreed. Nothing has been sent or built yet."
          );
          agreedMsg.setAttribute("role", "status");
          agreedMsg.setAttribute("aria-live", "polite");
          card.appendChild(agreedMsg);
        } else if (state.cardMessage) {
          var statusMsg = el(
            "p",
            state.cardMessageClass + " slip-status",
            state.cardMessage
          );
          statusMsg.setAttribute("role", "status");
          statusMsg.setAttribute("aria-live", "polite");
          card.appendChild(statusMsg);
        }

        if (newest) {
          var agreeBox = el("div", "slip-agree-box");
          var publicWarning = el("p", "slip-public-warning", "This will be public");
          agreeBox.appendChild(publicWarning);

          var btnRow = el("div", "actions slip-actions");

          var agreeBtn = el("button", "slip-btn-agree", "Agree");
          agreeBtn.type = "button";
          var hasMissing = missing.length > 0 || !slip.examples || slip.examples.length === 0;
          agreeBtn.disabled = state.busy || hasMissing || Boolean(slip.agreed_at);
          agreeBtn.addEventListener("click", function () {
            submitAgree();
          });

          var changeBtn = el("button", "slip-btn-secondary", "Change");
          changeBtn.type = "button";
          changeBtn.disabled = state.busy;
          changeBtn.addEventListener("click", function () {
            state.draft = buildDraftFromSlip(slip);
            state.editing = true;
            state.editError = "";
            renderDetail(true);
          });

          btnRow.appendChild(agreeBtn);
          btnRow.appendChild(changeBtn);
          agreeBox.appendChild(btnRow);
          card.appendChild(agreeBox);
        }
      }

      if (state.currentHistory && state.currentHistory.length > 1) {
        var histBox = el("div", "slip-history");
        histBox.appendChild(el("h3", "slip-block-heading", "Earlier versions"));
        var histList = el("div", "slip-history-list");
        for (var h = 0; h < state.currentHistory.length; h += 1) {
          (function (idx, item) {
            var hSlip = item.slip;
            var isSelected = hSlip.job_id === slip.job_id;
            var isLast = idx === state.currentHistory.length - 1;
            var label = "Version " + (idx + 1) + " · " + hSlip.job_id;
            if (isLast) {
              label += " (newest)";
            }
            var btn = el(
              "button",
              isSelected ? "slip-history-btn slip-history-active" : "slip-history-btn",
              label
            );
            btn.type = "button";
            btn.disabled = state.busy || isSelected;
            btn.addEventListener("click", function () {
              openSlip(hSlip.job_id);
            });
            histList.appendChild(btn);
          })(h, state.currentHistory[h]);
        }
        histBox.appendChild(histList);
        card.appendChild(histBox);
      }

      detailMount.appendChild(card);
      if (moveFocus) {
        card.focus();
      }
    }

    function renderList() {
      clearNode(listItemsBox);
      if (state.listError) {
        listErrorBox.textContent = state.listError;
        listErrorBox.hidden = false;
      } else {
        listErrorBox.textContent = "";
        listErrorBox.hidden = true;
      }

      if (state.slips.length === 0) {
        listItemsBox.appendChild(el("p", "slip-empty", "No slips yet."));
        return;
      }

      for (var i = 0; i < state.slips.length; i += 1) {
        (function (item) {
          var s = item.slip;
          var info = slipStatusInfo(s);
          var btn = el("button", "slip-list-item");
          btn.type = "button";
          btn.disabled = state.busy;

          var head = el("span", "slip-list-head");
          head.appendChild(el("strong", "slip-list-id", s.job_id));
          head.appendChild(el("span", info.cls + " slip-list-state", info.text));

          var preview = el("span", "slip-list-preview", summarizeSlip(s));
          btn.appendChild(head);
          btn.appendChild(preview);

          btn.addEventListener("click", function () {
            openSlip(s.job_id);
          });
          listItemsBox.appendChild(btn);
        })(state.slips[i]);
      }
    }

    function loadList() {
      return request("/v1/slips", { method: "GET" })
        .then(function (data) {
          state.slips = Array.isArray(data && data.slips) ? data.slips : [];
          state.listError = "";
          renderList();
        })
        .catch(function (err) {
          state.listError = err && err.message ? err.message : "Could not load slips.";
          renderList();
        });
    }

    function loadSlip(jobId, moveFocus) {
      return request("/v1/slips/" + encodeURIComponent(jobId), { method: "GET" })
        .then(function (data) {
          state.currentSlip = data.slip;
          state.currentFingerprint = data.fingerprint;
          state.currentHistory = Array.isArray(data.history) ? data.history : [];
          state.editing = false;
          state.draft = null;
          state.editError = "";
          state.cardMessage = "";
          state.focusCard = moveFocus;
        });
    }

    // The answer to a save already holds the slip. Asking for it again could fail
    // and make a saved slip look unsaved.
    function showSaved(data, earlier) {
      state.currentSlip = data.slip;
      state.currentFingerprint = data.fingerprint;
      state.currentHistory = earlier.concat([{ slip: data.slip, fingerprint: data.fingerprint }]);
      state.editing = false;
      state.draft = null;
      state.editError = "";
      state.focusCard = true;
    }

    function unsavedChanges() {
      if (!state.editing) {
        return false;
      }
      state.editError = "Save or cancel these changes first.";
      renderDetail(false);
      focusError();
      return true;
    }

    function openSlip(jobId) {
      if (state.busy || unsavedChanges()) {
        return;
      }
      state.cardMessage = "";
      state.cardMessageClass = "";
      setBusy(true);
      loadSlip(jobId, true)
        .catch(function (err) {
          state.listError = err && err.message ? err.message : "Could not open that slip.";
        })
        .then(function () {
          setBusy(false);
        });
    }

    createForm.addEventListener("submit", function (event) {
      event.preventDefault();
      if (state.busy || unsavedChanges()) {
        return;
      }
      var ownerWords = wordsInput.value;
      var privacy = getSelectedPrivacy();

      if (!ownerWords.trim()) {
        state.createError = "Say what you want to make first.";
        renderCreateFeedback();
        return;
      }
      if (!privacy) {
        state.createError = "Choose public, private, family, or legal first.";
        renderCreateFeedback();
        return;
      }

      state.createError = "";
      state.cardMessage = "";
      state.cardMessageClass = "";
      renderCreateFeedback();
      setBusy(true);

      request("/v1/slips", {
        method: "POST",
        body: { owner_words: ownerWords, privacy: privacy }
      })
        .then(function (data) {
          wordsInput.value = "";
          clearSelectedPrivacy();
          showSaved(data, []);
          return loadList();
        })
        .catch(function (err) {
          state.createError = err && err.message ? err.message : "Could not make the slip.";
          renderCreateFeedback();
        })
        .then(function () {
          setBusy(false);
        });
    });

    loadList();
    return { reload: loadList };
  }

  window.PanelSlips = { mount: mount };
})();
