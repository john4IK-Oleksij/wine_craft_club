function showVaultToast(message) {
  var existing = document.getElementById("vault-toast-banner");
  if (existing) {
    existing.remove();
  }
  var toast = document.createElement("div");
  toast.id = "vault-toast-banner";
  toast.className = "vault-toast";
  toast.setAttribute("role", "alert");

  var textSpan = document.createElement("span");
  textSpan.textContent = message;

  var closeBtn = document.createElement("button");
  closeBtn.type = "button";
  closeBtn.className = "vault-toast__close";
  closeBtn.setAttribute("aria-label", "Закрити");
  closeBtn.textContent = "×";
  closeBtn.addEventListener("click", function () {
    toast.remove();
  });

  toast.appendChild(textSpan);
  toast.appendChild(closeBtn);
  document.body.appendChild(toast);

  setTimeout(function () {
    if (toast.parentNode) {
      toast.remove();
    }
  }, 5000);
}

function stepCartQty(inputId, delta, formId) {
  var input = document.getElementById(inputId);
  var form = document.getElementById(formId);
  if (input && form) {
    var val = parseInt(input.value, 10) || 1;
    var max = parseInt(input.max, 10) || 9999;
    var min = parseInt(input.min, 10) || 1;
    var newVal = val + delta;
    if (newVal >= min && newVal <= max) {
      sessionStorage.setItem("cart_scroll_pos", window.scrollY);
      input.value = newVal;
      form.submit();
    }
  }
}

document.addEventListener("DOMContentLoaded", function () {
  // Відновлення позиції прокрутки у кошику після зміни кількості/видалення
  var savedScrollPos = sessionStorage.getItem("cart_scroll_pos");
  if (savedScrollPos !== null) {
    window.scrollTo(0, parseInt(savedScrollPos, 10));
    sessionStorage.removeItem("cart_scroll_pos");
  }

  document.querySelectorAll(".cart-item__remove-form").forEach(function (f) {
    f.addEventListener("submit", function () {
      sessionStorage.setItem("cart_scroll_pos", window.scrollY);
    });
  });

  var toggleBtn = document.getElementById("vault-burger-toggle");
  var navMenu = document.getElementById("vault-nav-menu");

  if (toggleBtn && navMenu) {
    toggleBtn.addEventListener("click", function () {
      var isExpanded = toggleBtn.getAttribute("aria-expanded") === "true";
      toggleBtn.setAttribute("aria-expanded", !isExpanded);
      toggleBtn.classList.toggle("vault-burger-btn--active");
      navMenu.classList.toggle("is-open");
      navMenu.classList.toggle("vault-navigation--open");
    });
  }

  // Перемикач редагування профілю (іконка пера)
  var editToggleBtn = document.getElementById("profile-edit-toggle");
  var editCancelBtn = document.getElementById("profile-edit-cancel");
  var editForm = document.getElementById("profile-edit-form");
  if (editToggleBtn && editForm) {
    editToggleBtn.addEventListener("click", function () {
      var isHidden = editForm.classList.toggle("vault-profile__edit-form--hidden");
      editToggleBtn.setAttribute("aria-expanded", String(!isHidden));
    });
    if (editCancelBtn) {
      editCancelBtn.addEventListener("click", function () {
        editForm.classList.add("vault-profile__edit-form--hidden");
        editToggleBtn.setAttribute("aria-expanded", "false");
      });
    }
  }

  // Захист від подвійного кліку та миттєвий індикатор при оформленні замовлення
  document.querySelectorAll(".checkout-form").forEach(function (checkoutForm) {
    checkoutForm.addEventListener("submit", function () {
      var submitBtn = checkoutForm.querySelector('button[type="submit"]');
      if (submitBtn && !submitBtn.disabled) {
        submitBtn.disabled = true;
        submitBtn.innerHTML = "⏳ Оформлення замовлення...";
      }
    });
  });

  // Захист числових полів оцінки (1-100): дозволяємо лише цифри без спіннера
  document.querySelectorAll(".vault-rating-input").forEach(function (input) {
    input.addEventListener("input", function () {
      var cleaned = input.value.replace(/[^0-9]/g, "");
      if (cleaned !== "") {
        var num = parseInt(cleaned, 10);
        if (num > 100) {
          cleaned = "100";
        }
      }
      input.value = cleaned;
    });
  });

  // Асинхронне додавання до кошика: одноразове додавання з фіксацією «✓ Додано»
  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (form && (form.classList.contains("wine-detail__cart-form") || (form.action && form.action.indexOf("/cart/add/") !== -1))) {
      e.preventDefault();
      var btn = form.querySelector('button[type="submit"]');
      if (btn && btn.disabled) {
        return;
      }

      var formData = new FormData(form);
      formData.append("ajax", "1");

      var originalBtnHtml = btn ? btn.innerHTML : "";
      if (btn) {
        btn.disabled = true;
        btn.innerHTML = "✓ Додано";
      }

      fetch(form.action, {
        method: "POST",
        body: formData,
        headers: {
          "X-Requested-With": "XMLHttpRequest"
        }
      })
      .then(function (res) {
        return res.json().then(function (data) {
          return { ok: res.ok, data: data };
        });
      })
      .then(function (result) {
        var data = result.data;
        if (!result.ok || (data && data.status === "error")) {
          if (btn) {
            btn.disabled = false;
            btn.innerHTML = originalBtnHtml;
          }
          if (data && data.message) {
            showVaultToast(data.message);
          }
          return;
        }

        if (data && data.cart_items_count !== undefined) {
          var badge = document.getElementById("header-cart-badge");
          if (badge) {
            badge.textContent = data.cart_items_count;
            badge.classList.remove("vault-is-hidden");
            badge.classList.add("badge-bounce");
            setTimeout(function () {
              badge.classList.remove("badge-bounce");
            }, 300);
          }
        }

        // Кнопка залишається заблокованою у статусі «✓ Додано» доки товар є у кошику
        if (btn) {
          btn.disabled = true;
          btn.innerHTML = "✓ Додано";
          btn.classList.remove("vault-btn--primary");
          btn.classList.add("vault-btn--added");
          btn.setAttribute("title", "Додано до кошика. Кількість можна змінити у кошику");
        }
      })
      .catch(function () {
        // Fallback: якщо щось пішло не так, відправляємо звичайною формою
        if (btn) {
          btn.disabled = false;
          btn.innerHTML = originalBtnHtml;
        }
        form.submit();
      });
    }
  });
});
