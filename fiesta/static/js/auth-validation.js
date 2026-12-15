/* Живая валидация форм входа, регистрации и нового пароля.
   Правила дублируют серверные (accounts/forms.py), JS — только удобство. */
(function () {
  var EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
  var NAME_RE = /^[A-Za-zА-Яа-яЁё]+([ \-][A-Za-zА-Яа-яЁё]+)*$/;
  var LETTER_RE = /[A-Za-zА-Яа-яЁё]/;
  var DIGIT_RE = /\d/;

  var EYE =
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.6-6.8 10-6.8S22 12 22 12s-3.6 6.8-10 6.8S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>';
  var EYE_OFF =
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M9.9 5.4A9.8 9.8 0 0 1 12 5.2c6.4 0 10 6.8 10 6.8a17 17 0 0 1-3.2 4.1M6.6 6.7A16.4 16.4 0 0 0 2 12s3.6 6.8 10 6.8a9.5 9.5 0 0 0 3.4-.6"/><path d="M3 3l18 18"/><circle cx="12" cy="12" r="3"/></svg>';

  function pwRules(pw, email) {
    return {
      len: pw.length >= 8,
      alnum: LETTER_RE.test(pw) && DIGIT_RE.test(pw),
      email: !(email && pw.trim().toLowerCase() === email.trim().toLowerCase()),
    };
  }

  function wrapEye(input) {
    var wrap = document.createElement("div");
    wrap.className = "pass-wrap";
    input.parentNode.insertBefore(wrap, input);
    wrap.appendChild(input);
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "pass-toggle";
    btn.setAttribute("aria-label", "Показать пароль");
    btn.innerHTML = EYE;
    btn.addEventListener("click", function () {
      var show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.innerHTML = show ? EYE_OFF : EYE;
      btn.setAttribute("aria-label", show ? "Скрыть пароль" : "Показать пароль");
      input.focus();
    });
    wrap.appendChild(btn);
  }

  function errorSlot(input) {
    var host = input.closest(".pass-wrap") || input;
    var slot = scanSlot(host);
    if (!slot) {
      slot = document.createElement("p");
      slot.className = "errors";
      host.parentNode.insertBefore(slot, host.nextSibling);
    }
    return slot;
  }

  function scanSlot(host) {
    // ошибка поля идёт сразу за полем; дальше — чужие элементы, их не трогаем
    var slot = host.nextElementSibling;
    var steps = 0;
    while (slot && steps < 3) {
      if (slot.classList.contains("errors")) return slot;
      if (slot.matches("input, select, label, .pass-wrap")) break;
      slot = slot.nextElementSibling;
      steps += 1;
    }
    return null;
  }

  function setError(input, msg) {
    var slot = errorSlot(input);
    slot.textContent = msg || "";
    slot.hidden = !msg;
    input.classList.toggle("input--error", !!msg);
  }

  function getError(input) {
    return scanSlot(input.closest(".pass-wrap") || input);
  }

  function validate(input, form) {
    var name = input.name;
    var value = input.value;
    var msg = "";

    if (name === "first_name") {
      value = value.trim();
      if (!value) msg = "Введите имя";
      else if (!NAME_RE.test(value) || value.length < 2 || value.length > 50)
        msg = "Только буквы, дефис и пробел (2–50 символов)";
    } else if (name === "email") {
      if (!value.trim()) msg = "Введите почту";
      else if (!EMAIL_RE.test(value.trim())) msg = "Почта в формате name@example.com";
    } else if (name === "password") {
      if (!value) msg = "Введите пароль";
    } else if (name === "password1" || name === "new_password1") {
      var emailInput = form.querySelector('[name="email"]');
      var rules = pwRules(value, emailInput ? emailInput.value : "");
      updateRules(input, rules);
      if (!value) msg = "Введите пароль";
      else if (!rules.len) msg = "Минимум 8 символов";
      else if (!rules.alnum) msg = "Нужны и буквы, и цифры";
      else if (!rules.email) msg = "Пароль не должен совпадать с почтой";
      // парное поле тоже перевалидируем
      var pair = form.querySelector(
        name === "password1" ? '[name="password2"]' : '[name="new_password2"]'
      );
      if (pair && pair.dataset.touched) validateField(pair, form, true);
    } else if (name === "password2" || name === "new_password2") {
      var first = form.querySelector(
        name === "password2" ? '[name="password1"]' : '[name="new_password1"]'
      );
      if (!value) msg = "Подтвердите пароль";
      else if (first && value !== first.value) msg = "Пароли не совпадают";
    } else if (name === "category") {
      if (!value) msg = "Выберите категорию";
    }
    return msg;
  }

  function updateRules(input, rules) {
    var list = input.closest("form").querySelector(".pw-rules");
    if (!list) return;
    list.querySelectorAll("li").forEach(function (li) {
      li.classList.toggle("ok", !!rules[li.dataset.rule]);
    });
  }

  function validateField(input, form, show) {
    var msg = validate(input, form);
    var slot = getError(input);
    if (show || (slot && !slot.hidden)) setError(input, msg);
    else input.classList.toggle("input--error", false);
    return !msg;
  }

  function checkEmailTaken(input) {
    var value = input.value.trim();
    if (!value || !EMAIL_RE.test(value)) return;
    fetch("/email-check/?email=" + encodeURIComponent(value), {
      headers: { Accept: "application/json" },
    })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (data.taken) setError(input, "Такая почта уже зарегистрирована");
      })
      .catch(function () {});
  }

  function initForm(form) {
    form.querySelectorAll('input[type="password"]').forEach(wrapEye);

    var pw1 = form.querySelector('[name="password1"], [name="new_password1"]');
    if (pw1) {
      var list = document.createElement("ul");
      list.className = "pw-rules";
      list.innerHTML =
        '<li data-rule="len">Минимум 8 символов</li>' +
        '<li data-rule="alnum">Буквы и цифры</li>' +
        '<li data-rule="email">Не совпадает с почтой</li>';
      var host = pw1.closest(".pass-wrap");
      host.parentNode.insertBefore(list, host.nextSibling);
    }

    var fields = form.querySelectorAll(
      '[name="first_name"], [name="email"], [name="password"], [name="password1"], ' +
      '[name="password2"], [name="new_password1"], [name="new_password2"], [name="category"]'
    );

    // серверные ошибки уже на странице — подсветить поля сразу
    fields.forEach(function (input) {
      var slot = getError(input);
      if (slot && !slot.hidden && slot.textContent.trim()) {
        input.classList.add("input--error");
      }
    });

    fields.forEach(function (input) {
      input.addEventListener("input", function () {
        validateField(input, form, false);
      });
      input.addEventListener("blur", function () {
        input.dataset.touched = "1";
        validateField(input, form, true);
        if (input.name === "email" && form.dataset.validateForm === "register") {
          checkEmailTaken(input);
        }
      });
      if (input.tagName === "SELECT") {
        input.addEventListener("change", function () {
          validateField(input, form, true);
        });
      }
    });

    form.addEventListener("submit", function (event) {
      var ok = true;
      fields.forEach(function (input) {
        input.dataset.touched = "1";
        if (!validateField(input, form, true)) ok = false;
      });
      if (!ok) {
        event.preventDefault();
        var bad = form.querySelector(".input--error");
        if (bad) bad.focus();
      }
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("form[data-validate-form]").forEach(initForm);
  });
})();
