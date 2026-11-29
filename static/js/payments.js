/**
 * payments.js — DairyTrack Farmer Payment Management
 *
 * Supports:
 *   - Payment period presets: Daily, Weekly, Fortnightly, Monthly, Custom
 *   - Farmer-wise payable summary table (payable, paid, outstanding)
 *   - Record Payment modal with FIFO unpaid collections preview & validation
 *   - Full/Partial payments & multiple payments per period
 *   - Payment History table + Receipt/Allocations detail modal (no deletion)
 */
(function () {
  'use strict';

  var summaryRows = [];
  var historyRows = [];
  var todayStr = '';
  var currentModalOutstanding = 0;
  var currentIdempotencyKey = '';

  function newIdempotencyKey() {
    if (window.crypto && typeof window.crypto.randomUUID === 'function') {
      return window.crypto.randomUUID();
    }
    return 'pay-' + Date.now() + '-' + Math.random().toString(36).slice(2, 10);
  }

  function parseJsonScript(id, fallback) {
    var el = document.getElementById(id);
    if (!el) return fallback;
    try {
      return JSON.parse(el.textContent) || fallback;
    } catch (e) {
      return fallback;
    }
  }

  summaryRows = parseJsonScript('paymentSummaryJson', []);
  historyRows = parseJsonScript('paymentHistoryJson', []);
  todayStr    = parseJsonScript('paymentTodayDateJson', '');

  // -------------------------------------------------------------------------
  // DOM REFERENCES
  // -------------------------------------------------------------------------
  var totalPayableEl     = document.getElementById('summaryTotalPayable');
  var totalPaidEl        = document.getElementById('summaryTotalPaid');
  var totalOutstandingEl = document.getElementById('summaryTotalOutstanding');
  var periodRangeLabel   = document.getElementById('periodRangeLabel');

  var feedbackEl         = document.getElementById('paymentFeedback');
  var feedbackTextEl     = document.getElementById('paymentFeedbackText');
  var feedbackCloseEl    = document.getElementById('paymentFeedbackClose');

  var periodTabBtns      = document.querySelectorAll('.period-tab-btn');
  var periodStartInput   = document.getElementById('periodStartInput');
  var periodEndInput     = document.getElementById('periodEndInput');
  var applyPeriodBtn     = document.getElementById('applyPeriodBtn');

  var summarySearchInput = document.getElementById('summarySearchInput');
  var summaryShowingEl   = document.getElementById('summaryShowingCount');
  var summaryTable       = document.getElementById('summaryTable');
  var summaryTableBody   = document.getElementById('summaryTableBody');
  var summaryEmptyState  = document.getElementById('summaryEmptyState');

  var historySearchInput = document.getElementById('historySearchInput');
  var historyFarmerFilter = document.getElementById('historyFarmerFilter');
  var historyShowingEl   = document.getElementById('historyShowingCount');
  var historyTable       = document.getElementById('historyTable');
  var historyTableBody   = document.getElementById('historyTableBody');
  var historyEmptyState  = document.getElementById('historyEmptyState');

  var recordPaymentBtn   = document.getElementById('recordPaymentBtn');

  // Record Payment Modal
  var paymentFormModal   = document.getElementById('paymentFormModal');
  var paymentForm        = document.getElementById('paymentForm');
  var payFarmerSelect    = document.getElementById('payFarmerSelect');
  var payPeriodStart     = document.getElementById('payPeriodStart');
  var payPeriodEnd       = document.getElementById('payPeriodEnd');
  var unpaidListEl       = document.getElementById('unpaidPreviewList');
  var modalOutstandingEl = document.getElementById('modalOutstandingTotal');
  var payDateInput       = document.getElementById('payDate');
  var payAmountInput     = document.getElementById('payAmount');
  var payMethodSelect    = document.getElementById('payMethod');
  var payRefInput        = document.getElementById('payReference');
  var payNotesInput      = document.getElementById('payNotes');
  var savePaymentBtn     = document.getElementById('savePaymentBtn');

  // Detail Modal
  var detailModal        = document.getElementById('paymentDetailModal');
  var viewPayId          = document.getElementById('viewPayId');
  var viewPayFarmer      = document.getElementById('viewPayFarmer');
  var viewPayDate        = document.getElementById('viewPayDate');
  var viewPayPeriod      = document.getElementById('viewPayPeriod');
  var viewPayMethod      = document.getElementById('viewPayMethod');
  var viewPayReference   = document.getElementById('viewPayReference');
  var viewPayAmount      = document.getElementById('viewPayAmount');
  var viewPayRecordedBy  = document.getElementById('viewPayRecordedBy');
  var viewPayNotes       = document.getElementById('viewPayNotes');
  var viewAllocationsBody = document.getElementById('viewAllocationsBody');

  // -------------------------------------------------------------------------
  // HELPERS
  // -------------------------------------------------------------------------
  function getCsrfToken() {
    var input = document.querySelector('[name=csrfmiddlewaretoken]');
    if (input && input.value) return input.value;
    var match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : '';
  }

  function fmt(num) {
    return Number(num || 0).toFixed(2);
  }

  function escapeHtml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function formatPayCode(id) {
    return 'PAY-' + String(id).padStart(4, '0');
  }

  function showFeedback(msg) {
    if (!feedbackEl || !feedbackTextEl) return;
    feedbackTextEl.textContent = msg;
    feedbackEl.hidden = false;
  }

  function setError(elId, msg) {
    var el = document.getElementById(elId);
    if (el) {
      el.textContent = msg || '';
      var field = el.closest('.form-field');
      if (field) field.classList.toggle('has-error', Boolean(msg));
    }
  }

  function openModal(modal) {
    if (!modal) return;
    modal.hidden = false;
    document.body.style.overflow = 'hidden';
  }

  function closeAllModals() {
    [paymentFormModal, detailModal].forEach(function (m) {
      if (m) m.hidden = true;
    });
    document.body.style.overflow = '';
  }

  document.querySelectorAll('[data-modal-close]').forEach(function (btn) {
    btn.addEventListener('click', closeAllModals);
  });

  [paymentFormModal, detailModal].forEach(function (m) {
    if (m) {
      m.addEventListener('click', function (e) {
        if (e.target === m) closeAllModals();
      });
    }
  });

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') closeAllModals();
  });

  if (feedbackCloseEl) {
    feedbackCloseEl.addEventListener('click', function () {
      if (feedbackEl) feedbackEl.hidden = true;
    });
  }

  // -------------------------------------------------------------------------
  // PERIOD PRESET CALCULATION
  // -------------------------------------------------------------------------
  function toIso(dt) {
    var y = dt.getFullYear();
    var m = String(dt.getMonth() + 1).padStart(2, '0');
    var d = String(dt.getDate()).padStart(2, '0');
    return y + '-' + m + '-' + d;
  }

  function computePresetDates(preset) {
    var base = todayStr ? new Date(todayStr + 'T00:00:00') : new Date();
    var end = toIso(base);
    var start = end;

    if (preset === 'daily') {
      start = end;
    } else if (preset === 'weekly') {
      var w = new Date(base);
      w.setDate(w.getDate() - 6);
      start = toIso(w);
    } else if (preset === 'fortnightly') {
      var f = new Date(base);
      f.setDate(f.getDate() - 14);
      start = toIso(f);
    } else if (preset === 'monthly') {
      var m = new Date(base.getFullYear(), base.getMonth(), 1);
      start = toIso(m);
    }
    return { start: start, end: end };
  }

  function loadSummaryForPeriod(start, end) {
    if (!start || !end) return;
    fetch('/payments-dues/summary/?start=' + encodeURIComponent(start) + '&end=' + encodeURIComponent(end))
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (!data.ok) {
          showFeedback(data.error || 'Could not load payment summary.');
          return;
        }
        summaryRows = data.summary || [];
        if (totalPayableEl) totalPayableEl.textContent = fmt(data.totals.total_payable);
        if (totalPaidEl) totalPaidEl.textContent = fmt(data.totals.total_paid);
        if (totalOutstandingEl) totalOutstandingEl.textContent = fmt(data.totals.total_outstanding);
        if (periodRangeLabel) periodRangeLabel.textContent = 'Period: ' + start + ' to ' + end;
        renderSummary();
      })
      .catch(function () {
        showFeedback('Network error while loading payment summary.');
      });
  }

  periodTabBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      periodTabBtns.forEach(function (b) { b.classList.remove('active'); });
      btn.classList.add('active');
      var preset = btn.getAttribute('data-period');
      if (preset === 'custom') {
        if (periodStartInput) periodStartInput.focus();
        return;
      }
      var range = computePresetDates(preset);
      if (periodStartInput) periodStartInput.value = range.start;
      if (periodEndInput) periodEndInput.value = range.end;
      loadSummaryForPeriod(range.start, range.end);
    });
  });

  if (applyPeriodBtn) {
    applyPeriodBtn.addEventListener('click', function () {
      var s = periodStartInput ? periodStartInput.value : '';
      var e = periodEndInput ? periodEndInput.value : '';
      if (!s || !e || s > e) {
        showFeedback('Please select a valid start and end date.');
        return;
      }
      loadSummaryForPeriod(s, e);
    });
  }

  [periodStartInput, periodEndInput].forEach(function (inp) {
    if (!inp) return;
    inp.addEventListener('change', function () {
      periodTabBtns.forEach(function (b) {
        b.classList.toggle('active', b.getAttribute('data-period') === 'custom');
      });
    });
  });

  // -------------------------------------------------------------------------
  // RENDER SUMMARY TABLE
  // -------------------------------------------------------------------------
  function renderSummary() {
    if (!summaryTableBody) return;
    var q = summarySearchInput ? summarySearchInput.value.trim().toLowerCase() : '';
    var filtered = summaryRows.filter(function (r) {
      if (!q) return true;
      return (
        (r.farmer_name || '').toLowerCase().indexOf(q) !== -1 ||
        (r.farmer_code || '').toLowerCase().indexOf(q) !== -1
      );
    });

    if (summaryShowingEl) {
      summaryShowingEl.textContent = 'Showing ' + filtered.length + ' of ' + summaryRows.length + ' farmers';
    }

    summaryTableBody.innerHTML = '';
    if (filtered.length === 0) {
      if (summaryTable) summaryTable.hidden = true;
      if (summaryEmptyState) summaryEmptyState.hidden = false;
      return;
    }

    if (summaryTable) summaryTable.hidden = false;
    if (summaryEmptyState) summaryEmptyState.hidden = true;

    filtered.forEach(function (r) {
      var tr = document.createElement('tr');
      var out = Number(r.outstanding || 0);
      var statusBadge = out <= 0
        ? '<span class="badge badge-paid">Settled</span>'
        : (Number(r.total_paid || 0) > 0
          ? '<span class="badge badge-morning">Partial</span>'
          : '<span class="badge badge-pending">Due</span>');

      var actionHtml = out > 0
        ? '<button type="button" class="action-btn action-edit" data-pay-farmer="' + r.farmer_id + '"><span>Make Payment</span></button>'
        : '<span style="color:var(--text-muted);font-size:0.8rem;">Settled</span>';

      tr.innerHTML =
        '<td><span class="id-badge">' + escapeHtml(r.farmer_code) + '</span></td>' +
        '<td class="farmer-name-cell">' + escapeHtml(r.farmer_name) + '</td>' +
        '<td>' + Number(r.collection_count || 0) + '</td>' +
        '<td>' + fmt(r.total_litres) + ' L</td>' +
        '<td>' + fmt(r.total_payable) + '</td>' +
        '<td>' + fmt(r.total_paid) + '</td>' +
        '<td><strong style="color:' + (out > 0 ? '#b91c1c' : '#166534') + ';">' + fmt(out) + '</strong></td>' +
        '<td>' + statusBadge + '</td>' +
        '<td class="actions-cell"><div class="row-actions">' + actionHtml + '</div></td>';

      summaryTableBody.appendChild(tr);
    });
  }

  if (summarySearchInput) summarySearchInput.addEventListener('input', renderSummary);

  // -------------------------------------------------------------------------
  // RENDER PAYMENT HISTORY TABLE
  // -------------------------------------------------------------------------
  function renderHistory() {
    if (!historyTableBody) return;
    var q = historySearchInput ? historySearchInput.value.trim().toLowerCase() : '';
    var fid = historyFarmerFilter ? historyFarmerFilter.value : '';

    var filtered = historyRows.filter(function (h) {
      if (fid && String(h.farmer_id) !== String(fid)) return false;
      if (!q) return true;
      return (
        (h.farmer_name || '').toLowerCase().indexOf(q) !== -1 ||
        (h.farmer_code || '').toLowerCase().indexOf(q) !== -1 ||
        (h.reference_number || '').toLowerCase().indexOf(q) !== -1 ||
        formatPayCode(h.db_id).toLowerCase().indexOf(q) !== -1
      );
    });

    if (historyShowingEl) {
      historyShowingEl.textContent = 'Showing ' + filtered.length + ' of ' + historyRows.length + ' payments';
    }

    historyTableBody.innerHTML = '';
    if (filtered.length === 0) {
      if (historyTable) historyTable.hidden = true;
      if (historyEmptyState) historyEmptyState.hidden = false;
      return;
    }

    if (historyTable) historyTable.hidden = false;
    if (historyEmptyState) historyEmptyState.hidden = true;

    filtered.forEach(function (h) {
      var tr = document.createElement('tr');
      tr.innerHTML =
        '<td><span class="id-badge">' + formatPayCode(h.db_id) + '</span></td>' +
        '<td class="date-cell">' + escapeHtml(h.payment_date) + '</td>' +
        '<td class="farmer-name-cell">' + escapeHtml(h.farmer_name) + ' <small style="color:var(--text-muted);">(' + escapeHtml(h.farmer_code) + ')</small></td>' +
        '<td class="date-cell">' + escapeHtml(h.period_start) + ' → ' + escapeHtml(h.period_end) + '</td>' +
        '<td><span class="badge badge-paid">' + escapeHtml(h.payment_method) + '</span></td>' +
        '<td>' + (h.reference_number ? escapeHtml(h.reference_number) : '—') + '</td>' +
        '<td class="amount-cell"><strong>' + fmt(h.total_amount) + '</strong></td>' +
        '<td>' + escapeHtml(h.recorded_by_name) + '</td>' +
        '<td class="actions-cell"><div class="row-actions">' +
          '<button type="button" class="action-btn action-view" data-view-payment="' + h.db_id + '"><span>View</span></button>' +
        '</div></td>';
      historyTableBody.appendChild(tr);
    });
  }

  if (historySearchInput) historySearchInput.addEventListener('input', renderHistory);
  if (historyFarmerFilter) historyFarmerFilter.addEventListener('change', renderHistory);

  // -------------------------------------------------------------------------
  // RECORD PAYMENT MODAL + UNPAID COLLECTIONS PREVIEW
  // -------------------------------------------------------------------------
  function fetchFarmerUnpaidCollections(farmerId, start, end, autoFillAmount) {
    if (!farmerId || !start || !end) {
      currentModalOutstanding = 0;
      if (modalOutstandingEl) modalOutstandingEl.textContent = 'NPR 0.00';
      if (unpaidListEl) unpaidListEl.innerHTML = '<span style="color:var(--text-muted);">Select a farmer and valid period to load unpaid collections.</span>';
      return;
    }

    if (unpaidListEl) unpaidListEl.innerHTML = '<span style="color:var(--text-muted);">Loading unpaid collections...</span>';

    fetch('/payments-dues/farmer/' + encodeURIComponent(farmerId) + '/payable/?start=' + encodeURIComponent(start) + '&end=' + encodeURIComponent(end))
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (!data.ok) {
          currentModalOutstanding = 0;
          if (modalOutstandingEl) modalOutstandingEl.textContent = 'NPR 0.00';
          if (unpaidListEl) unpaidListEl.innerHTML = '<span style="color:#b91c1c;">' + escapeHtml(data.error || 'Error loading collections') + '</span>';
          return;
        }
        var cols = data.collections || [];
        currentModalOutstanding = Number(data.total_outstanding || 0);
        if (modalOutstandingEl) modalOutstandingEl.textContent = 'NPR ' + fmt(currentModalOutstanding);

        if (autoFillAmount && payAmountInput) {
          payAmountInput.value = currentModalOutstanding > 0 ? fmt(currentModalOutstanding) : '';
        }

        if (cols.length === 0) {
          if (unpaidListEl) unpaidListEl.innerHTML = '<span style="color:var(--text-muted);">No unpaid collections in this period.</span>';
          return;
        }

        var html = '';
        cols.forEach(function (c) {
          html +=
            '<div class="unpaid-preview-item">' +
              '<div class="unpaid-preview-top">' +
                '<span><strong>' + escapeHtml(c.collection_code) + '</strong> · ' + escapeHtml(c.collection_date) + ' (' + escapeHtml(c.session) + ', ' + fmt(c.quantity) + 'L)</span>' +
                '<span>Due: <strong>NPR ' + fmt(c.outstanding) + '</strong></span>' +
              '</div>' +
              '<div class="unpaid-breakdown">' +
                (c.applied_fat != null ? 'Fat: ' + Number(c.applied_fat).toFixed(2) + '%' : '') +
                (c.applied_snf != null ? ' | SNF: ' + Number(c.applied_snf).toFixed(2) + '%' : '') +
                (c.rate_per_litre != null ? ' | Rate/L: NPR ' + fmt(c.rate_per_litre) : '') +
                ' | Qty: ' + fmt(c.quantity) + 'L → Total: NPR ' + fmt(c.total_amount) +
              '</div>' +
            '</div>';
        });
        if (unpaidListEl) unpaidListEl.innerHTML = html;
      })
      .catch(function () {
        if (unpaidListEl) unpaidListEl.innerHTML = '<span style="color:#b91c1c;">Network error loading collections.</span>';
      });
  }

  if (payDateInput && todayStr) {
    payDateInput.max = todayStr;
  }

  function validatePaymentDateValue(pDate) {
    if (!pDate) return 'Payment date is required.';
    if (todayStr && pDate > todayStr) {
      return 'Payment date cannot be in the future. Please select today (' + todayStr + ') or an earlier date.';
    }
    return '';
  }

  if (payDateInput) {
    payDateInput.addEventListener('change', function () {
      setError('payDateError', validatePaymentDateValue(payDateInput.value));
    });
    payDateInput.addEventListener('input', function () {
      var msg = validatePaymentDateValue(payDateInput.value);
      setError('payDateError', msg && payDateInput.value ? msg : '');
    });
  }

  function openRecordPaymentModal(preselectFarmerId) {
    if (paymentForm) paymentForm.reset();
    currentIdempotencyKey = newIdempotencyKey();
    setError('payFarmerError', '');
    setError('payDateError', '');
    setError('payAmountError', '');

    var s = periodStartInput ? periodStartInput.value : '';
    var e = periodEndInput ? periodEndInput.value : '';
    if (payPeriodStart) payPeriodStart.value = s;
    if (payPeriodEnd) payPeriodEnd.value = e;
    if (payDateInput) {
      if (todayStr) payDateInput.max = todayStr;
      payDateInput.value = todayStr;
    }

    if (preselectFarmerId && payFarmerSelect) {
      payFarmerSelect.value = String(preselectFarmerId);
      fetchFarmerUnpaidCollections(preselectFarmerId, s, e, true);
    } else {
      fetchFarmerUnpaidCollections('', s, e, false);
    }
    openModal(paymentFormModal);
  }

  if (recordPaymentBtn) {
    recordPaymentBtn.addEventListener('click', function () {
      openRecordPaymentModal(null);
    });
  }

  if (summaryTableBody) {
    summaryTableBody.addEventListener('click', function (e) {
      var btn = e.target.closest('button[data-pay-farmer]');
      if (!btn) return;
      var farmerId = btn.getAttribute('data-pay-farmer');
      openRecordPaymentModal(farmerId);
    });
  }

  [payFarmerSelect, payPeriodStart, payPeriodEnd].forEach(function (el) {
    if (!el) return;
    el.addEventListener('change', function () {
      var fid = payFarmerSelect ? payFarmerSelect.value : '';
      var s = payPeriodStart ? payPeriodStart.value : '';
      var e = payPeriodEnd ? payPeriodEnd.value : '';
      fetchFarmerUnpaidCollections(fid, s, e, el === payFarmerSelect);
    });
  });

  if (paymentForm) {
    paymentForm.addEventListener('submit', function (e) {
      e.preventDefault();
      var farmerId = payFarmerSelect ? payFarmerSelect.value : '';
      var pStart   = payPeriodStart ? payPeriodStart.value : '';
      var pEnd     = payPeriodEnd ? payPeriodEnd.value : '';
      var pDate    = payDateInput ? payDateInput.value : '';
      var amount   = parseFloat(payAmountInput ? payAmountInput.value : '');
      var method   = payMethodSelect ? payMethodSelect.value : 'Cash';
      var refNo    = payRefInput ? payRefInput.value.trim() : '';
      var notes    = payNotesInput ? payNotesInput.value.trim() : '';

      var valid = true;
      setError('payFarmerError', '');
      setError('payDateError', '');
      setError('payAmountError', '');

      if (!farmerId) {
        setError('payFarmerError', 'Please select a farmer.');
        valid = false;
      }
      var payDateErr = validatePaymentDateValue(pDate);
      if (payDateErr) {
        setError('payDateError', payDateErr);
        valid = false;
      }
      if (!pStart || !pEnd || pStart > pEnd) {
        setError('payAmountError', 'Invalid payment period dates.');
        valid = false;
      }
      if (isNaN(amount) || amount <= 0) {
        setError('payAmountError', 'Enter a valid payment amount greater than 0.');
        valid = false;
      } else if (currentModalOutstanding <= 0) {
        setError('payAmountError', 'No unpaid collections available for this farmer in the selected period.');
        valid = false;
      } else if (amount > currentModalOutstanding + 0.0001) {
        setError('payAmountError', 'Payment amount cannot exceed outstanding balance (NPR ' + fmt(currentModalOutstanding) + ').');
        valid = false;
      }

      if (!valid) return;

      var body = new URLSearchParams();
      body.append('farmer_id', farmerId);
      body.append('payment_date', pDate);
      body.append('period_start', pStart);
      body.append('period_end', pEnd);
      body.append('total_amount', amount.toFixed(2));
      body.append('payment_method', method);
      body.append('reference_number', refNo);
      body.append('notes', notes);
      if (currentIdempotencyKey) {
        body.append('idempotency_key', currentIdempotencyKey);
      }

      if (savePaymentBtn) savePaymentBtn.disabled = true;
      fetch('/payments-dues/add/', {
        method: 'POST',
        headers: { 'X-CSRFToken': getCsrfToken() },
        body: body
      })
        .then(function (r) { return r.json(); })
        .then(function (data) {
          if (savePaymentBtn) savePaymentBtn.disabled = false;
          if (!data.ok) {
            setError(data.field === 'payment_date' ? 'payDateError' : 'payAmountError', data.error || 'Could not record payment.');
            return;
          }
          if (data.payment) {
            historyRows.unshift(data.payment);
          }
          currentIdempotencyKey = '';
          closeAllModals();
          renderHistory();
          var curStart = periodStartInput ? periodStartInput.value : pStart;
          var curEnd = periodEndInput ? periodEndInput.value : pEnd;
          loadSummaryForPeriod(curStart, curEnd);
          showFeedback('Payment ' + formatPayCode(data.payment.db_id) + ' of NPR ' + fmt(data.payment.total_amount) + ' recorded across ' + data.allocations_count + ' collection(s).');
        })
        .catch(function () {
          if (savePaymentBtn) savePaymentBtn.disabled = false;
          setError('payAmountError', 'Network error while recording payment.');
        });
    });
  }

  // -------------------------------------------------------------------------
  // VIEW PAYMENT DETAIL & ALLOCATIONS
  // -------------------------------------------------------------------------
  if (historyTableBody) {
    historyTableBody.addEventListener('click', function (e) {
      var btn = e.target.closest('button[data-view-payment]');
      if (!btn) return;
      var paymentId = btn.getAttribute('data-view-payment');

      fetch('/payments-dues/' + encodeURIComponent(paymentId) + '/detail/')
        .then(function (r) { return r.json(); })
        .then(function (data) {
          if (!data.ok) {
            showFeedback(data.error || 'Could not load payment details.');
            return;
          }
          var p = data.payment;
          var allocs = data.allocations || [];

          if (viewPayId) viewPayId.textContent = formatPayCode(p.db_id);
          if (viewPayFarmer) viewPayFarmer.textContent = p.farmer_name + ' (' + p.farmer_code + ')';
          if (viewPayDate) viewPayDate.textContent = p.payment_date;
          if (viewPayPeriod) viewPayPeriod.textContent = p.period_start + ' to ' + p.period_end;
          if (viewPayMethod) viewPayMethod.textContent = p.payment_method;
          if (viewPayReference) viewPayReference.textContent = p.reference_number || '—';
          if (viewPayAmount) viewPayAmount.textContent = 'NPR ' + fmt(p.total_amount);
          if (viewPayRecordedBy) viewPayRecordedBy.textContent = p.recorded_by_name;
          if (viewPayNotes) viewPayNotes.textContent = p.notes || '—';

          if (viewAllocationsBody) {
            viewAllocationsBody.innerHTML = '';
            allocs.forEach(function (a) {
              var tr = document.createElement('tr');
              tr.innerHTML =
                '<td><span class="id-badge">' + escapeHtml(a.collection_code) + '</span></td>' +
                '<td>' + escapeHtml(a.collection_date) + '</td>' +
                '<td>' + escapeHtml(a.session) + '</td>' +
                '<td>NPR ' + fmt(a.collection_total) + '</td>' +
                '<td><strong>NPR ' + fmt(a.allocated_amount) + '</strong></td>';
              viewAllocationsBody.appendChild(tr);
            });
          }

          openModal(detailModal);
        })
        .catch(function () {
          showFeedback('Network error while loading payment details.');
        });
    });
  }

  // Initial render
  renderSummary();
  renderHistory();
})();

