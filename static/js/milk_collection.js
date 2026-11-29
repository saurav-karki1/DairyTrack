/**
 * milk_collection.js — DairyTrack Daily Milk Collection UI Script (Frontend Preview)
 *
 * Handles interactive UI workflows for /milk-collection/:
 *   - Searchable farmer dropdown combobox (filter by name, ID, or phone)
 *   - Add / Edit collection modal with strictly 4 fields:
 *     Farmer, Collection Date, Session (Morning/Evening), Quantity (Litres)
 *   - Live Today's Total / Morning / Evening litre summary recalculation
 *   - Search by farmer name + filter by date & session
 *   - View details modal & Delete confirmation modal
 *
 * NOTE: Initial data comes from DUMMY_DATA in dashboard/views.py.
 * Changes made in the browser are UI-only preview and are NOT persisted to
 * MySQL or connected to fat/SNF, rate, or payment calculations yet.
 */

(function () {
  'use strict';

  // -------------------------------------------------------------------------
  // INITIAL DATA
  // -------------------------------------------------------------------------
  function readJsonScript(id, fallback) {
    var el = document.getElementById(id);
    if (!el) return fallback;
    try {
      return JSON.parse(el.textContent);
    } catch (e) {
      return fallback;
    }
  }

  var farmers     = readJsonScript('collectionFarmersJson', []);
  var collections = readJsonScript('collectionRecordsJson', []);
  var todayDate   = readJsonScript('collectionTodayDateJson', '');

  var nextSequence = 1;
  collections.forEach(function (c) {
    var m = /^MC-(\d+)$/.exec(c.collection_id || '');
    if (m) {
      var n = parseInt(m[1], 10);
      if (n >= nextSequence) nextSequence = n + 1;
    }
  });
  if (nextSequence <= collections.length) nextSequence = collections.length + 1;

  var pendingDeleteId = null;
  var viewingCollectionId = null;
  var lastFocusedEl = null;
  var activeDropdownIndex = -1;
  var currentDropdownItems = [];

  // -------------------------------------------------------------------------
  // DOM REFERENCES
  // -------------------------------------------------------------------------
  var todayTotalEl       = document.getElementById('todayTotalLitres');
  var todayMorningEl     = document.getElementById('todayMorningLitres');
  var todayEveningEl     = document.getElementById('todayEveningLitres');

  var searchInput        = document.getElementById('collectionSearchInput');
  var clearSearchBtn     = document.getElementById('clearCollectionSearchBtn');
  var filterDateInput    = document.getElementById('filterDateInput');
  var filterSessionSel   = document.getElementById('filterSessionSelect');
  var resetFiltersBtn    = document.getElementById('resetFiltersBtn');
  var emptyResetBtn      = document.getElementById('emptyResetFiltersBtn');
  var showingCountEl     = document.getElementById('collectionsShowingCount');

  var tableEl            = document.getElementById('collectionsTable');
  var tableBody          = document.getElementById('collectionsTableBody');
  var emptyStateEl       = document.getElementById('collectionsEmptyState');
  var emptyTitleEl       = document.getElementById('collectionEmptyTitle');
  var emptyDescEl        = document.getElementById('collectionEmptyDesc');

  var feedbackEl         = document.getElementById('collectionFeedback');
  var feedbackTextEl     = document.getElementById('collectionFeedbackText');
  var feedbackCloseEl    = document.getElementById('collectionFeedbackClose');

  var addCollectionBtn   = document.getElementById('addCollectionBtn');

  // Form modal
  var formModal          = document.getElementById('collectionFormModal');
  var formModalTitle     = document.getElementById('collectionFormModalTitle');
  var formModalSub       = document.getElementById('collectionFormModalSubtitle');
  var collectionForm     = document.getElementById('collectionForm');
  var editingIdInput     = document.getElementById('editingCollectionId');
  var editIdRow          = document.getElementById('editCollectionIdRow');
  var editIdDisplay      = document.getElementById('editCollectionIdDisplay');
  var saveBtn            = document.getElementById('saveCollectionBtn');

  // Searchable farmer select
  var searchableSelect   = document.getElementById('farmerSearchableSelect');
  var selectedFarmerIdEl = document.getElementById('selectedFarmerId');
  var farmerComboboxEl   = document.getElementById('farmerComboboxInput');
  var farmerToggleBtn    = document.getElementById('farmerDropdownToggle');
  var farmerDropdownList = document.getElementById('farmerDropdownList');

  var dateInput          = document.getElementById('collectionDate');
  var sessionMorningEl   = document.getElementById('sessionMorning');
  var sessionEveningEl   = document.getElementById('sessionEvening');
  var quantityInput      = document.getElementById('collectionQuantity');

  // View modal
  var viewModal          = document.getElementById('collectionViewModal');
  var viewIdEl           = document.getElementById('viewCollectionId');
  var viewFarmerEl       = document.getElementById('viewCollectionFarmer');
  var viewDateEl         = document.getElementById('viewCollectionDate');
  var viewSessionEl      = document.getElementById('viewCollectionSession');
  var viewQuantityEl     = document.getElementById('viewCollectionQuantity');
  var viewToEditBtn      = document.getElementById('viewCollectionToEditBtn');

  // Delete modal
  var deleteModal        = document.getElementById('collectionDeleteModal');
  var deleteIdEl         = document.getElementById('deleteCollectionId');
  var deleteFarmerEl     = document.getElementById('deleteCollectionFarmer');
  var deleteMetaEl       = document.getElementById('deleteCollectionMeta');
  var confirmDeleteBtn   = document.getElementById('confirmDeleteCollectionBtn');

  // -------------------------------------------------------------------------
  // HELPERS
  // -------------------------------------------------------------------------
  function getCsrfToken() {
    var input = document.querySelector('[name=csrfmiddlewaretoken]');
    if (input && input.value) return input.value;
    var match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : '';
  }

  function formatCollectionId(num) {
    return 'MC-' + String(num).padStart(3, '0');
  }

  function formatLitres(val) {
    var n = Number(val);
    return (isNaN(n) ? 0 : n).toFixed(2);
  }

  function formatMoney(val) {
    var n = Number(val);
    return (isNaN(n) ? 0 : n).toFixed(2);
  }

  function findFarmerById(farmerId) {
    for (var i = 0; i < farmers.length; i++) {
      if (farmers[i].farmer_id === farmerId) return farmers[i];
    }
    return null;
  }

  function findCollectionById(collectionId) {
    for (var i = 0; i < collections.length; i++) {
      if (collections[i].collection_id === collectionId) return collections[i];
    }
    return null;
  }

  function showFeedback(msg) {
    if (!feedbackEl || !feedbackTextEl) return;
    feedbackTextEl.textContent = msg;
    feedbackEl.hidden = false;
  }

  function hideFeedback() {
    if (feedbackEl) feedbackEl.hidden = true;
  }

  function setFieldError(inputEl, message) {
    if (!inputEl) return;
    var field = inputEl.closest('.form-field');
    var errId = inputEl.getAttribute('aria-describedby');
    var errEl = errId ? document.getElementById(errId) : null;
    if (field) field.classList.toggle('has-error', Boolean(message));
    inputEl.setAttribute('aria-invalid', message ? 'true' : 'false');
    if (errEl) errEl.textContent = message || '';
  }

  function clearFormErrors() {
    setFieldError(farmerComboboxEl, '');
    setFieldError(dateInput, '');
    setFieldError(quantityInput, '');
    var sessionErr = document.getElementById('collectionSessionError');
    if (sessionErr) sessionErr.textContent = '';
  }

  function getSelectedSession() {
    if (sessionEveningEl && sessionEveningEl.checked) return 'Evening';
    return 'Morning';
  }

  // -------------------------------------------------------------------------
  // SEARCHABLE FARMER DROPDOWN
  // -------------------------------------------------------------------------
  function openFarmerDropdown(filterText) {
    if (!farmerDropdownList || !farmerComboboxEl) return;
    var q = (filterText || '').trim().toLowerCase();

    currentDropdownItems = farmers.filter(function (f) {
      if (!q) return true;
      return (
        (f.full_name || '').toLowerCase().indexOf(q) !== -1 ||
        (f.farmer_id || '').toLowerCase().indexOf(q) !== -1 ||
        (f.phone || '').toLowerCase().indexOf(q) !== -1
      );
    });

    farmerDropdownList.innerHTML = '';
    activeDropdownIndex = -1;

    if (currentDropdownItems.length === 0) {
      var emptyLi = document.createElement('li');
      emptyLi.className = 'searchable-empty';
      emptyLi.textContent = 'No registered farmers match "' + filterText + '"';
      farmerDropdownList.appendChild(emptyLi);
    } else {
      currentDropdownItems.forEach(function (farmer, idx) {
        var li = document.createElement('li');
        li.className = 'searchable-option';
        li.setAttribute('role', 'option');
        li.setAttribute('data-farmer-id', farmer.farmer_id);
        li.setAttribute('data-index', String(idx));
        if (selectedFarmerIdEl && selectedFarmerIdEl.value === farmer.farmer_id) {
          li.classList.add('is-selected');
          li.setAttribute('aria-selected', 'true');
        }

        var nameSpan = document.createElement('span');
        nameSpan.className = 'searchable-option-name';
        nameSpan.textContent = farmer.full_name;

        var metaSpan = document.createElement('span');
        metaSpan.className = 'searchable-option-meta';
        metaSpan.textContent = farmer.farmer_id + ' · ' + farmer.phone;

        li.appendChild(nameSpan);
        li.appendChild(metaSpan);

        li.addEventListener('mousedown', function (e) {
          // mousedown fires before input blur
          e.preventDefault();
          selectFarmer(farmer);
        });

        farmerDropdownList.appendChild(li);
      });
    }

    farmerDropdownList.hidden = false;
    farmerComboboxEl.setAttribute('aria-expanded', 'true');
  }

  function closeFarmerDropdown() {
    if (!farmerDropdownList || !farmerComboboxEl) return;
    farmerDropdownList.hidden = true;
    farmerComboboxEl.setAttribute('aria-expanded', 'false');
    activeDropdownIndex = -1;
  }

  function selectFarmer(farmer) {
    if (!farmer) return;
    if (selectedFarmerIdEl) selectedFarmerIdEl.value = farmer.farmer_id;
    if (farmerComboboxEl) farmerComboboxEl.value = farmer.full_name + ' (' + farmer.farmer_id + ')';
    setFieldError(farmerComboboxEl, '');
    closeFarmerDropdown();
  }

  function highlightDropdownOption(index) {
    if (!farmerDropdownList) return;
    var options = farmerDropdownList.querySelectorAll('.searchable-option');
    options.forEach(function (opt) { opt.classList.remove('is-highlighted'); });
    if (index >= 0 && index < options.length) {
      options[index].classList.add('is-highlighted');
      options[index].scrollIntoView({ block: 'nearest' });
    }
  }

  if (farmerComboboxEl) {
    farmerComboboxEl.addEventListener('focus', function () {
      var selected = selectedFarmerIdEl ? findFarmerById(selectedFarmerIdEl.value) : null;
      var query = selected && farmerComboboxEl.value === (selected.full_name + ' (' + selected.farmer_id + ')')
        ? ''
        : farmerComboboxEl.value;
      openFarmerDropdown(query);
    });

    farmerComboboxEl.addEventListener('input', function () {
      if (selectedFarmerIdEl) selectedFarmerIdEl.value = '';
      setFieldError(farmerComboboxEl, '');
      openFarmerDropdown(farmerComboboxEl.value);
    });

    farmerComboboxEl.addEventListener('keydown', function (e) {
      if (farmerDropdownList.hidden) {
        if (e.key === 'ArrowDown') {
          e.preventDefault();
          openFarmerDropdown('');
        }
        return;
      }

      if (e.key === 'ArrowDown') {
        e.preventDefault();
        if (currentDropdownItems.length > 0) {
          activeDropdownIndex = (activeDropdownIndex + 1) % currentDropdownItems.length;
          highlightDropdownOption(activeDropdownIndex);
        }
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        if (currentDropdownItems.length > 0) {
          activeDropdownIndex = (activeDropdownIndex - 1 + currentDropdownItems.length) % currentDropdownItems.length;
          highlightDropdownOption(activeDropdownIndex);
        }
      } else if (e.key === 'Enter') {
        if (activeDropdownIndex >= 0 && currentDropdownItems[activeDropdownIndex]) {
          e.preventDefault();
          selectFarmer(currentDropdownItems[activeDropdownIndex]);
        }
      } else if (e.key === 'Escape') {
        e.stopPropagation();
        closeFarmerDropdown();
      }
    });

    farmerComboboxEl.addEventListener('blur', function () {
      setTimeout(closeFarmerDropdown, 120);
    });
  }

  if (farmerToggleBtn) {
    farmerToggleBtn.addEventListener('click', function () {
      if (!farmerDropdownList || !farmerComboboxEl) return;
      if (farmerDropdownList.hidden) {
        farmerComboboxEl.focus();
        openFarmerDropdown('');
      } else {
        closeFarmerDropdown();
      }
    });
  }

  // -------------------------------------------------------------------------
  // SUMMARY CARDS & TABLE RENDERING
  // -------------------------------------------------------------------------
  function updateSummaryCards() {
    var morningSum = 0;
    var eveningSum = 0;
    collections.forEach(function (c) {
      if (c.collection_date === todayDate) {
        var qty = Number(c.quantity) || 0;
        if (c.session === 'Morning') morningSum += qty;
        else if (c.session === 'Evening') eveningSum += qty;
      }
    });
    var totalSum = morningSum + eveningSum;

    if (todayTotalEl) todayTotalEl.textContent = formatLitres(totalSum);
    if (todayMorningEl) todayMorningEl.textContent = formatLitres(morningSum);
    if (todayEveningEl) todayEveningEl.textContent = formatLitres(eveningSum);
  }

  function createSvgIcon(paths) {
    var ns = 'http://www.w3.org/2000/svg';
    var svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('fill', 'none');
    svg.setAttribute('stroke', 'currentColor');
    svg.setAttribute('stroke-width', '2');
    svg.setAttribute('stroke-linecap', 'round');
    svg.setAttribute('stroke-linejoin', 'round');
    svg.setAttribute('aria-hidden', 'true');
    svg.innerHTML = paths;
    return svg;
  }

  function buildActionBtn(action, label, className, title, record, svgMarkup) {
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'action-btn ' + className;
    btn.setAttribute('data-action', action);
    btn.setAttribute('data-id', record.collection_id);
    btn.setAttribute('title', title);
    btn.setAttribute('aria-label', label + ' ' + record.collection_id);
    btn.appendChild(createSvgIcon(svgMarkup));
    var span = document.createElement('span');
    span.textContent = label;
    btn.appendChild(span);
    return btn;
  }

  function renderCollections() {
    updateSummaryCards();
    if (!tableBody) return;

    var query   = searchInput ? searchInput.value.trim().toLowerCase() : '';
    var dateVal = filterDateInput ? filterDateInput.value : '';
    var sessVal = filterSessionSel ? filterSessionSel.value : '';

    var hasFilters = Boolean(query || dateVal || sessVal);
    if (clearSearchBtn) clearSearchBtn.hidden = query.length === 0;
    if (resetFiltersBtn) resetFiltersBtn.hidden = !hasFilters;

    var filtered = collections.filter(function (c) {
      if (query && (c.farmer_name || '').toLowerCase().indexOf(query) === -1) return false;
      if (dateVal && c.collection_date !== dateVal) return false;
      if (sessVal && c.session !== sessVal) return false;
      return true;
    });

    if (showingCountEl) {
      showingCountEl.textContent =
        'Showing ' + filtered.length + ' of ' + collections.length + (collections.length === 1 ? ' record' : ' records');
    }

    tableBody.innerHTML = '';

    if (filtered.length === 0) {
      if (tableEl) tableEl.hidden = true;
      if (emptyStateEl) emptyStateEl.hidden = false;
      if (collections.length === 0) {
        if (emptyTitleEl) emptyTitleEl.textContent = 'No milk collection records yet';
        if (emptyDescEl) emptyDescEl.textContent = 'Click "Add Collection" to record today\'s first milk entry.';
        if (emptyResetBtn) emptyResetBtn.hidden = true;
      } else {
        if (emptyTitleEl) emptyTitleEl.textContent = 'No matching collection records found';
        if (emptyDescEl) emptyDescEl.textContent = 'Try adjusting the farmer search, date, or session filter.';
        if (emptyResetBtn) emptyResetBtn.hidden = false;
      }
      return;
    }

    if (tableEl) tableEl.hidden = false;
    if (emptyStateEl) emptyStateEl.hidden = true;

    filtered.forEach(function (row) {
      var tr = document.createElement('tr');
      tr.setAttribute('data-collection-id', row.collection_id);

      var tdId = document.createElement('td');
      tdId.className = 'collection-id-cell';
      var idSpan = document.createElement('span');
      idSpan.className = 'id-badge';
      idSpan.textContent = row.collection_id;
      tdId.appendChild(idSpan);

      var tdFarmer = document.createElement('td');
      tdFarmer.className = 'farmer-name-cell';
      tdFarmer.textContent = row.farmer_name;

      var tdDate = document.createElement('td');
      tdDate.className = 'date-cell';
      tdDate.textContent = row.collection_date;

      var tdSess = document.createElement('td');
      var sessSpan = document.createElement('span');
      sessSpan.className = 'badge ' + (row.session === 'Morning' ? 'badge-morning' : 'badge-evening');
      sessSpan.textContent = row.session;
      tdSess.appendChild(sessSpan);

      var tdQty = document.createElement('td');
      tdQty.className = 'quantity-cell';
      tdQty.textContent = formatLitres(row.quantity) + ' L';

      var tdRate = document.createElement('td');
      tdRate.className = 'amount-cell';
      tdRate.textContent = row.rate_per_litre != null ? formatMoney(row.rate_per_litre) : '—';

      var tdTotal = document.createElement('td');
      tdTotal.className = 'amount-cell';
      tdTotal.innerHTML = row.total_amount != null
        ? '<strong>' + formatMoney(row.total_amount) + '</strong>'
        : '—';

      var tdActions = document.createElement('td');
      tdActions.className = 'actions-cell';
      var actionsWrap = document.createElement('div');
      actionsWrap.className = 'row-actions';

      actionsWrap.appendChild(buildActionBtn(
        'view', 'View', 'action-view', 'View collection details', row,
        '<path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z"/><circle cx="12" cy="12" r="3"/>'
      ));
      actionsWrap.appendChild(buildActionBtn(
        'edit', 'Edit', 'action-edit', 'Edit collection', row,
        '<path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>'
      ));
      actionsWrap.appendChild(buildActionBtn(
        'delete', 'Delete', 'action-delete', 'Delete collection', row,
        '<polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>'
      ));

      tdActions.appendChild(actionsWrap);

      tr.appendChild(tdId);
      tr.appendChild(tdFarmer);
      tr.appendChild(tdDate);
      tr.appendChild(tdSess);
      tr.appendChild(tdQty);
      tr.appendChild(tdRate);
      tr.appendChild(tdTotal);
      tr.appendChild(tdActions);

      tableBody.appendChild(tr);
    });
  }

  // -------------------------------------------------------------------------
  // MODAL CONTROLS
  // -------------------------------------------------------------------------
  function openModal(modal, focusTarget) {
    if (!modal) return;
    lastFocusedEl = document.activeElement;
    modal.hidden = false;
    document.body.style.overflow = 'hidden';
    if (focusTarget) {
      setTimeout(function () { focusTarget.focus(); }, 20);
    }
  }

  function closeAllModals() {
    closeFarmerDropdown();
    [formModal, viewModal, deleteModal].forEach(function (m) {
      if (m) m.hidden = true;
    });
    document.body.style.overflow = '';
    if (lastFocusedEl && typeof lastFocusedEl.focus === 'function') {
      lastFocusedEl.focus();
      lastFocusedEl = null;
    }
  }

  document.querySelectorAll('[data-modal-close]').forEach(function (btn) {
    btn.addEventListener('click', closeAllModals);
  });

  [formModal, viewModal, deleteModal].forEach(function (modal) {
    if (!modal) return;
    modal.addEventListener('click', function (e) {
      if (e.target === modal) closeAllModals();
    });
  });

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
      var anyOpen = [formModal, viewModal, deleteModal].some(function (m) {
        return m && !m.hidden;
      });
      if (anyOpen) closeAllModals();
    }
  });

  // -------------------------------------------------------------------------
  // OPEN ADD / EDIT / VIEW / DELETE FLOWS
  // -------------------------------------------------------------------------
  if (dateInput && todayDate) dateInput.max = todayDate;

  function validateCollectionDateValue(dateVal) {
    if (!dateVal) return 'Collection date is required.';
    if (todayDate && dateVal > todayDate) {
      return 'Collection date cannot be in the future. Please select today (' + todayDate + ') or an earlier date.';
    }
    return '';
  }

  function openAddModal() {
    clearFormErrors();
    if (collectionForm) collectionForm.reset();
    if (editingIdInput) editingIdInput.value = '';
    if (editIdRow) editIdRow.hidden = true;
    if (selectedFarmerIdEl) selectedFarmerIdEl.value = '';
    if (farmerComboboxEl) farmerComboboxEl.value = '';
    if (dateInput) {
      if (todayDate) dateInput.max = todayDate;
      dateInput.value = todayDate;
    }
    if (sessionMorningEl) sessionMorningEl.checked = true;
    if (formModalTitle) formModalTitle.textContent = 'Add Milk Collection';
    if (formModalSub) formModalSub.textContent = 'Select a farmer and record the collected milk quantity.';
    if (saveBtn) saveBtn.textContent = 'Save Collection';
    openModal(formModal, farmerComboboxEl);
  }

  function openEditModal(collectionId) {
    var record = findCollectionById(collectionId);
    if (!record) return;
    clearFormErrors();
    if (editingIdInput) editingIdInput.value = record.collection_id;
    if (editIdDisplay) editIdDisplay.textContent = record.collection_id;
    if (editIdRow) editIdRow.hidden = false;

    var farmer = findFarmerById(record.farmer_id);
    if (selectedFarmerIdEl) selectedFarmerIdEl.value = record.farmer_id;
    if (farmerComboboxEl) {
      farmerComboboxEl.value = farmer
        ? (farmer.full_name + ' (' + farmer.farmer_id + ')')
        : record.farmer_name;
    }

    if (dateInput) {
      if (todayDate) dateInput.max = todayDate;
      dateInput.value = record.collection_date;
    }
    if (record.session === 'Evening' && sessionEveningEl) {
      sessionEveningEl.checked = true;
    } else if (sessionMorningEl) {
      sessionMorningEl.checked = true;
    }
    if (quantityInput) quantityInput.value = record.quantity;

    if (formModalTitle) formModalTitle.textContent = 'Edit Milk Collection';
    if (formModalSub) formModalSub.textContent = 'Update the milk collection entry details.';
    if (saveBtn) saveBtn.textContent = 'Save Changes';
    openModal(formModal, quantityInput);
  }

  function openViewModal(collectionId) {
    var record = findCollectionById(collectionId);
    if (!record) return;
    viewingCollectionId = record.collection_id;
    if (viewIdEl) viewIdEl.textContent = record.collection_id;
    if (viewFarmerEl) viewFarmerEl.textContent = record.farmer_name + ' (' + record.farmer_id + ')';
    if (viewDateEl) viewDateEl.textContent = record.collection_date;
    if (viewSessionEl) {
      viewSessionEl.textContent = record.session;
      viewSessionEl.className = 'badge ' + (record.session === 'Morning' ? 'badge-morning' : 'badge-evening');
    }
    if (viewQuantityEl) viewQuantityEl.textContent = formatLitres(record.quantity) + ' L';
    var viewRateEl  = document.getElementById('viewCollectionRate');
    var viewTotalEl = document.getElementById('viewCollectionTotal');
    if (viewRateEl)  viewRateEl.textContent  = record.rate_per_litre != null ? 'NPR ' + formatMoney(record.rate_per_litre) : '—';
    if (viewTotalEl) viewTotalEl.textContent = record.total_amount   != null ? 'NPR ' + formatMoney(record.total_amount)   : '—';
    openModal(viewModal, viewToEditBtn);
  }

  function openDeleteModal(collectionId) {
    var record = findCollectionById(collectionId);
    if (!record) return;
    pendingDeleteId = record.collection_id;
    if (deleteIdEl) deleteIdEl.textContent = record.collection_id;
    if (deleteFarmerEl) deleteFarmerEl.textContent = record.farmer_name;
    if (deleteMetaEl) {
      deleteMetaEl.textContent =
        record.collection_date + ' · ' + record.session + ' · ' + formatLitres(record.quantity) + ' L';
    }
    openModal(deleteModal, confirmDeleteBtn);
  }

  // -------------------------------------------------------------------------
  // EVENT LISTENERS
  // -------------------------------------------------------------------------
  if (addCollectionBtn) addCollectionBtn.addEventListener('click', openAddModal);

  if (searchInput) searchInput.addEventListener('input', renderCollections);
  if (filterDateInput) filterDateInput.addEventListener('change', renderCollections);
  if (filterSessionSel) filterSessionSel.addEventListener('change', renderCollections);

  function resetAllFilters() {
    if (searchInput) searchInput.value = '';
    if (filterDateInput) filterDateInput.value = '';
    if (filterSessionSel) filterSessionSel.value = '';
    renderCollections();
  }

  if (clearSearchBtn) {
    clearSearchBtn.addEventListener('click', function () {
      if (searchInput) {
        searchInput.value = '';
        searchInput.focus();
      }
      renderCollections();
    });
  }
  if (resetFiltersBtn) resetFiltersBtn.addEventListener('click', resetAllFilters);
  if (emptyResetBtn) emptyResetBtn.addEventListener('click', resetAllFilters);
  if (feedbackCloseEl) feedbackCloseEl.addEventListener('click', hideFeedback);

  if (tableBody) {
    tableBody.addEventListener('click', function (e) {
      var btn = e.target.closest('button[data-action]');
      if (!btn) return;
      var action = btn.getAttribute('data-action');
      var id = btn.getAttribute('data-id');
      if (action === 'view') openViewModal(id);
      else if (action === 'edit') openEditModal(id);
      else if (action === 'delete') openDeleteModal(id);
    });
  }

  if (viewToEditBtn) {
    viewToEditBtn.addEventListener('click', function () {
      var targetId = viewingCollectionId;
      closeAllModals();
      if (targetId) openEditModal(targetId);
    });
  }

  if (confirmDeleteBtn) {
    confirmDeleteBtn.addEventListener('click', function () {
      if (!pendingDeleteId) return;
      var removed = findCollectionById(pendingDeleteId);
      if (!removed) return;
      var dbId = removed.db_id || removed.id;

      confirmDeleteBtn.disabled = true;
      fetch('/milk-collection/' + dbId + '/delete/', {
        method: 'POST',
        headers: { 'X-CSRFToken': getCsrfToken() }
      })
        .then(function (res) { return res.json(); })
        .then(function (data) {
          confirmDeleteBtn.disabled = false;
          if (!data.ok) {
            closeAllModals();
            showFeedback(data.error || 'Could not delete collection record.');
            return;
          }
          collections = collections.filter(function (c) {
            return c.collection_id !== pendingDeleteId;
          });
          pendingDeleteId = null;
          closeAllModals();
          renderCollections();
          showFeedback('Deleted collection ' + removed.collection_id + ' (' + removed.farmer_name + ').');
        })
        .catch(function () {
          confirmDeleteBtn.disabled = false;
          closeAllModals();
          showFeedback('Network error while deleting collection.');
        });
    });
  }

  if (dateInput) {
    dateInput.addEventListener('input', function () {
      var msg = validateCollectionDateValue(dateInput.value.trim());
      setFieldError(dateInput, msg && dateInput.value.trim() ? msg : '');
    });
    dateInput.addEventListener('change', function () {
      setFieldError(dateInput, validateCollectionDateValue(dateInput.value.trim()));
    });
  }
  if (quantityInput) quantityInput.addEventListener('input', function () { setFieldError(quantityInput, ''); });

  if (collectionForm) {
    collectionForm.addEventListener('submit', function (e) {
      e.preventDefault();

      var farmerId  = selectedFarmerIdEl ? selectedFarmerIdEl.value.trim() : '';
      var farmerObj = findFarmerById(farmerId);
      var dateVal   = dateInput ? dateInput.value.trim() : '';
      var sessVal   = getSelectedSession();
      var qtyRaw    = quantityInput ? quantityInput.value.trim() : '';
      var qtyNum    = Number(qtyRaw);
      var firstInvalid = null;

      if (!farmerObj) {
        setFieldError(farmerComboboxEl, 'Please select a registered farmer from the list.');
        firstInvalid = firstInvalid || farmerComboboxEl;
      } else {
        setFieldError(farmerComboboxEl, '');
      }

      var dateErrMsg = validateCollectionDateValue(dateVal);
      if (dateErrMsg) {
        setFieldError(dateInput, dateErrMsg);
        firstInvalid = firstInvalid || dateInput;
      } else {
        setFieldError(dateInput, '');
      }

      if (!qtyRaw || isNaN(qtyNum) || qtyNum <= 0) {
        setFieldError(quantityInput, 'Enter a valid milk quantity greater than 0 litres.');
        firstInvalid = firstInvalid || quantityInput;
      } else {
        setFieldError(quantityInput, '');
      }

      if (firstInvalid) {
        firstInvalid.focus();
        return;
      }

      var roundedQty = Math.round(qtyNum * 100) / 100;
      var editingId = editingIdInput ? editingIdInput.value : '';
      var body = new URLSearchParams();
      body.append('farmer_id', String(farmerObj.db_id || farmerObj.id));
      body.append('collection_date', dateVal);
      body.append('session', sessVal);
      body.append('quantity', String(roundedQty));

      if (saveBtn) saveBtn.disabled = true;

      if (editingId) {
        var existing = findCollectionById(editingId);
        var dbId = existing ? (existing.db_id || existing.id) : editingId;
        fetch('/milk-collection/' + dbId + '/edit/', {
          method: 'POST',
          headers: { 'X-CSRFToken': getCsrfToken() },
          body: body
        })
          .then(function (res) { return res.json(); })
          .then(function (data) {
            if (saveBtn) saveBtn.disabled = false;
            if (!data.ok) {
              var errTarget = data.field === 'collection_date' ? dateInput : quantityInput;
              setFieldError(errTarget, data.error || 'Could not update collection.');
              return;
            }
            if (existing) {
              existing.farmer_id = farmerObj.farmer_id;
              existing.farmer_name = farmerObj.full_name;
              existing.collection_date = dateVal;
              existing.session = sessVal;
              existing.quantity = roundedQty;
              if (data.rate_per_litre !== undefined) existing.rate_per_litre = data.rate_per_litre;
              if (data.total_amount !== undefined) existing.total_amount = data.total_amount;
            }
            closeAllModals();
            renderCollections();
            showFeedback('Updated collection ' + editingId + ' for ' + farmerObj.full_name + ' (' + formatLitres(roundedQty) + ' L).');
          })
          .catch(function () {
            if (saveBtn) saveBtn.disabled = false;
            setFieldError(quantityInput, 'Network error while updating collection.');
          });
      } else {
        fetch('/milk-collection/add/', {
          method: 'POST',
          headers: { 'X-CSRFToken': getCsrfToken() },
          body: body
        })
          .then(function (res) { return res.json(); })
          .then(function (data) {
            if (saveBtn) saveBtn.disabled = false;
            if (!data.ok) {
              var errTarget = data.field === 'collection_date' ? dateInput : quantityInput;
              setFieldError(errTarget, data.error || 'Could not save collection.');
              return;
            }
            collections.unshift({
              id: data.collection_id,
              db_id: data.collection_id,
              collection_code: data.collection_code,
              collection_id: data.collection_code,
              farmer_id: farmerObj.farmer_id,
              farmer_name: farmerObj.full_name,
              collection_date: dateVal,
              session: sessVal,
              quantity: roundedQty,
              rate_per_litre: data.rate_per_litre !== undefined ? data.rate_per_litre : null,
              total_amount: data.total_amount !== undefined ? data.total_amount : null
            });
            closeAllModals();
            renderCollections();
            showFeedback('Recorded collection ' + data.collection_code + ' for ' + farmerObj.full_name + ' (' + formatLitres(roundedQty) + ' L, ' + sessVal + ').');
          })
          .catch(function () {
            if (saveBtn) saveBtn.disabled = false;
            setFieldError(quantityInput, 'Network error while saving collection.');
          });
      }
    });
  }

  // Initial sync
  renderCollections();
})();

