/**
 * reports.js — DairyTrack Reports & Analytics Frontend Controller
 *
 * Manages:
 *   - Switching across all 9 report categories
 *   - Historical date range & farmer filtering
 *   - Dynamic KPI summary cards, Chart.js graphs, Morning vs Evening comparison
 *   - Multi-section report tables with status badges and total rows
 *   - Synchronized CSV export, PDF export, and Print layout
 */
(function () {
  'use strict';

  function readJsonScript(id, fallback) {
    var el = document.getElementById(id);
    if (!el) return fallback;
    try {
      return JSON.parse(el.textContent);
    } catch (e) {
      return fallback;
    }
  }

  var initialReport = readJsonScript('initialReportJson', null);
  var defaultDates  = readJsonScript('reportsDatesJson', { today: '', week_start: '', month_start: '' });

  var categoryBar       = document.getElementById('reportCategoryBar');
  var categoryPills     = document.querySelectorAll('.report-category-pill');
  var reportTypeSelect  = document.getElementById('reportTypeSelect');
  var startGroup        = document.getElementById('reportStartGroup');
  var startDateInput    = document.getElementById('reportStartDate');
  var endDateInput      = document.getElementById('reportEndDate');
  var endDateLabel      = document.getElementById('reportEndDateLabel');
  var farmerSelect      = document.getElementById('reportFarmerSelect');
  var generateBtn       = document.getElementById('generateReportBtn');
  var presetBtns        = document.querySelectorAll('.btn-xs-preset');

  var printBtn          = document.getElementById('printReportBtn');
  var exportCsvLink     = document.getElementById('exportCsvLink');
  var exportPdfLink     = document.getElementById('exportPdfLink');

  var alertBox          = document.getElementById('reportAlert');
  var alertText         = document.getElementById('reportAlertText');
  var alertClose        = document.getElementById('reportAlertClose');

  var activeTitleEl     = document.getElementById('activeReportTitle');
  var activeSubtitleEl  = document.getElementById('activeReportSubtitle');
  var metaNotesEl       = document.getElementById('reportMetaNotes');
  var printTitleEl      = document.getElementById('printReportTitle');
  var printMetaEl       = document.getElementById('printReportMeta');

  var cardsGridEl       = document.getElementById('reportSummaryCards');
  var visualSectionEl   = document.getElementById('reportVisualSection');
  var chartTitleEl      = document.getElementById('reportChartTitle');
  var chartSubtitleEl   = document.getElementById('reportChartSubtitle');
  var chartCanvasEl     = document.getElementById('reportMainChart');
  var comparisonCardEl  = document.getElementById('reportComparisonCard');
  var comparisonBodyEl  = document.getElementById('reportComparisonBody');
  var sectionsEl        = document.getElementById('reportSectionsContainer');

  var chartInstance = null;

  function escapeHtml(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function showAlert(msg) {
    if (!alertBox || !alertText) return;
    alertText.textContent = msg;
    alertBox.hidden = false;
  }

  function hideAlert() {
    if (alertBox) alertBox.hidden = true;
  }

  if (alertClose) alertClose.addEventListener('click', hideAlert);

  function buildQueryString() {
    var report = reportTypeSelect ? reportTypeSelect.value : 'daily_collection';
    var start  = startDateInput ? startDateInput.value : '';
    var end    = endDateInput ? endDateInput.value : '';
    var fid    = farmerSelect ? farmerSelect.value : '';
    var params = new URLSearchParams();
    params.set('report', report);
    if (start) params.set('start', start);
    if (end) params.set('end', end);
    if (fid) params.set('farmer_id', fid);
    return params.toString();
  }

  function updateExportLinks() {
    var qs = buildQueryString();
    if (exportCsvLink) exportCsvLink.href = '/reports/export/csv/?' + qs;
    if (exportPdfLink) exportPdfLink.href = '/reports/export/pdf/?' + qs;
  }

  function syncCategorySelection(reportType, adjustDates) {
    if (reportTypeSelect) reportTypeSelect.value = reportType;
    categoryPills.forEach(function (pill) {
      var active = pill.getAttribute('data-report-type') === reportType;
      pill.classList.toggle('active', active);
      pill.setAttribute('aria-selected', active ? 'true' : 'false');
    });

    if (endDateLabel) {
      endDateLabel.textContent = reportType === 'outstanding_dues' ? 'As of Date' : 'End Date';
    }
    if (startGroup) {
      startGroup.style.opacity = reportType === 'outstanding_dues' ? '0.6' : '1';
    }

    if (adjustDates && defaultDates.today) {
      if (reportType === 'daily_collection') {
        if (startDateInput) startDateInput.value = defaultDates.today;
        if (endDateInput) endDateInput.value = defaultDates.today;
      } else if (reportType === 'weekly_collection') {
        if (startDateInput) startDateInput.value = defaultDates.week_start || defaultDates.today;
        if (endDateInput) endDateInput.value = defaultDates.today;
      } else if (reportType === 'monthly_collection' || reportType === 'payment_summary' || reportType === 'farmer_payment' || reportType === 'farmer_collection' || reportType === 'quality_analysis') {
        if (startDateInput) startDateInput.value = defaultDates.month_start || defaultDates.today;
        if (endDateInput) endDateInput.value = defaultDates.today;
      }
    }
    updateExportLinks();
  }

  function cardIconSvg(tone) {
    if (tone === 'card-teal') {
      return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M8 2h8l1 5H7L8 2z"/><path d="M7 7c0 7 2 11 5 13 3-2 5-6 5-13"/></svg>';
    }
    if (tone === 'card-emerald' || tone === 'card-green') {
      return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="5" width="20" height="14" rx="2"/><line x1="2" y1="10" x2="22" y2="10"/></svg>';
    }
    if (tone === 'card-rose') {
      return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>';
    }
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3v18h18"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/></svg>';
  }

  function renderSummaryCards(cards) {
    if (!cardsGridEl) return;
    var html = '';
    (cards || []).forEach(function (c) {
      var tone = c.tone || 'card-teal';
      var valHtml = '';
      if (c.currency) valHtml += '<span class="card-currency">' + escapeHtml(c.currency) + '</span>';
      valHtml += '<span>' + escapeHtml(c.value) + '</span>';
      if (c.unit) valHtml += '<span class="card-unit">' + escapeHtml(c.unit) + '</span>';

      html +=
        '<div class="summary-card ' + escapeHtml(tone) + '">' +
          '<div class="card-icon" aria-hidden="true">' + cardIconSvg(tone) + '</div>' +
          '<div class="card-body">' +
            '<div class="card-value">' + valHtml + '</div>' +
            '<div class="card-label">' + escapeHtml(c.label) + '</div>' +
          '</div>' +
        '</div>';
    });
    cardsGridEl.innerHTML = html;
  }

  function renderChart(chartSpec) {
    if (!chartCanvasEl) return;
    if (chartTitleEl) chartTitleEl.textContent = (chartSpec && chartSpec.title) || 'Analytics';
    if (chartSubtitleEl) chartSubtitleEl.textContent = (chartSpec && chartSpec.subtitle) || '';

    if (chartInstance) {
      chartInstance.destroy();
      chartInstance = null;
    }

    if (!window.Chart || !chartSpec) return;

    var labels = chartSpec.labels || [];
    var datasets = (chartSpec.datasets || []).map(function (ds) {
      var copy = Object.assign({}, ds);
      if (chartSpec.type === 'bar' && copy.borderRadius === undefined) {
        copy.borderRadius = 5;
      }
      if (chartSpec.type === 'line') {
        copy.fill = false;
        copy.borderWidth = 2.5;
      }
      return copy;
    });

    var options = {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      plugins: {
        legend: { position: 'top' },
        tooltip: { mode: 'index', intersect: false }
      }
    };

    if (chartSpec.type !== 'doughnut') {
      options.scales = {
        x: { grid: { display: false } },
        y: { beginAtZero: true, grid: { color: 'rgba(0,0,0,0.05)' } }
      };
    } else {
      options.cutout = '62%';
    }

    chartInstance = new window.Chart(chartCanvasEl, {
      type: chartSpec.type || 'bar',
      data: { labels: labels, datasets: datasets },
      options: options
    });
  }

  function renderComparison(includeComparison, comp) {
    if (!comparisonCardEl || !visualSectionEl) return;
    if (!includeComparison || !comp) {
      comparisonCardEl.hidden = true;
      visualSectionEl.classList.add('single-visual');
      return;
    }
    comparisonCardEl.hidden = false;
    visualSectionEl.classList.remove('single-visual');
    if (!comparisonBodyEl) return;

    var m = comp.morning || {};
    var e = comp.evening || {};
    var t = comp.total || {};

    comparisonBodyEl.innerHTML =
      '<tr>' +
        '<td><span class="badge badge-morning">Morning</span></td>' +
        '<td>' + escapeHtml(m.count) + '</td>' +
        '<td class="quantity-cell"><strong>' + escapeHtml(m.litres_str) + ' L</strong></td>' +
        '<td>' + escapeHtml(m.share_pct) + '%</td>' +
        '<td class="amount-cell">' + escapeHtml(m.payable_str) + '</td>' +
      '</tr>' +
      '<tr>' +
        '<td><span class="badge badge-evening">Evening</span></td>' +
        '<td>' + escapeHtml(e.count) + '</td>' +
        '<td class="quantity-cell"><strong>' + escapeHtml(e.litres_str) + ' L</strong></td>' +
        '<td>' + escapeHtml(e.share_pct) + '%</td>' +
        '<td class="amount-cell">' + escapeHtml(e.payable_str) + '</td>' +
      '</tr>' +
      '<tr class="report-totals-row">' +
        '<td><strong>Total</strong></td>' +
        '<td><strong>' + escapeHtml(t.count) + '</strong></td>' +
        '<td class="quantity-cell"><strong>' + escapeHtml(t.litres_str) + ' L</strong></td>' +
        '<td><strong>' + escapeHtml(t.share_pct) + '%</strong></td>' +
        '<td class="amount-cell"><strong>' + escapeHtml(t.payable_str) + '</strong></td>' +
      '</tr>';
  }

  function formatCellHtml(val) {
    var s = String(val == null ? '—' : val);
    if (s === 'Paid') return '<span class="badge badge-paid">Paid</span>';
    if (s === 'Partially Paid') return '<span class="badge badge-morning">Partially Paid</span>';
    if (s === 'Unpaid') return '<span class="badge badge-pending">Unpaid</span>';
    if (s === 'Morning') return '<span class="badge badge-morning">Morning</span>';
    if (s === 'Evening') return '<span class="badge badge-evening">Evening</span>';
    if (s === 'Digital Analyzer') return '<span class="badge badge-morning">Digital Analyzer</span>';
    if (s === 'Manual Lactometer') return '<span class="badge badge-evening">Manual Lactometer</span>';
    return escapeHtml(s);
  }

  function renderSections(sections) {
    if (!sectionsEl) return;
    var html = '';
    (sections || []).forEach(function (sec) {
      var cols = sec.columns || [];
      var rows = sec.rows || [];
      html += '<section class="table-card report-section-card">';
      html += '<div class="table-card-header">';
      html += '<div><h3 class="table-title">' + escapeHtml(sec.title) + '</h3>';
      if (sec.subtitle) {
        html += '<span class="toolbar-meta">' + escapeHtml(sec.subtitle) + '</span>';
      }
      html += '</div>';
      html += '<span class="toolbar-meta">' + rows.length + ' row(s)</span>';
      html += '</div>';

      if (rows.length === 0) {
        html += '<div class="empty-state" style="padding:28px 16px;">';
        html += '<p class="empty-state-title" style="font-size:0.95rem;">' + escapeHtml(sec.empty_message || 'No records found.') + '</p>';
        html += '</div>';
      } else {
        html += '<div class="table-scroll"><table class="data-table"><thead><tr>';
        cols.forEach(function (col) {
          html += '<th scope="col">' + escapeHtml(col) + '</th>';
        });
        html += '</tr></thead><tbody>';

        rows.forEach(function (row) {
          html += '<tr>';
          cols.forEach(function (_c, idx) {
            html += '<td>' + formatCellHtml(row[idx]) + '</td>';
          });
          html += '</tr>';
        });

        if (sec.totals_row && sec.totals_row.length) {
          html += '<tr class="report-totals-row">';
          cols.forEach(function (_c, idx) {
            html += '<td><strong>' + escapeHtml(sec.totals_row[idx] || '') + '</strong></td>';
          });
          html += '</tr>';
        }
        html += '</tbody></table></div>';
      }
      html += '</section>';
    });
    sectionsEl.innerHTML = html;
  }

  function renderReport(report) {
    if (!report) return;
    var farmerText = report.farmer
      ? (report.farmer.full_name + ' (' + report.farmer.farmer_code + ')')
      : 'All Farmers';
    var periodLine = report.report_type === 'outstanding_dues'
      ? ('Cumulative dues up to ' + report.period_end + ' · ' + farmerText)
      : ('Period: ' + report.period_start + ' to ' + report.period_end + ' · ' + farmerText);

    if (activeTitleEl) activeTitleEl.textContent = report.report_title || 'Report';
    if (activeSubtitleEl) activeSubtitleEl.textContent = periodLine;
    if (printTitleEl) printTitleEl.textContent = report.report_title || 'Report';
    if (printMetaEl) printMetaEl.textContent = periodLine;

    if (metaNotesEl) {
      var notesHtml = (report.meta_notes || []).map(function (n) {
        return '<div class="report-note-pill">' + escapeHtml(n) + '</div>';
      }).join('');
      metaNotesEl.innerHTML = notesHtml;
    }

    renderSummaryCards(report.summary_cards);
    renderChart(report.chart);
    renderComparison(report.include_comparison, report.comparison);
    renderSections(report.sections);
    updateExportLinks();
  }

  function fetchReport() {
    hideAlert();
    var start = startDateInput ? startDateInput.value : '';
    var end   = endDateInput ? endDateInput.value : '';
    if (!start || !end) {
      showAlert('Please select both start and end dates.');
      return;
    }
    if (start > end) {
      showAlert('Start date cannot be after end date.');
      return;
    }

    updateExportLinks();
    if (generateBtn) generateBtn.disabled = true;

    fetch('/reports/data/?' + buildQueryString())
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (generateBtn) generateBtn.disabled = false;
        if (!data.ok) {
          showAlert(data.error || 'Could not load report.');
          return;
        }
        renderReport(data.report);
      })
      .catch(function () {
        if (generateBtn) generateBtn.disabled = false;
        showAlert('Network error while loading report.');
      });
  }

  categoryPills.forEach(function (pill) {
    pill.addEventListener('click', function () {
      var rtype = pill.getAttribute('data-report-type');
      syncCategorySelection(rtype, true);
      fetchReport();
    });
  });

  if (reportTypeSelect) {
    reportTypeSelect.addEventListener('change', function () {
      syncCategorySelection(reportTypeSelect.value, true);
      fetchReport();
    });
  }

  if (generateBtn) generateBtn.addEventListener('click', fetchReport);
  if (farmerSelect) farmerSelect.addEventListener('change', fetchReport);

  [startDateInput, endDateInput].forEach(function (inp) {
    if (!inp) return;
    inp.addEventListener('change', updateExportLinks);
  });

  function isoDate(dt) {
    var y = dt.getFullYear();
    var m = String(dt.getMonth() + 1).padStart(2, '0');
    var d = String(dt.getDate()).padStart(2, '0');
    return y + '-' + m + '-' + d;
  }

  presetBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      var range = btn.getAttribute('data-range');
      var base = defaultDates.today ? new Date(defaultDates.today + 'T00:00:00') : new Date();
      var start = defaultDates.today;
      var end = defaultDates.today;

      if (range === 'today') {
        start = defaultDates.today;
        end = defaultDates.today;
      } else if (range === 'week') {
        start = defaultDates.week_start || isoDate(new Date(base.getFullYear(), base.getMonth(), base.getDate() - 6));
        end = defaultDates.today;
      } else if (range === 'month') {
        start = defaultDates.month_start || isoDate(new Date(base.getFullYear(), base.getMonth(), 1));
        end = defaultDates.today;
      } else if (range === 'prev_month') {
        var firstPrev = new Date(base.getFullYear(), base.getMonth() - 1, 1);
        var lastPrev  = new Date(base.getFullYear(), base.getMonth(), 0);
        start = isoDate(firstPrev);
        end = isoDate(lastPrev);
      }

      if (startDateInput) startDateInput.value = start;
      if (endDateInput) endDateInput.value = end;
      fetchReport();
    });
  });

  if (printBtn) {
    printBtn.addEventListener('click', function () {
      window.print();
    });
  }

  if (initialReport) {
    syncCategorySelection(initialReport.report_type || 'daily_collection', false);
    renderReport(initialReport);
  }
})();

