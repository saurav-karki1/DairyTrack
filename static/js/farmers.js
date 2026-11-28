/**
 * farmers.js — DairyTrack Farmer Management UI Script (Frontend Preview)
 *
 * Handles interactive UI workflows for the Farmers page:
 *   - Search by farmer name or phone number
 *   - Total farmer count & filtered count updates
 *   - Add / Edit Farmer modal with validation for the 3 confirmed fields:
 *     Full Name, Phone Number, Address
 *   - View Farmer details modal
 *   - Delete Farmer confirmation modal
 *
 * NOTE: Initial rows come from DUMMY_DATA in dashboard/views.py.
 * Changes made in the browser are UI-only preview and are NOT saved to MySQL
 * until the backend database stage is implemented with parameterized raw SQL.
 */

(function () {
  'use strict';

  var PHONE_REGEX = /^[+]?[0-9\s()-]{7,20}$/;

  // -------------------------------------------------------------------------
  // STATE
  // -------------------------------------------------------------------------
  var farmers = [];
  var nextSequence = 1;
  var pendingDeleteId = null;
  var viewingFarmerId = null;
  var lastFocusedEl = null;

  var dataEl = document.getElementById('farmersDataJson');
  if (dataEl) {
    try {
      farmers = JSON.parse(dataEl.textContent) || [];
    } catch (e) {
      farmers = [];
    }
  }

  farmers.forEach(function (f) {
    var match = /^F-(\d+)$/.exec(f.farmer_id || '');
    if (match) {
      var num = parseInt(match[1], 10);
      if (num >= nextSequence) nextSequence = num + 1;
    }
  });
  if (nextSequence <= farmers.length) {
    nextSequence = farmers.length + 1;
  }

  // -------------------------------------------------------------------------
  // DOM REFERENCES
  // -------------------------------------------------------------------------
  var totalCountEl    = document.getElementById('totalFarmersCount');
  var showingCountEl  = document.getElementById('farmersShowingCount');
  var searchInput     = document.getElementById('farmerSearchInput');
  var clearSearchBtn  = document.getElementById('clearSearchBtn');
  var resetSearchBtn  = document.getElementById('resetSearchBtn');
  var tableEl         = document.getElementById('farmersTable');
  var tableBody       = document.getElementById('farmersTableBody');
  var emptyStateEl    = document.getElementById('farmersEmptyState');
  var emptyTitleEl    = document.getElementById('emptyStateTitle');
  var emptyDescEl     = document.getElementById('emptyStateDesc');

  var feedbackEl      = document.getElementById('farmerFeedback');
  var feedbackTextEl  = document.getElementById('farmerFeedbackText');
  var feedbackCloseEl = document.getElementById('farmerFeedbackClose');

  var addFarmerBtn    = document.getElementById('addFarmerBtn');

  // Form modal
  var formModal       = document.getElementById('farmerFormModal');
  var formModalTitle  = document.getElementById('farmerFormModalTitle');
  var formModalSub    = document.getElementById('farmerFormModalSubtitle');
  var farmerForm      = document.getElementById('farmerForm');
  var editingIdInput  = document.getElementById('editingFarmerId');
  var editIdRow       = document.getElementById('editFarmerIdRow');
  var editIdDisplay   = document.getElementById('editFarmerIdDisplay');
  var fullNameInput   = document.getElementById('farmerFullName');
  var phoneInput      = document.getElementById('farmerPhone');
  var addressInput    = document.getElementById('farmerAddress');
  var saveFarmerBtn   = document.getElementById('saveFarmerBtn');

  // View modal
  var viewModal       = document.getElementById('farmerViewModal');
  var viewIdEl        = document.getElementById('viewFarmerId');
  var viewNameEl      = document.getElementById('viewFarmerName');
  var viewPhoneEl     = document.getElementById('viewFarmerPhone');
  var viewAddressEl   = document.getElementById('viewFarmerAddress');
  var viewToEditBtn   = document.getElementById('viewToEditBtn');

  // Delete modal
  var deleteModal     = document.getElementById('farmerDeleteModal');
  var deleteNameEl    = document.getElementById('deleteFarmerName');
  var deleteIdEl      = document.getElementById('deleteFarmerId');
  var confirmDeleteBtn = document.getElementById('confirmDeleteBtn');

  // -------------------------------------------------------------------------
  // HELPERS
  // -------------------------------------------------------------------------
  function formatFarmerId(num) {
    return 'F-' + String(num).padStart(3, '0');
  }

  function getCsrfToken() {
    var input = document.querySelector('[name=csrfmiddlewaretoken]');
    if (input && input.value) return input.value;
    var match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : '';
  }

  function findFarmerById(id) {
    for (var i = 0; i < farmers.length; i++) {
      if (farmers[i].farmer_id === id) return farmers[i];
    }
    return null;
  }

  function isValidPhone(value) {
    if (!PHONE_REGEX.test(value)) return false;
    var digits = value.replace(/\D/g, '');
    return digits.length >= 7 && digits.length <= 15;
  }

  function showFeedback(message) {
    if (!feedbackEl || !feedbackTextEl) return;
    feedbackTextEl.textContent = message;
    feedbackEl.hidden = false;
  }

  function hideFeedback() {
    if (feedbackEl) feedbackEl.hidden = true;
  }

  function setFieldError(input, message) {
    if (!input) return;
    var field = input.closest('.form-field');
    var errId = input.getAttribute('aria-describedby');
    var errEl = errId ? document.getElementById(errId) : null;
    if (field) field.classList.toggle('has-error', Boolean(message));
    input.setAttribute('aria-invalid', message ? 'true' : 'false');
    if (errEl) errEl.textContent = message || '';
  }

  function clearFormErrors() {
    setFieldError(fullNameInput, '');
    setFieldError(phoneInput, '');
    setFieldError(addressInput, '');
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
  // RENDER TABLE
  // -------------------------------------------------------------------------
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

  function buildActionBtn(action, label, className, title, farmer, svgMarkup) {
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'action-btn ' + className;
    btn.setAttribute('data-action', action);
    btn.setAttribute('data-id', farmer.farmer_id);
    btn.setAttribute('title', title);
    btn.setAttribute('aria-label', label + ' ' + farmer.full_name);
    btn.appendChild(createSvgIcon(svgMarkup));
    var span = document.createElement('span');
    span.textContent = label;
    btn.appendChild(span);
    return btn;
  }

  function renderFarmers() {
    if (!tableBody) return;
    var query = searchInput ? searchInput.value.trim().toLowerCase() : '';
    if (clearSearchBtn) {
      clearSearchBtn.hidden = query.length === 0;
    }

    var filtered = farmers.filter(function (f) {
      if (!query) return true;
      return (
        (f.full_name || '').toLowerCase().indexOf(query) !== -1 ||
        (f.phone || '').toLowerCase().indexOf(query) !== -1
      );
    });

    if (totalCountEl) totalCountEl.textContent = String(farmers.length);
    if (showingCountEl) {
      showingCountEl.textContent =
        'Showing ' + filtered.length + ' of ' + farmers.length + (farmers.length === 1 ? ' farmer' : ' farmers');
    }

    tableBody.innerHTML = '';

    if (filtered.length === 0) {
      if (tableEl) tableEl.hidden = true;
      if (emptyStateEl) emptyStateEl.hidden = false;
      if (farmers.length === 0) {
        if (emptyTitleEl) emptyTitleEl.textContent = 'No farmers registered yet';
        if (emptyDescEl) emptyDescEl.textContent = 'Click "Add Farmer" to register the first farmer.';
        if (resetSearchBtn) resetSearchBtn.hidden = true;
      } else {
        if (emptyTitleEl) emptyTitleEl.textContent = 'No matching farmers found';
        if (emptyDescEl) emptyDescEl.textContent = 'Try searching with a different name or phone number.';
        if (resetSearchBtn) resetSearchBtn.hidden = false;
      }
      return;
    }

    if (tableEl) tableEl.hidden = false;
    if (emptyStateEl) emptyStateEl.hidden = true;

    filtered.forEach(function (farmer) {
      var tr = document.createElement('tr');
      tr.setAttribute('data-farmer-id', farmer.farmer_id);

      var tdId = document.createElement('td');
      tdId.className = 'farmer-id-cell';
      var idSpan = document.createElement('span');
      idSpan.className = 'id-badge';
      idSpan.textContent = farmer.farmer_id;
      tdId.appendChild(idSpan);

      var tdName = document.createElement('td');
      tdName.className = 'farmer-name-cell';
      tdName.textContent = farmer.full_name;

      var tdPhone = document.createElement('td');
      tdPhone.className = 'phone-cell';
      tdPhone.textContent = farmer.phone;

      var tdAddr = document.createElement('td');
      tdAddr.className = 'address-cell';
      tdAddr.textContent = farmer.address;

      var tdActions = document.createElement('td');
      tdActions.className = 'actions-cell';
      var actionsWrap = document.createElement('div');
      actionsWrap.className = 'row-actions';

      actionsWrap.appendChild(buildActionBtn(
        'view', 'View', 'action-view', 'View farmer details', farmer,
        '<path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z"/><circle cx="12" cy="12" r="3"/>'
      ));
      actionsWrap.appendChild(buildActionBtn(
        'edit', 'Edit', 'action-edit', 'Edit farmer', farmer,
        '<path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>'
      ));
      actionsWrap.appendChild(buildActionBtn(
        'delete', 'Delete', 'action-delete', 'Delete farmer', farmer,
        '<polyline points="3 6 5 6 21 6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>'
      ));

      tdActions.appendChild(actionsWrap);
      tr.appendChild(tdId);
      tr.appendChild(tdName);
      tr.appendChild(tdPhone);
      tr.appendChild(tdAddr);
      tr.appendChild(tdActions);

      tableBody.appendChild(tr);
    });
  }

  // -------------------------------------------------------------------------
  // OPEN ADD / EDIT / VIEW / DELETE FLOWS
  // -------------------------------------------------------------------------
  function openAddModal() {
    clearFormErrors();
    if (farmerForm) farmerForm.reset();
    if (editingIdInput) editingIdInput.value = '';
    if (editIdRow) editIdRow.hidden = true;
    if (formModalTitle) formModalTitle.textContent = 'Add Farmer';
    if (formModalSub) formModalSub.textContent = 'Enter the farmer\'s required details below.';
    if (saveFarmerBtn) saveFarmerBtn.textContent = 'Add Farmer';
    openModal(formModal, fullNameInput);
  }

  function openEditModal(farmerId) {
    var farmer = findFarmerById(farmerId);
    if (!farmer) return;
    clearFormErrors();
    if (editingIdInput) editingIdInput.value = farmer.farmer_id;
    if (editIdDisplay) editIdDisplay.textContent = farmer.farmer_id;
    if (editIdRow) editIdRow.hidden = false;
    if (fullNameInput) fullNameInput.value = farmer.full_name;
    if (phoneInput) phoneInput.value = farmer.phone;
    if (addressInput) addressInput.value = farmer.address;
    if (formModalTitle) formModalTitle.textContent = 'Edit Farmer';
    if (formModalSub) formModalSub.textContent = 'Update the farmer\'s contact details.';
    if (saveFarmerBtn) saveFarmerBtn.textContent = 'Save Changes';
    openModal(formModal, fullNameInput);
  }

  function openViewModal(farmerId) {
    var farmer = findFarmerById(farmerId);
    if (!farmer) return;
    viewingFarmerId = farmer.farmer_id;
    if (viewIdEl) viewIdEl.textContent = farmer.farmer_id;
    if (viewNameEl) viewNameEl.textContent = farmer.full_name;
    if (viewPhoneEl) viewPhoneEl.textContent = farmer.phone;
    if (viewAddressEl) viewAddressEl.textContent = farmer.address;
    openModal(viewModal, viewToEditBtn);
  }

  function openDeleteModal(farmerId) {
    var farmer = findFarmerById(farmerId);
    if (!farmer) return;
    pendingDeleteId = farmer.farmer_id;
    if (deleteNameEl) deleteNameEl.textContent = farmer.full_name;
    if (deleteIdEl) deleteIdEl.textContent = farmer.farmer_id;
    openModal(deleteModal, confirmDeleteBtn);
  }

  // -------------------------------------------------------------------------
  // EVENT LISTENERS
  // -------------------------------------------------------------------------
  if (addFarmerBtn) {
    addFarmerBtn.addEventListener('click', openAddModal);
  }

  if (searchInput) {
    searchInput.addEventListener('input', renderFarmers);
  }

  if (clearSearchBtn) {
    clearSearchBtn.addEventListener('click', function () {
      if (searchInput) {
        searchInput.value = '';
        searchInput.focus();
      }
      renderFarmers();
    });
  }

  if (resetSearchBtn) {
    resetSearchBtn.addEventListener('click', function () {
      if (searchInput) searchInput.value = '';
      renderFarmers();
    });
  }

  if (feedbackCloseEl) {
    feedbackCloseEl.addEventListener('click', hideFeedback);
  }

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
      var targetId = viewingFarmerId;
      closeAllModals();
      if (targetId) openEditModal(targetId);
    });
  }

  if (confirmDeleteBtn) {
    confirmDeleteBtn.addEventListener('click', function () {
      if (!pendingDeleteId) return;
      var removed = findFarmerById(pendingDeleteId);
      if (!removed) return;
      var dbId = removed.db_id || removed.id;

      confirmDeleteBtn.disabled = true;
      fetch('/farmers/' + dbId + '/delete/', {
        method: 'POST',
        headers: {
          'X-CSRFToken': getCsrfToken()
        }
      })
        .then(function (res) { return res.json(); })
        .then(function (data) {
          confirmDeleteBtn.disabled = false;
          if (!data.ok) {
            closeAllModals();
            showFeedback(data.error || 'Could not delete farmer.');
            return;
          }
          farmers = farmers.filter(function (f) {
            return f.farmer_id !== pendingDeleteId;
          });
          pendingDeleteId = null;
          closeAllModals();
          renderFarmers();
          showFeedback('Deleted ' + removed.full_name + ' (' + removed.farmer_id + ').');
        })
        .catch(function () {
          confirmDeleteBtn.disabled = false;
          closeAllModals();
          showFeedback('Network error while deleting farmer.');
        });
    });
  }

  [fullNameInput, phoneInput, addressInput].forEach(function (input) {
    if (!input) return;
    input.addEventListener('input', function () {
      setFieldError(input, '');
    });
  });

  if (farmerForm) {
    farmerForm.addEventListener('submit', function (e) {
      e.preventDefault();

      var fullName = fullNameInput ? fullNameInput.value.trim() : '';
      var phone    = phoneInput ? phoneInput.value.trim() : '';
      var address  = addressInput ? addressInput.value.trim() : '';
      var firstInvalid = null;

      if (!fullName) {
        setFieldError(fullNameInput, 'Full name is required.');
        firstInvalid = firstInvalid || fullNameInput;
      } else if (fullName.length < 2) {
        setFieldError(fullNameInput, 'Full name must be at least 2 characters.');
        firstInvalid = firstInvalid || fullNameInput;
      } else {
        setFieldError(fullNameInput, '');
      }

      if (!phone) {
        setFieldError(phoneInput, 'Phone number is required.');
        firstInvalid = firstInvalid || phoneInput;
      } else if (!isValidPhone(phone)) {
        setFieldError(phoneInput, 'Enter a valid phone number (7 to 15 digits).');
        firstInvalid = firstInvalid || phoneInput;
      } else {
        setFieldError(phoneInput, '');
      }

      if (!address) {
        setFieldError(addressInput, 'Address is required.');
        firstInvalid = firstInvalid || addressInput;
      } else {
        setFieldError(addressInput, '');
      }

      if (firstInvalid) {
        firstInvalid.focus();
        return;
      }

      var editingId = editingIdInput ? editingIdInput.value : '';
      var body = new URLSearchParams();
      body.append('full_name', fullName);
      body.append('phone', phone);
      body.append('address', address);

      if (saveFarmerBtn) saveFarmerBtn.disabled = true;

      if (editingId) {
        var existing = findFarmerById(editingId);
        var dbId = existing ? (existing.db_id || existing.id) : editingId;
        fetch('/farmers/' + dbId + '/edit/', {
          method: 'POST',
          headers: { 'X-CSRFToken': getCsrfToken() },
          body: body
        })
          .then(function (res) { return res.json(); })
          .then(function (data) {
            if (saveFarmerBtn) saveFarmerBtn.disabled = false;
            if (!data.ok) {
              setFieldError(fullNameInput, data.error || 'Could not update farmer.');
              return;
            }
            if (existing) {
              existing.full_name = fullName;
              existing.phone = phone;
              existing.address = address;
            }
            closeAllModals();
            renderFarmers();
            showFeedback('Updated ' + fullName + ' (' + editingId + ').');
          })
          .catch(function () {
            if (saveFarmerBtn) saveFarmerBtn.disabled = false;
            setFieldError(fullNameInput, 'Network error while updating farmer.');
          });
      } else {
        fetch('/farmers/add/', {
          method: 'POST',
          headers: { 'X-CSRFToken': getCsrfToken() },
          body: body
        })
          .then(function (res) { return res.json(); })
          .then(function (data) {
            if (saveFarmerBtn) saveFarmerBtn.disabled = false;
            if (!data.ok) {
              setFieldError(fullNameInput, data.error || 'Could not add farmer.');
              return;
            }
            farmers.unshift({
              id: data.farmer_id,
              db_id: data.farmer_id,
              farmer_code: data.farmer_code,
              farmer_id: data.farmer_code,
              full_name: fullName,
              phone: phone,
              address: address
            });
            closeAllModals();
            renderFarmers();
            showFeedback('Added ' + fullName + ' (' + data.farmer_code + ').');
          })
          .catch(function () {
            if (saveFarmerBtn) saveFarmerBtn.disabled = false;
            setFieldError(fullNameInput, 'Network error while adding farmer.');
          });
      }
    });
  }

  // Initial sync
  renderFarmers();
})();
