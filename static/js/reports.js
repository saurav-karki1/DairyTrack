/**
 * reports.js — DairyTrack Simplified Reports & Analytics Controller
 *
 * Supports exactly 4 approved report categories:
 *   1. weekly_collection  (Week selector)
 *   2. monthly_collection (Month + Year selectors)
 *   3. custom_collection  (Start + End date)
 *   4. payment_summary    (Payment Date Range: Start + End date)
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
  var defaultDates  = readJsonScript('reportsDatesJson', { today: '', week_start: '', week_end: '', month_start: '' });

  var activeReportType = (initialReport && initialReport.report_type) || 'weekly_collection';

  var categoryPills     = document.querySelectorAll('.report-category-pill');
  var weeklyFilterGroup = document.getElementById('weeklyFilterGroup');
  var weekInput         = document.getElementById('reportWeekInput');
  var monthlyMonthGroup = document.getElementById('monthlyMonthGroup');
  var monthlyYearGroup  = document.getElementById('monthlyYearGroup');
  var monthSelect       = document.getElementById('reportMonthSelect');
  var yearSelect        = document.getElementById('reportYearSelect');
  var rangeStartGroup   = document.getElementById('rangeStartGroup');
  var rangeEndGroup     = document.getElementById('rangeEndGroup');
  var rangeStartLabel   = document.getElementById('rangeStartLabel');
  var rangeEndLabel     = document.getElementById('rangeEndLabel');
  var startDateInput    = document.getElementById('reportStartDate');
  var endDateInput      = document.getElementById('reportEndDate');
  var generateBtn       = document.getElementById('generateReportBtn');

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
  var chartTitleEl      = document.getElementById('reportChartTitle');
  var chartSubtitleEl   = document.getElementById('reportChartSubtitle');
  var chartCanvasEl     = document.getElementById('reportMainChart');
  var sectionsEl        = document.getElementById('reportSectionsContainer');

  var chartInstance = null;

  function escapeHtml(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function isoDate(dt) {
    var y = dt.getFullYear();
    var m = String(dt.getMonth() + 1).padStart(2, '0');
    var d = String(dt.getDate()).padStart(2, '0');
    return y + '-' + m + '-' + d;
  }

  function parseIsoWeekRange(weekStr) {
    // weekStr format: YYYY-Www (ISO 8601 week)
    var m = /^(\d{4})-W(\d{2})$/.exec(weekStr || '');
    if (!m) return null;
    var year = parseInt(m[1], 10);
    var week = parseInt(m[2], 10);
    // Jan 4 is always in ISO week 1
    var jan4 = new Date(year, 0, 4);
    var dayOfWeek = jan4.getDay() || 7; // Mon=1 .. Sun=7
    var mondayWeek1 = new Date(year, 0, 4 - (dayOfWeek - 1));
    var monday = new Date(mondayWeek1.getFullYear(), mondayWeek1.getMonth(), mondayWeek1.getDate() + (week - 1) * 7);
    var sunday = new Date(monday.getFullYear(), monday.getMonth(), monday.getDate() + 6);
    return { start: isoDate(monday), end: isoDate(sunday) };
  }

  function parseMonthRange(yearVal, monthVal) {
    var y = parseInt(yearVal, 10);
    var m = parseInt(monthVal, 10);
    if (isNaN(y) || isNaN(m)) return null;
    var first = new Date(y, m - 1, 1);
    var last  = new Date(y, m, 0);
    return { start: isoDate(first), end: isoDate(last) };
  }

  function getActiveDateRange() {
    if (activeReportType === 'weekly_collection') {
      var wRange = parseIsoWeekRange(weekInput ? weekInput.value : '');
      if (wRange) return wRange;
      return { start: defaultDates.week_start || defaultDates.today, end: defaultDates.week_end || defaultDates.today };
    }
    if (activeReportType === 'monthly_collection') {
      var mRange = parseMonthRange(yearSelect ? yearSelect.value : '', monthSelect ? monthSelect.value : '');
      if (mRange) return mRange;
      return { start: defaultDates.month_start || defaultDates.today, end: defaultDates.today };
    }
    return {
      start: startDateInput ? startDateInput.value : '',
      end: endDateInput ? endDateInput.value : ''
    };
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
    var range = getActiveDateRange();
    var params = new URLSearchParams();
    params.set('report', activeReportType);
    if (range.start) params.set('start', range.start);
    if (range.end) params.set('end', range.end);
    return params.toString();
  }

  function updateExportLinks() {
    var qs = buildQueryString();
    if (exportCsvLink) exportCsvLink.href = '/reports/export/csv/?' + qs;
    if (exportPdfLink) exportPdfLink.href = '/reports/export/pdf/?' + qs;
  }

  function updateFilterVisibility(reportType) {
    activeReportType = reportType;
    categoryPills.forEach(function (pill) {
      var active = pill.getAttribute('data-report-type') === reportType;
      pill.classList.toggle('active', active);
      pill.setAttribute('aria-selected', active ? 'true' : 'false');
    });

    var isWeekly  = reportType === 'weekly_collection';
    var isMonthly = reportType === 'monthly_collection';
    var isRange   = reportType === 'custom_collection' || reportType === 'payment_summary';

    if (weeklyFilterGroup) weeklyFilterGroup.hidden = !isWeekly;
    if (monthlyMonthGroup) monthlyMonthGroup.hidden = !isMonthly;
    if (monthlyYearGroup)  monthlyYearGroup.hidden  = !isMonthly;
    if (rangeStartGroup)   rangeStartGroup.hidden   = !isRange;
    if (rangeEndGroup)     rangeEndGroup.hidden     = !isRange;

    if (rangeStartLabel) {
      rangeStartLabel.textContent = reportType === 'payment_summary' ? 'Payment From' : 'Start Date';
    }
    if (rangeEndLabel) {
      rangeEndLabel.textContent = reportType === 'payment_summary' ? 'Payment To' : 'End Date';
    }

    if (reportType === 'payment_summary' && startDateInput && endDateInput) {
      if (!startDateInput.value) startDateInput.value = defaultDates.month_start || defaultDates.today;
      if (!endDateInput.value) endDateInput.value = defaultDates.today;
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

  function formatCellHtml(val) {
    var s = String(val == null ? '—' : val);
    if (s === 'Cash' || s === 'Bank Transfer' || s === 'Cheque' || s === 'Mobile Payment') {
      return '<span class="badge badge-paid">' + escapeHtml(s) + '</span>';
    }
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
    var periodLine = 'Period: ' + report.period_start + ' to ' + report.period_end;

    if (activeTitleEl) activeTitleEl.textContent = report.report_title || 'Report';
    if (activeSubtitleEl) activeSubtitleEl.textContent = periodLine;
    if (printTitleEl) printTitleEl.textContent = report.report_title || 'Report';
    if (printMetaEl) printMetaEl.textContent = periodLine;

    if (metaNotesEl) {
      metaNotesEl.innerHTML = (report.meta_notes || []).map(function (n) {
        return '<div class="report-note-pill">' + escapeHtml(n) + '</div>';
      }).join('');
    }

    renderSummaryCards(report.summary_cards);
    renderChart(report.chart);
    renderSections(report.sections);
    updateExportLinks();
  }

  function fetchReport() {
    hideAlert();
    var range = getActiveDateRange();
    if (!range.start || !range.end) {
      showAlert('Please select valid dates for this report.');
      return;
    }
    if (range.start > range.end) {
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
      updateFilterVisibility(rtype);
      fetchReport();
    });
  });

  if (generateBtn) generateBtn.addEventListener('click', fetchReport);

  [weekInput, monthSelect, yearSelect, startDateInput, endDateInput].forEach(function (el) {
    if (!el) return;
    el.addEventListener('change', updateExportLinks);
  });

  if (printBtn) {
    printBtn.addEventListener('click', function () {
      window.print();
    });
  }

  if (initialReport) {
    updateFilterVisibility(initialReport.report_type || 'weekly_collection');
    renderReport(initialReport);
  }
})();
