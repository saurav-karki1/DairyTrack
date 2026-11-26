/**
 * DairyTrack Authentication UI Script (Frontend Only)
 *
 * Handles password visibility toggles and client-side form validation for
 * the Login and Cooperative Registration pages.
 *
 * NOTE: Backend authentication, session management, and MySQL cooperative
 * registration will be implemented in a later stage.
 */

(function () {
    "use strict";

    var EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
    var USERNAME_REGEX = /^[a-zA-Z0-9_.-]{3,30}$/;
    var PHONE_ALLOWED_REGEX = /^[+]?[0-9\s()-]{7,20}$/;

    function initPasswordToggles() {
        var toggles = document.querySelectorAll("[data-password-toggle]");
        toggles.forEach(function (btn) {
            btn.addEventListener("click", function () {
                var targetId = btn.getAttribute("data-target");
                var input = document.getElementById(targetId);
                if (!input) {
                    return;
                }

                var isHidden = input.type === "password";
                input.type = isHidden ? "text" : "password";
                btn.classList.toggle("is-visible", isHidden);
                btn.setAttribute("aria-pressed", String(isHidden));
                btn.setAttribute("aria-label", isHidden ? "Hide password" : "Show password");
            });
        });
    }

    function setFieldError(input, message) {
        if (!input) {
            return;
        }
        var group = input.closest(".form-group");
        var errorId = input.getAttribute("aria-describedby");
        var errorEl = errorId ? document.getElementById(errorId) : null;

        if (group) {
            group.classList.toggle("has-error", Boolean(message));
        }
        input.setAttribute("aria-invalid", message ? "true" : "false");
        if (errorEl) {
            errorEl.textContent = message || "";
        }
    }

    function clearFormFeedback() {
        var banner = document.getElementById("form-feedback");
        if (!banner) {
            return;
        }
        banner.hidden = true;
        banner.classList.remove("alert--error", "alert--success");
    }

    function showFormFeedback(type, title, message) {
        var banner = document.getElementById("form-feedback");
        var titleEl = document.getElementById("feedback-title");
        var msgEl = document.getElementById("feedback-message");
        if (!banner || !titleEl || !msgEl) {
            return;
        }

        banner.classList.remove("alert--error", "alert--success");
        banner.classList.add(type === "success" ? "alert--success" : "alert--error");
        titleEl.textContent = title;
        msgEl.textContent = message;
        banner.hidden = false;
        banner.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    function isValidPhone(value) {
        if (!PHONE_ALLOWED_REGEX.test(value)) {
            return false;
        }
        var digits = value.replace(/\D/g, "");
        return digits.length >= 7 && digits.length <= 15;
    }

    function attachLiveClear(form) {
        var inputs = form.querySelectorAll("input");
        inputs.forEach(function (input) {
            input.addEventListener("input", function () {
                setFieldError(input, "");
            });
        });
    }

    function setupLoginForm() {
        var form = document.getElementById("login-form");
        if (!form) {
            return;
        }

        var identifierInput = document.getElementById("login-identifier");
        var passwordInput = document.getElementById("login-password");

        attachLiveClear(form);

        form.addEventListener("submit", function (event) {
            event.preventDefault();
            clearFormFeedback();

            var identifier = identifierInput.value.trim();
            var password = passwordInput.value;
            var firstInvalid = null;

            if (!identifier) {
                setFieldError(identifierInput, "Please enter your username or email address.");
                firstInvalid = firstInvalid || identifierInput;
            } else if (identifier.indexOf("@") !== -1 && !EMAIL_REGEX.test(identifier)) {
                setFieldError(identifierInput, "Please enter a valid email address.");
                firstInvalid = firstInvalid || identifierInput;
            } else {
                setFieldError(identifierInput, "");
            }

            if (!password) {
                setFieldError(passwordInput, "Please enter your password.");
                firstInvalid = firstInvalid || passwordInput;
            } else {
                setFieldError(passwordInput, "");
            }

            if (firstInvalid) {
                showFormFeedback(
                    "error",
                    "Please check your login details.",
                    "Complete the highlighted required fields before continuing."
                );
                firstInvalid.focus();
                return;
            }

            // Frontend-only stage: do not fake a real login.
            showFormFeedback(
                "success",
                "Frontend validation passed.",
                "Backend authentication is not connected yet and will be implemented in a later stage."
            );
        });
    }

    function setupRegisterForm() {
        var form = document.getElementById("register-form");
        if (!form) {
            return;
        }

        var coopName = document.getElementById("coop-name");
        var coopRegNumber = document.getElementById("coop-reg-number");
        var coopAddress = document.getElementById("coop-address");
        var coopContact = document.getElementById("coop-contact");
        var coopEmail = document.getElementById("coop-email");

        var adminFullName = document.getElementById("admin-full-name");
        var adminUsername = document.getElementById("admin-username");
        var adminEmail = document.getElementById("admin-email");
        var adminPassword = document.getElementById("admin-password");
        var adminConfirmPassword = document.getElementById("admin-confirm-password");

        attachLiveClear(form);

        // Live confirm-password match feedback once user starts confirming.
        adminConfirmPassword.addEventListener("input", function () {
            if (adminConfirmPassword.value && adminPassword.value !== adminConfirmPassword.value) {
                setFieldError(adminConfirmPassword, "Passwords do not match.");
            } else {
                setFieldError(adminConfirmPassword, "");
            }
        });

        form.addEventListener("submit", function (event) {
            event.preventDefault();
            clearFormFeedback();

            var firstInvalid = null;
            function fail(input, msg) {
                setFieldError(input, msg);
                if (!firstInvalid) {
                    firstInvalid = input;
                }
            }

            // Cooperative Information validation
            if (!coopName.value.trim()) {
                fail(coopName, "Cooperative name is required.");
            } else if (coopName.value.trim().length < 3) {
                fail(coopName, "Cooperative name must be at least 3 characters.");
            } else {
                setFieldError(coopName, "");
            }

            if (coopRegNumber.value.trim().length > 50) {
                fail(coopRegNumber, "Registration number must be 50 characters or fewer.");
            } else {
                setFieldError(coopRegNumber, "");
            }

            if (!coopAddress.value.trim()) {
                fail(coopAddress, "Cooperative address is required.");
            } else {
                setFieldError(coopAddress, "");
            }

            var phoneVal = coopContact.value.trim();
            if (!phoneVal) {
                fail(coopContact, "Contact number is required.");
            } else if (!isValidPhone(phoneVal)) {
                fail(coopContact, "Enter a valid phone number (7 to 15 digits).");
            } else {
                setFieldError(coopContact, "");
            }

            var coopEmailVal = coopEmail.value.trim();
            if (!coopEmailVal) {
                fail(coopEmail, "Cooperative email address is required.");
            } else if (!EMAIL_REGEX.test(coopEmailVal)) {
                fail(coopEmail, "Enter a valid cooperative email address.");
            } else {
                setFieldError(coopEmail, "");
            }

            // Initial Administrator Information validation
            if (!adminFullName.value.trim()) {
                fail(adminFullName, "Administrator full name is required.");
            } else {
                setFieldError(adminFullName, "");
            }

            var usernameVal = adminUsername.value.trim();
            if (!usernameVal) {
                fail(adminUsername, "Username is required.");
            } else if (!USERNAME_REGEX.test(usernameVal)) {
                fail(adminUsername, "Use 3-30 characters (letters, numbers, _, ., -; no spaces).");
            } else {
                setFieldError(adminUsername, "");
            }

            var adminEmailVal = adminEmail.value.trim();
            if (!adminEmailVal) {
                fail(adminEmail, "Administrator email address is required.");
            } else if (!EMAIL_REGEX.test(adminEmailVal)) {
                fail(adminEmail, "Enter a valid administrator email address.");
            } else {
                setFieldError(adminEmail, "");
            }

            var passwordVal = adminPassword.value;
            if (!passwordVal) {
                fail(adminPassword, "Password is required.");
            } else if (passwordVal.length < 8) {
                fail(adminPassword, "Password must be at least 8 characters long.");
            } else {
                setFieldError(adminPassword, "");
            }

            var confirmVal = adminConfirmPassword.value;
            if (!confirmVal) {
                fail(adminConfirmPassword, "Please confirm your password.");
            } else if (passwordVal !== confirmVal) {
                fail(adminConfirmPassword, "Passwords do not match.");
            } else {
                setFieldError(adminConfirmPassword, "");
            }

            if (firstInvalid) {
                showFormFeedback(
                    "error",
                    "Please correct the highlighted fields.",
                    "Some required details are missing or formatted incorrectly."
                );
                firstInvalid.focus();
                return;
            }

            // Frontend-only stage: do not display a fake account-created message.
            showFormFeedback(
                "success",
                "Frontend validation passed.",
                "Cooperative registration and initial administrator creation will be saved once backend authentication is implemented in a later stage."
            );
        });
    }

    document.addEventListener("DOMContentLoaded", function () {
        initPasswordToggles();
        setupLoginForm();
        setupRegisterForm();
    });
})();

