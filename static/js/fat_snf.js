/**
 * fat_snf.js — DairyTrack Fat & SNF Quality Testing + Rate Settings Script
 */
(function () {
  'use strict';

  var tests = [];
  var dataEl = document.getElementById('qualityTestsJson');
  if (dataEl) {
    try {
      tests = JSON.parse(dataEl.textContent) || [];
    } catch (e) {
      tests = [];
    }
  }

  // Active milk rates for Rate/L calculation
  var activeFatRate = 0, activeSnfRate = 0;
  var rateDataEl = document.getElementById('activeRateJson');
  if (rateDataEl) {
    try {
      var rateData = JSON.parse(rateDataEl.textContent);
      activeFatRate = Number(rateData.fat_unit_rate) || 0;
      activeSnfRate = Number(rateData.snf_unit_rate) || 0;
    } catch (e) { /* use defaults */ }
  }

  var pendingDeleteId = null;

  var searchInput       = document.getElementById('testSearchInput');
  var testsTable        = document.getElementById('testsTable');
  var testsTableBody    = document.getElementById('testsTableBody');
  var emptyState        = document.getElementById('testsEmptyState');
  var showingCountEl    = document.getElementById('testsShowingCount');
  var totalTestsEl      = document.getElementById('totalTestsCount');
  var feedbackEl        = document.getElementById('testFeedback');
  var feedbackTextEl    = document.getElementById('testFeedbackText');
  var feedbackCloseEl   = document.getElementById('testFeedbackClose');

  var addTestBtn        = document.getElementById('addTestBtn');
  var openRateModalBtn  = document.getElementById('openRateModalBtn');

  var testModal         = document.getElementById('testFormModal');
  var testForm          = document.getElementById('testForm');
  var farmerSel         = document.getElementById('testFarmerSelect');
  var dateTimeInput     = document.getElementById('testDateTime');
  var methodDirect      = document.getElementById('methodDirect');
  var methodLacto       = document.getElementById('methodLacto');
  var fatInput          = document.getElementById('testFat');
  var snfInput          = document.getElementById('testSnf');
  var clrInput          = document.getElementById('testClr');
  var directSnfGroup    = document.getElementById('directSnfGroup');
  var lactoClrGroup     = document.getElementById('lactoClrGroup');
  var calcSnfPreview    = document.getElementById('calculatedSnfPreview');
  var saveTestBtn       = document.getElementById('saveTestBtn');

  var rateModal         = document.getElementById('rateFormModal');
  var rateForm          = document.getElementById('rateForm');
  var fatUnitRateInput  = document.getElementById('fatUnitRate');
  var snfUnitRateInput  = document.getElementById('snfUnitRate');
  var effectiveFromInput = document.getElementById('rateEffectiveFrom');
  var saveRateBtn       = document.getElementById('saveRateBtn');

  var deleteModal       = document.getElementById('testDeleteModal');
  var deleteFarmerEl    = document.getElementById('deleteTestFarmer');
  var confirmDeleteBtn  = document.getElementById('confirmDeleteTestBtn');

  function getCsrfToken() {
    var input = document.querySelector('[name=csrfmiddlewaretoken]');
    if (input && input.value) return input.value;
    var match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : '';
  }

  function showFeedback(msg) {
    if (!feedbackEl || !feedbackTextEl) return;
    feedbackTextEl.textContent = msg;
    feedbackEl.hidden = false;
  }

  function setError(elId, msg) {
    var el = document.getElementById(elId);
    if (el) el.textContent = msg || '';
  }

  function openModal(m) {
    if (!m) return;
    m.hidden = false;
    document.body.style.overflow = 'hidden';
  }

  function closeAllModals() {
    [testModal, rateModal, deleteModal].forEach(function (m) {
      if (m) m.hidden = true;
    });
    document.body.style.overflow = '';
  }

  document.querySelectorAll('[data-modal-close]').forEach(function (btn) {
    btn.addEventListener('click', closeAllModals);
  });

  [testModal, rateModal, deleteModal].forEach(function (m) {
    if (m) {
      m.addEventListener('click', function (e) {
        if (e.target === m) closeAllModals();
      });
    }
  });

  if (feedbackCloseEl) {
    feedbackCloseEl.addEventListener('click', function () {
      if (feedbackEl) feedbackEl.hidden = true;
    });
  }

  function toggleMethodFields() {
    var isLacto = methodLacto && methodLacto.checked;
    if (directSnfGroup) directSnfGroup.hidden = isLacto;
    if (lactoClrGroup) lactoClrGroup.hidden = !isLacto;
    updateSnfPreview();
  }

  function roundHalfUp2(val) {
    return Math.round((val + Number.EPSILON) * 100) / 100;
  }

  function updateSnfPreview() {
    if (!calcSnfPreview || !methodLacto || !methodLacto.checked) return;
    var fat = parseFloat(fatInput ? fatInput.value : '');
    var clr = parseFloat(clrInput ? clrInput.value : '');
    if (isNaN(fat) || isNaN(clr)) {
      calcSnfPreview.textContent = '--';
      return;
    }
    // Formula: SNF = (CLR / 4) + (0.21 * Fat) + 0.36
    var snf = (clr / 4) + (0.21 * fat) + 0.36;
    calcSnfPreview.textContent = roundHalfUp2(snf).toFixed(2);
  }

  if (methodDirect) methodDirect.addEventListener('change', toggleMethodFields);
  if (methodLacto) methodLacto.addEventListener('change', toggleMethodFields);
  if (fatInput) fatInput.addEventListener('input', updateSnfPreview);
  if (clrInput) clrInput.addEventListener('input', updateSnfPreview);

  function renderTests() {
    if (!testsTableBody) return;
    var q = searchInput ? searchInput.value.trim().toLowerCase() : '';
    var filtered = tests.filter(function (t) {
      if (!q) return true;
      return (
        (t.farmer_name || '').toLowerCase().indexOf(q) !== -1 ||
        (t.farmer_code || '').toLowerCase().indexOf(q) !== -1
      );
    });

    if (totalTestsEl) totalTestsEl.textContent = String(tests.length);
    if (showingCountEl) {
      showingCountEl.textContent = 'Showing ' + filtered.length + ' of ' + tests.length + ' tests';
    }

    testsTableBody.innerHTML = '';
    if (filtered.length === 0) {
      if (testsTable) testsTable.hidden = true;
      if (emptyState) emptyState.hidden = false;
      return;
    }

    if (testsTable) testsTable.hidden = false;
    if (emptyState) emptyState.hidden = true;

    filtered.forEach(function (t) {
      var tr = document.createElement('tr');
      var methodLabel = t.entry_method === 'LACTO_CALC' ? 'Manual Lactometer' : 'Digital Analyzer';
      var methodCls   = t.entry_method === 'LACTO_CALC' ? 'badge-evening' : 'badge-morning';
      var dt          = (t.tested_at || '').replace('T', ' ').slice(0, 16);

      tr.innerHTML =
        '<td class="farmer-name-cell">' + (t.farmer_name || '') + ' <small style="color:var(--text-muted);">(' + (t.farmer_code || '') + ')</small></td>' +
        '<td class="date-cell">' + dt + '</td>' +
        '<td><span class="badge ' + methodCls + '">' + methodLabel + '</span></td>' +
        '<td>' + Number(t.fat).toFixed(2) + '%</td>' +
        '<td><strong>' + Number(t.snf).toFixed(2) + '%</strong></td>' +
        '<td>' + (t.clr !== null && t.clr !== undefined ? Number(t.clr).toFixed(2) : '—') + '</td>' +
        '<td><strong>' + ((activeFatRate > 0 || activeSnfRate > 0)
          ? (Number(t.fat) * activeFatRate + Number(t.snf) * activeSnfRate).toFixed(2)
          : '—') + '</strong></td>' +
        '<td class="actions-cell"><div class="row-actions">' +
          '<button type="button" class="action-btn action-delete" data-action="delete" data-id="' + t.db_id + '"><span>Delete</span></button>' +
        '</div></td>';

      testsTableBody.appendChild(tr);
    });
  }

  if (searchInput) searchInput.addEventListener('input', renderTests);

  if (addTestBtn) {
    addTestBtn.addEventListener('click', function () {
      if (testForm) testForm.reset();
      if (methodDirect) methodDirect.checked = true;
      toggleMethodFields();
      ['testFarmerError', 'testDateTimeError', 'testFatError', 'testSnfError', 'testClrError'].forEach(function (id) {
        setError(id, '');
      });
      openModal(testModal);
    });
  }

  if (openRateModalBtn) {
    openRateModalBtn.addEventListener('click', function () {
      ['fatUnitRateError', 'snfUnitRateError', 'rateEffectiveFromError'].forEach(function (id) {
        setError(id, '');
      });
      openModal(rateModal);
    });
  }

  if (testsTableBody) {
    testsTableBody.addEventListener('click', function (e) {
      var btn = e.target.closest('button[data-action="delete"]');
      if (!btn) return;
      var id = parseInt(btn.getAttribute('data-id'), 10);
      var item = tests.find(function (t) { return t.db_id === id; });
      if (!item) return;
      pendingDeleteId = id;
      if (deleteFarmerEl) deleteFarmerEl.textContent = item.farmer_name;
      openModal(deleteModal);
    });
  }

  if (confirmDeleteBtn) {
    confirmDeleteBtn.addEventListener('click', function () {
      if (!pendingDeleteId) return;
      confirmDeleteBtn.disabled = true;
      fetch('/fat-snf-test/' + pendingDeleteId + '/delete/', {
        method: 'POST',
        headers: { 'X-CSRFToken': getCsrfToken() }
      })
        .then(function (r) { return r.json(); })
        .then(function (data) {
          confirmDeleteBtn.disabled = false;
          if (!data.ok) {
            closeAllModals();
            showFeedback(data.error || 'Could not delete quality test.');
            return;
          }
          tests = tests.filter(function (t) { return t.db_id !== pendingDeleteId; });
          pendingDeleteId = null;
          closeAllModals();
          renderTests();
          showFeedback('Quality test deleted.');
        })
        .catch(function () {
          confirmDeleteBtn.disabled = false;
          closeAllModals();
          showFeedback('Network error while deleting quality test.');
        });
    });
  }

  if (testForm) {
    testForm.addEventListener('submit', function (e) {
      e.preventDefault();
      var farmerId = farmerSel ? farmerSel.value : '';
      var testedAt = dateTimeInput ? dateTimeInput.value : '';
      var method   = methodLacto && methodLacto.checked ? 'LACTO_CALC' : 'DIRECT_SNF';
      var fat      = parseFloat(fatInput ? fatInput.value : '');
      var snf      = parseFloat(snfInput ? snfInput.value : '');
      var clr      = parseFloat(clrInput ? clrInput.value : '');

      var valid = true;
      setError('testFarmerError', '');
      setError('testDateTimeError', '');
      setError('testFatError', '');
      setError('testSnfError', '');
      setError('testClrError', '');

      if (!farmerId) { setError('testFarmerError', 'Please select a farmer.'); valid = false; }
      if (!testedAt) { setError('testDateTimeError', 'Date and time are required.'); valid = false; }
      if (isNaN(fat) || fat < 2 || fat > 12) { setError('testFatError', 'Fat must be between 2% and 12%.'); valid = false; }

      if (method === 'DIRECT_SNF') {
        if (isNaN(snf) || snf < 6 || snf > 11) { setError('testSnfError', 'SNF must be between 6% and 11%.'); valid = false; }
      } else {
        if (isNaN(clr) || clr < 20 || clr > 35) { setError('testClrError', 'CLR must be between 20 and 35.'); valid = false; }
      }

      if (!valid) return;

      var body = new URLSearchParams();
      body.append('farmer_id', farmerId);
      body.append('tested_at', testedAt);
      body.append('entry_method', method);
      body.append('fat', String(fat));
      if (method === 'DIRECT_SNF') body.append('snf', String(snf));
      else body.append('clr', String(clr));

      if (saveTestBtn) saveTestBtn.disabled = true;
      fetch('/fat-snf-test/add/', {
        method: 'POST',
        headers: { 'X-CSRFToken': getCsrfToken() },
        body: body
      })
        .then(function (r) { return r.json(); })
        .then(function (data) {
          if (saveTestBtn) saveTestBtn.disabled = false;
          if (!data.ok) {
            setError('testFatError', data.error || 'Failed to save quality test.');
            return;
          }
          window.location.reload();
        })
        .catch(function () {
          if (saveTestBtn) saveTestBtn.disabled = false;
          setError('testFatError', 'Network error while saving quality test.');
        });
    });
  }

  if (rateForm) {
    rateForm.addEventListener('submit', function (e) {
      e.preventDefault();
      var fur = parseFloat(fatUnitRateInput ? fatUnitRateInput.value : '');
      var sur = parseFloat(snfUnitRateInput ? snfUnitRateInput.value : '');
      var eff = effectiveFromInput ? effectiveFromInput.value : '';

      var valid = true;
      setError('fatUnitRateError', '');
      setError('snfUnitRateError', '');
      setError('rateEffectiveFromError', '');

      if (isNaN(fur) || fur <= 0) { setError('fatUnitRateError', 'Fat unit rate must be greater than 0.'); valid = false; }
      if (isNaN(sur) || sur <= 0) { setError('snfUnitRateError', 'SNF unit rate must be greater than 0.'); valid = false; }
      if (!eff) { setError('rateEffectiveFromError', 'Effective date is required.'); valid = false; }
      if (!valid) return;

      var body = new URLSearchParams();
      body.append('fat_unit_rate', String(fur));
      body.append('snf_unit_rate', String(sur));
      body.append('effective_from', eff);

      if (saveRateBtn) saveRateBtn.disabled = true;
      fetch('/rates/set/', {
        method: 'POST',
        headers: { 'X-CSRFToken': getCsrfToken() },
        body: body
      })
        .then(function (r) { return r.json(); })
        .then(function (data) {
          if (saveRateBtn) saveRateBtn.disabled = false;
          if (!data.ok) {
            setError('fatUnitRateError', data.error || 'Could not save rate.');
            return;
          }
          window.location.reload();
        })
        .catch(function () {
          if (saveRateBtn) saveRateBtn.disabled = false;
          setError('fatUnitRateError', 'Network error while saving rate.');
        });
    });
  }

  renderTests();
})();

