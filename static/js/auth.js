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

    function getPasswordError(pw) {
        if (!pw) {
            return "Password is required.";
        }
        if (pw.length < 8) {
            return "Password must be at least 8 characters long.";
        }
        if (!/[A-Z]/.test(pw)) {
            return "Password must contain at least one uppercase letter (A-Z).";
        }
        if (!/[a-z]/.test(pw)) {
            return "Password must contain at least one lowercase letter (a-z).";
        }
        if (!/[0-9]/.test(pw)) {
            return "Password must contain at least one number (0-9).";
        }
        if (!/[^A-Za-z0-9]/.test(pw)) {
            return "Password must contain at least one special character (e.g. @, #, $, !, _).";
        }
        return "";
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
            clearFormFeedback();

            var identifier = identifierInput.value.trim();
            var password = passwordInput.value;
            var firstInvalid = null;

            if (!identifier) {
                setFieldError(identifierInput, "Please enter your email address.");
                firstInvalid = firstInvalid || identifierInput;
            } else if (!EMAIL_REGEX.test(identifier)) {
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
                event.preventDefault();
                showFormFeedback(
                    "error",
                    "Please check your login details.",
                    "Complete the highlighted required fields before continuing."
                );
                firstInvalid.focus();
                return;
            }
        });
    }

    function setupRegisterForm() {
        var form = document.getElementById("register-form");
        if (!form) {
            return;
        }

        var coopName = document.getElementById("coop-name");
        var coopContact = document.getElementById("coop-contact");
        var coopAddress = document.getElementById("coop-address");

        var adminFullName = document.getElementById("admin-full-name");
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
            clearFormFeedback();

            var firstInvalid = null;
            function fail(input, msg) {
                setFieldError(input, msg);
                if (!firstInvalid) {
                    firstInvalid = input;
                }
            }

            // Organization Details validation
            if (!coopName.value.trim()) {
                fail(coopName, "Dairy / collection center name is required.");
            } else if (coopName.value.trim().length < 3) {
                fail(coopName, "Name must be at least 3 characters.");
            } else {
                setFieldError(coopName, "");
            }

            var phoneVal = coopContact.value.trim();
            if (!phoneVal) {
                fail(coopContact, "Contact number is required.");
            } else if (!isValidPhone(phoneVal)) {
                fail(coopContact, "Enter a valid phone number (7 to 15 digits).");
            } else {
                setFieldError(coopContact, "");
            }

            if (!coopAddress.value.trim()) {
                fail(coopAddress, "Address is required.");
            } else {
                setFieldError(coopAddress, "");
            }

            // Administrator Details validation
            if (!adminFullName.value.trim()) {
                fail(adminFullName, "Administrator full name is required.");
            } else {
                setFieldError(adminFullName, "");
            }

            var emailVal = adminEmail.value.trim();
            if (!emailVal) {
                fail(adminEmail, "Email address is required.");
            } else if (emailVal.length > 150) {
                fail(adminEmail, "Email address must be 150 characters or fewer.");
            } else if (!EMAIL_REGEX.test(emailVal)) {
                fail(adminEmail, "Please enter a valid email address.");
            } else {
                setFieldError(adminEmail, "");
            }

            var passwordVal = adminPassword.value;
            var pwError = getPasswordError(passwordVal);
            if (pwError) {
                fail(adminPassword, pwError);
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
                event.preventDefault();
                showFormFeedback(
                    "error",
                    "Please correct the highlighted fields.",
                    "Some required details are missing or formatted incorrectly."
                );
                firstInvalid.focus();
                return;
            }
        });
    }

    function setupForgotPasswordForm() {
        var form = document.getElementById("forgot-password-form");
        if (!form) {
            return;
        }
        var emailInput = document.getElementById("forgot-email");
        attachLiveClear(form);

        form.addEventListener("submit", function (event) {
            clearFormFeedback();
            var emailVal = emailInput.value.trim();
            if (!emailVal) {
                event.preventDefault();
                setFieldError(emailInput, "Email address is required.");
                emailInput.focus();
            } else if (!EMAIL_REGEX.test(emailVal)) {
                event.preventDefault();
                setFieldError(emailInput, "Please enter a valid email address.");
                emailInput.focus();
            } else {
                setFieldError(emailInput, "");
            }
        });
    }

    function setupResetPasswordForm() {
        var form = document.getElementById("reset-password-form");
        if (!form) {
            return;
        }
        var pwInput = document.getElementById("reset-password");
        var confirmInput = document.getElementById("reset-confirm-password");
        attachLiveClear(form);

        confirmInput.addEventListener("input", function () {
            if (confirmInput.value && pwInput.value !== confirmInput.value) {
                setFieldError(confirmInput, "Passwords do not match.");
            } else {
                setFieldError(confirmInput, "");
            }
        });

        form.addEventListener("submit", function (event) {
            clearFormFeedback();
            var firstInvalid = null;
            var pwErr = getPasswordError(pwInput.value);
            if (pwErr) {
                setFieldError(pwInput, pwErr);
                firstInvalid = pwInput;
            } else {
                setFieldError(pwInput, "");
            }

            if (!confirmInput.value) {
                setFieldError(confirmInput, "Please confirm your new password.");
                firstInvalid = firstInvalid || confirmInput;
            } else if (pwInput.value !== confirmInput.value) {
                setFieldError(confirmInput, "Passwords do not match.");
                firstInvalid = firstInvalid || confirmInput;
            } else {
                setFieldError(confirmInput, "");
            }

            if (firstInvalid) {
                event.preventDefault();
                showFormFeedback(
                    "error",
                    "Please check your new password.",
                    "Ensure it meets all complexity requirements and both fields match."
                );
                firstInvalid.focus();
            }
        });
    }

    document.addEventListener("DOMContentLoaded", function () {
        initPasswordToggles();
        setupLoginForm();
        setupRegisterForm();
        setupForgotPasswordForm();
        setupResetPasswordForm();
    });
})();

