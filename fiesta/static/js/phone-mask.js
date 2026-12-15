/* Маска и валидация белорусского номера: +375 XX XXX XXXX.
   Работает на всех полях с data-phone-mask. */
(function () {
  const OPERATORS = ["25", "29", "33", "44", "17"];

  function digitsOf(input) {
    let digits = input.value.replace(/\D/g, "");
    if (digits.startsWith("375")) digits = digits.slice(3);
    else if (digits.startsWith("80")) digits = digits.slice(2);
    return digits.slice(0, 9);
  }

  function format(digits) {
    let out = "+375 " + digits.slice(0, 2);
    if (digits.length > 2) out += " " + digits.slice(2, 5);
    if (digits.length > 5) out += " " + digits.slice(5, 9);
    return out;
  }

  function phoneError(input, digits) {
    if (!digits) {
      return input.required ? "Укажите номер телефона" : null;
    }
    if (digits.length !== 9) {
      return "Введите номер полностью: +375 XX XXX XXXX";
    }
    if (!OPERATORS.includes(digits.slice(0, 2))) {
      return "Такого кода оператора не бывает (25, 29, 33, 44, 17)";
    }
    return null;
  }

  function setError(input, message) {
    let note = input._phoneNote || null;
    if (!message) {
      if (note) {
        note.remove();
        input._phoneNote = null;
      }
      input.classList.remove("input--error");
      return;
    }
    if (!note) {
      note = document.createElement("p");
      note.className = "errors";
      input.insertAdjacentElement("afterend", note);
      input._phoneNote = note;
    }
    note.textContent = message;
    input.classList.add("input--error");
  }

  function bind(input) {
    input.addEventListener("focus", () => {
      if (!digitsOf(input)) input.value = "+375 ";
      setError(input, null);
    });
    input.addEventListener("input", () => {
      const digits = digitsOf(input);
      input.value = digits ? format(digits) : "+375 ";
      setError(input, null);
    });
    input.addEventListener("blur", () => {
      const digits = digitsOf(input);
      if (!digits) {
        input.value = "";
        setError(input, null);
        return;
      }
      input.value = format(digits);
      setError(input, phoneError(input, digits));
    });
    const form = input.closest("form");
    if (form) {
      form.addEventListener("submit", (event) => {
        const message = phoneError(input, digitsOf(input));
        if (message) {
          event.preventDefault();
          setError(input, message);
        }
      });
    }
  }

  document.querySelectorAll("input[data-phone-mask]").forEach(bind);
})();
